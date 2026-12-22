#!/usr/bin/env python3
"""Local web interface for book_translator.py.

    python app.py            # then open http://127.0.0.1:8000
    python app.py --port 8080

Uses only the Python standard library (plus the translator's own dependencies).
EPUBs, checkpoints and translated books are kept in ./books (in the desktop app: in
the user's application-data folder). Each translation runs as a separate translator
process, so it keeps going when the browser tab is closed, and an interrupted run
resumes from its checkpoint.

The same entry point is used by the packaged desktop app (PyInstaller): started with
--translate as its first argument it runs book_translator instead of the server, so
the app can start translations without a separate Python installation.

The server listens on 127.0.0.1 only and rejects requests whose Host header is not
local, so other web pages cannot start paid translations through it.
"""
from __future__ import annotations

import argparse
import json
import urllib.request
import webbrowser
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import book_translator as bt

FROZEN = bool(getattr(sys, 'frozen', False))  # running as the packaged desktop app
HERE = Path(__file__).resolve().parent
RESOURCES = Path(getattr(sys, '_MEIPASS', HERE))  # read-only files shipped with the app


def user_data_dir() -> Path:
    if sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    elif os.name == 'nt':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
    return base / 'Book Translator'


# The desktop app cannot write inside its own bundle, so its data lives in the user's
# application-data folder; a source checkout keeps using the project folder.
DATA = user_data_dir() if FROZEN else HERE
BOOKS = DATA / 'books'
INDEX = RESOURCES / 'web' / 'index.html'
HELP = RESOURCES / 'web' / 'help.html'
MAX_UPLOAD = 300 * 1024 * 1024
SAFE_NAME = re.compile(r'[^\w.\- ]+', re.UNICODE)

bt.load_dotenv(dotenv_path=DATA / '.env', override=False)
SERVER: ThreadingHTTPServer | None = None

# Running translator processes started by this server, by job id.
PROCESSES: dict[str, subprocess.Popen] = {}
PROCESS_LOCK = threading.Lock()


# --------------------------------------------------------------------------- models

def default_models(provider: str) -> dict:
    """The models book_translator.py would pick for this provider (same rules as its main())."""
    if provider == 'openai':
        model = os.environ.get('OPENAI_MODEL') or 'gpt-5.6-sol'
        return {'model': model,
                'analysis_model': os.environ.get('OPENAI_ANALYSIS_MODEL') or 'gpt-5.6-terra',
                'qa_model': os.environ.get('OPENAI_QA_MODEL') or 'gpt-5.6-luna'}
    model = os.environ.get('ANTHROPIC_MODEL') or 'claude-sonnet-5-5'
    return {'model': model,
            'analysis_model': os.environ.get('ANTHROPIC_ANALYSIS_MODEL') or model,
            'qa_model': os.environ.get('ANTHROPIC_QA_MODEL') or 'claude-haiku-5-5'}


def config() -> dict:
    return {
        'default_provider': os.environ.get('TRANSLATOR_PROVIDER', 'anthropic'),
        'keys': key_status(),
        'keychain': keychain_name(),
        'desktop': FROZEN,
        'platform': 'mac' if sys.platform == 'darwin' else 'windows' if os.name == 'nt' else 'linux',
        'defaults': {p: default_models(p) for p in ('anthropic', 'openai')},
        'models': {'anthropic': [m for m in bt.MODEL_PRICING_USD_PER_MILLION if m.startswith('claude')],
                   'openai': [m for m in bt.MODEL_PRICING_USD_PER_MILLION if m.startswith('gpt')]},
    }


# --------------------------------------------------------------------------- API keys
#
# Keys are stored in the operating system's keychain (macOS Keychain, Windows Credential
# Manager, Linux Secret Service) when the optional 'keyring' package is installed: the OS
# encrypts them and ties them to the user account. Without it they go to .env, which is
# made readable by the current user only. The browser never receives a stored key back.

KEY_NAMES = {'anthropic': 'ANTHROPIC_API_KEY', 'openai': 'OPENAI_API_KEY'}
ENV_FILE = DATA / '.env'
_key_lock = threading.Lock()


def _keyring():
    """The keyring module if a real (encrypted) backend is available, else None."""
    try:
        import keyring
        backend = keyring.get_keyring()
    except Exception:
        return None
    return keyring if getattr(backend, 'priority', 0) > 0 else None


def keychain_name() -> str | None:
    kr = _keyring()
    if kr is None:
        return None
    name = type(kr.get_keyring()).__module__
    if 'macOS' in name or 'OS_X' in name:
        return 'macOS Keychain'
    if 'Windows' in name:
        return 'Windows Credential Manager'
    if 'SecretService' in name or 'kwallet' in name.lower():
        return 'system keyring'
    return 'system keyring'


def keychain_get(name: str) -> str | None:
    kr = _keyring()
    try:
        return kr.get_password(bt.KEYRING_SERVICE, name) if kr else None
    except Exception:
        return None


def get_key(provider: str) -> tuple[str | None, str | None]:
    """(key, where it is stored): the keychain wins over .env / the environment."""
    name = KEY_NAMES[provider]
    key = keychain_get(name)
    if key:
        return key, 'keychain'
    if os.environ.get(name):
        return os.environ[name], 'env'
    return None, None


def mask(key: str) -> str:
    return (key[:7] + '…' + key[-4:]) if len(key) > 16 else '…' + key[-2:]


def key_status() -> dict:
    out = {}
    for provider in KEY_NAMES:
        key, source = get_key(provider)
        out[provider] = {'set': bool(key), 'source': source, 'hint': mask(key) if key else None}
    return out


def _write_env_key(name: str, value: str | None):
    """Set (or with None remove) NAME=... in .env, keeping every other line; owner-only permissions."""
    lines = ENV_FILE.read_text(encoding='utf-8').splitlines() if ENV_FILE.exists() else []
    pattern = re.compile(rf'^\s*(export\s+)?{re.escape(name)}\s*=')
    kept = [line for line in lines if not pattern.match(line)]
    if value is None and len(kept) == len(lines):
        return
    if value is not None:
        kept.append(f'{name}={value}')
    tmp = ENV_FILE.with_suffix('.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write('\n'.join(kept) + ('\n' if kept else ''))
    os.replace(tmp, ENV_FILE)
    os.chmod(ENV_FILE, 0o600)


def validate_key(provider: str, key: str):
    """Check the key with a free request (list models), so a typo is caught before a run."""
    try:
        if provider == 'anthropic':
            from anthropic import Anthropic
            Anthropic(api_key=key, timeout=20, max_retries=1).models.list(limit=1)
        else:
            from openai import OpenAI
            OpenAI(api_key=key, timeout=20, max_retries=1).models.list()
    except ImportError:
        pkg = 'anthropic' if provider == 'anthropic' else 'openai'
        raise ApiError(400, f"The '{pkg}' package is not installed: pip install {pkg}")
    except Exception as exc:
        status = getattr(exc, 'status_code', None)
        if status in (401, 403):
            raise ApiError(400, 'The provider rejected this key. Check that you copied the whole key.')
        # Never echo the key; provider messages do not contain it, but stay generic.
        raise ApiError(502, f'Could not verify the key ({type(exc).__name__}). Check your internet connection.')


def save_key(data: dict) -> dict:
    provider = data.get('provider')
    if provider not in KEY_NAMES:
        raise ApiError(400, 'Unknown provider')
    key = str(data.get('key') or '').strip()
    if not key or len(key) > 400 or any(c.isspace() for c in key):
        raise ApiError(400, 'Paste the API key (one line, no spaces)')
    validate_key(provider, key)
    name = KEY_NAMES[provider]
    with _key_lock:
        kr = _keyring()
        if kr is not None:
            kr.set_password(bt.KEYRING_SERVICE, name, key)
            # Do not leave a plain-text copy behind.
            _write_env_key(name, None)
            os.environ.pop(name, None)
        else:
            _write_env_key(name, key)
            os.environ[name] = key
    return key_status()


def delete_key(data: dict) -> dict:
    provider = data.get('provider')
    if provider not in KEY_NAMES:
        raise ApiError(400, 'Unknown provider')
    name = KEY_NAMES[provider]
    with _key_lock:
        kr = _keyring()
        if kr is not None:
            try:
                kr.delete_password(bt.KEYRING_SERVICE, name)
            except Exception:
                pass
        _write_env_key(name, None)
        os.environ.pop(name, None)
    return key_status()


# --------------------------------------------------------------------------- books

_book_cache: dict[str, tuple[float, dict]] = {}
_book_lock = threading.Lock()


def book_path(name: str) -> Path:
    path = BOOKS / Path(str(name)).name
    if path.suffix.lower() != '.epub' or not path.is_file():
        raise ApiError(404, 'Book not found')
    return path


def book_info(path: Path) -> dict:
    """Title, author and character counts of an EPUB (cached by modification time)."""
    mtime = path.stat().st_mtime
    with _book_lock:
        cached = _book_cache.get(path.name)
        if cached and cached[0] == mtime:
            return cached[1]
    _raw, _infos, _trees, paras, meta = bt.parse_epub(path)
    groups = bt.chapter_groups(paras)
    literary = [p for p in paras if not bt.is_nonliterary(p)]
    info = {
        'name': path.name,
        'size': path.stat().st_size,
        'title': meta['title'],
        'author': meta['author'],
        'chapters': len(groups),
        'chars': sum(len(p.text) for p in literary),
        'analysis_parts': len(bt.analysis_parts(paras)),
        # literary characters per chapter, in reading order, for estimates
        'chapter_chars': [[c, sum(len(p.text) for p in ps if not bt.is_nonliterary(p)),
                           bt.is_story_chapter(c, ps)] for c, ps in groups.items()],
        'para_chars': {p.id: len(p.text) for p in literary},
    }
    with _book_lock:
        _book_cache[path.name] = (mtime, info)
    return info


def public_book(info: dict) -> dict:
    return {k: v for k, v in info.items() if k not in ('chapter_chars', 'para_chars')} | {
        'story_chapters': sum(1 for _c, _n, story in info['chapter_chars'] if story)}


def output_names() -> set:
    """File names of translated EPUBs written by jobs, so they are not offered as sources."""
    names = set()
    for job_dir_ in BOOKS.glob('*_work'):
        output = Path(bt.read_json(job_dir_ / 'job.json', {}).get('output', ''))
        if output.name:
            names |= {output.name, output.stem + '_preview.epub'}
    return names


def list_books() -> list:
    BOOKS.mkdir(exist_ok=True)
    skip = output_names()
    out = []
    for path in sorted(BOOKS.glob('*.epub'), key=lambda p: p.stat().st_mtime, reverse=True):
        if path.name in skip:
            continue
        try:
            out.append(public_book(book_info(path)))
        except Exception as exc:  # a broken EPUB should not hide the others
            out.append({'name': path.name, 'error': str(exc)[:200]})
    return out


def save_upload(name: str, body: bytes) -> dict:
    name = SAFE_NAME.sub('_', Path(name).name).strip() or 'book.epub'
    if not name.lower().endswith('.epub'):
        raise ApiError(400, 'Upload an .epub file')
    if not body.startswith(b'PK'):
        raise ApiError(400, 'Not a valid EPUB (ZIP) file')
    BOOKS.mkdir(exist_ok=True)
    path = BOOKS / name
    tmp = path.with_suffix('.upload')
    tmp.write_bytes(body)
    try:
        bt.parse_epub(tmp)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise ApiError(400, f'Cannot read the EPUB: {exc}')
    os.replace(tmp, path)
    return public_book(book_info(path))


# --------------------------------------------------------------------------- estimate

# Tokens per literary source character (input, output) for each phase, and which model
# role pays for it. Calibrated against the README estimate (a ~575,000-character novel
# costs ~$10-13 with Sonnet 5.5 + Haiku 5.5, balanced quality). Prompt-cache savings
# are ignored, so real costs tend to land in the lower half of the range.
PHASE_TOKENS = {
    'analysis': (0, 0, 'analysis_model'),  # priced per call, see analysis_cost()
    'summary': (0.30, 0.03, 'qa_model'),
    'translation': (1.20, 1.00, 'model'),
    'qa': (0.80, 0.05, 'qa_model'),
    'repair': (0.15, 0.12, 'model'),
    'editorial': (0.45, 0.12, 'model'),
    'consistency': (0.60, 0.05, 'qa_model'),
}


def phase_cost(phase: str, chars: int, models: dict) -> float | None:
    tin, tout, role = PHASE_TOKENS[phase]
    price = bt.MODEL_PRICING_USD_PER_MILLION.get(models[role])
    if price is None:
        return None
    return (chars * tin * price['input'] + chars * tout * price['output']) / 1_000_000


# Reading the book is priced per call: its cost depends on how many reading parts and
# merges the book needs (see book_translator.analysis_parts), not only on its length.
# Tokens per call, measured on real runs with Claude Sonnet 5.5.
ANALYSIS_TOKENS = {
    'read_prompt': 1800, 'read_out': 2800,    # per reading part, plus the text itself
    'merge_in': 13000, 'merge_out': 4500,     # per merge of up to 4 notes
    'synth_in': 20000, 'synth_out': 6000,     # final bible
}


def analysis_cost(info: dict, models: dict) -> float | None:
    price = bt.MODEL_PRICING_USD_PER_MILLION.get(models['analysis_model'])
    if price is None:
        return None
    t = ANALYSIS_TOKENS
    parts = info['analysis_parts']
    merges = bt.merge_rounds(parts)
    tokens_in = info['chars'] / 4 + parts * t['read_prompt'] + merges * t['merge_in'] + t['synth_in']
    tokens_out = parts * t['read_out'] + merges * t['merge_out'] + t['synth_out']
    return (tokens_in * price['input'] + tokens_out * price['output']) / 1_000_000


def estimate(settings: dict) -> dict:
    info = book_info(book_path(settings.get('book')))
    models = resolved_models(settings)
    quality = settings.get('quality', 'balanced')
    preview = int(settings.get('preview_chapters') or 0)
    # Without a language yet, estimate as a new book (nothing translated, nothing cached).
    job_dir = workdir_for(info['name'], settings['language']) if str(settings.get('language') or '').strip() else None
    state = bt.read_json(job_dir / 'checkpoint.json', {}) if job_dir and job_dir.exists() else {}
    done = state.get('translations', {})

    if preview > 0:
        chapters = [c for c, _n, story in info['chapter_chars'] if story][:preview]
        wanted = set(chapters)
        chars = sum(n for c, n, _s in info['chapter_chars'] if c in wanted)
    else:
        chars = sum(n for pid, n in info['para_chars'].items() if pid not in done)

    phases = {'analysis': 0 if state.get('bible') else info['chars'], 'summary': chars, 'translation': chars}
    if quality != 'fast':
        phases['qa'] = chars * (2 if quality == 'thorough' else 1)
        phases['repair'] = chars * (1.3 if quality == 'thorough' else 1)
        if not settings.get('skip_editing'):
            phases['editorial'] = chars
    if preview == 0 and not settings.get('skip_consistency') and not state.get('consistency_complete'):
        phases['consistency'] = info['chars']

    costs = {p: phase_cost(p, n, models) for p, n in phases.items() if n and p != 'analysis'}
    if phases['analysis']:
        costs['analysis'] = analysis_cost(info, models)
    unknown = [models[PHASE_TOKENS[p][2]] for p, c in costs.items() if c is None]
    total = sum(c for c in costs.values() if c)
    return {
        'chars': chars,
        'book_chars': info['chars'],
        'already_translated': len(done) > 0,
        'analysis_cached': bool(state.get('bible')),
        'low': round(total * 0.9, 2),
        'high': round(total * 1.2, 2),
        'analysis': round(costs.get('analysis') or 0, 2),
        'unknown_models': sorted(set(unknown)),
    }


# --------------------------------------------------------------------------- jobs

class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def safe_language(language: str) -> str:
    """Readable target-language name for the model, e.g. 'czech' or 'brazilian portuguese'."""
    language = re.sub(r"[^\w\s()'-]+", '', str(language or ''), flags=re.UNICODE)
    language = ' '.join(language.split()).lower()[:40]
    if not language:
        raise ApiError(400, 'Choose a target language')
    return language


def language_slug(language: str) -> str:
    """File-name form of a language name: 'brazilian portuguese' -> 'brazilian_portuguese'."""
    return re.sub(r'\W+', '_', safe_language(language), flags=re.UNICODE).strip('_')


def workdir_for(book: str, language: str) -> Path:
    return BOOKS / f'{Path(book).stem}_{language_slug(language)}_work'


def job_dir(job_id: str) -> Path:
    path = BOOKS / Path(str(job_id)).name
    if not path.name.endswith('_work') or not (path / 'job.json').is_file():
        raise ApiError(404, 'Translation not found')
    return path


def resolved_models(settings: dict) -> dict:
    provider = settings.get('provider') or config()['default_provider']
    if provider not in ('anthropic', 'openai'):
        raise ApiError(400, 'Unknown provider')
    defaults = default_models(provider)
    return {k: (str(settings.get(k) or '').strip() or v) for k, v in defaults.items()}


WINDOWS = os.name == 'nt'


def pid_alive(pid) -> bool:
    if WINDOWS:
        # os.kill(pid, 0) would send Ctrl+C on Windows; ask the kernel instead.
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return False
            code = ctypes.c_ulong()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            kernel32.CloseHandle(handle)
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        except Exception:
            return False
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def is_running(job_id: str, prog: dict) -> bool:
    with PROCESS_LOCK:
        proc = PROCESSES.get(job_id)
        if proc is not None:
            if proc.poll() is None:
                return True
            PROCESSES.pop(job_id, None)
            return False
    # Started by an earlier server run: trust the pid only while the run reports progress.
    return prog.get('status') == 'running' and pid_alive(prog.get('pid'))


def job_status(path: Path) -> dict:
    job = bt.read_json(path / 'job.json', {})
    prog = bt.read_json(path / 'progress.json', {})
    running = is_running(path.name, prog)
    if running:
        status = 'running'
    elif not prog:
        status = 'new'
    elif prog.get('status') == 'done':
        status = 'preview_done' if prog.get('preview') else 'done'
    elif prog.get('status') == 'error':
        status = 'error'
    else:
        status = 'stopped'
    output = Path(job.get('output', ''))
    preview = output.with_name(output.stem + '_preview.epub')
    return {
        'id': path.name,
        'settings': job.get('settings', {}),
        'title': prog.get('title') or job.get('title') or job.get('settings', {}).get('book'),
        'author': prog.get('author') or job.get('author', ''),
        'status': status,
        'progress': prog,
        'has_output': output.name != '' and output.is_file(),
        'has_preview': output.name != '' and preview.is_file(),
        'has_bible': (path / 'book_bible.json').is_file(),
        'output_path': str(output) if output.name and output.is_file() else None,
        'preview_path': str(preview) if output.name and preview.is_file() else None,
        'updated': prog.get('updated') or job.get('created', 0),
    }


def list_jobs() -> list:
    BOOKS.mkdir(exist_ok=True)
    jobs = [job_status(p) for p in BOOKS.glob('*_work') if (p / 'job.json').is_file()]
    return sorted(jobs, key=lambda j: j['updated'] or 0, reverse=True)


def start_job(settings: dict) -> dict:
    book = book_path(settings.get('book'))
    info = book_info(book)
    language = safe_language(settings.get('language', 'czech'))
    provider = settings.get('provider') or config()['default_provider']
    models = resolved_models(settings)
    if provider not in KEY_NAMES:
        raise ApiError(400, 'Unknown provider')
    api_key, _source = get_key(provider)
    if not api_key:
        raise ApiError(400, f'Add your {"Anthropic" if provider == "anthropic" else "OpenAI"} API key first')
    quality = settings.get('quality', 'balanced')
    if quality not in ('fast', 'balanced', 'thorough'):
        raise ApiError(400, 'Invalid quality')
    preview = max(0, int(settings.get('preview_chapters') or 0))
    concurrency = min(16, max(1, int(settings.get('concurrency') or 4)))
    batch_chars = min(60000, max(2000, int(settings.get('batch_chars') or 20000)))

    workdir = workdir_for(book.name, language)
    workdir.mkdir(parents=True, exist_ok=True)
    job_id = workdir.name
    old = bt.read_json(workdir / 'job.json', {})
    if is_running(job_id, bt.read_json(workdir / 'progress.json', {})):
        raise ApiError(409, 'This translation is already running')
    old_models = {k: old.get('settings', {}).get(k) for k in models}
    if old and (workdir / 'checkpoint.json').exists() and old_models != models:
        raise ApiError(409, 'This book is in progress with other models ('
                       + ', '.join(f'{v}' for v in old_models.values())
                       + '). Keep the original models, otherwise it would have to be translated again.')

    output = BOOKS / f'{book.stem}_{language_slug(language)}.epub'
    clean = {'book': book.name, 'language': language, 'provider': provider, **models,
             'quality': quality, 'preview_chapters': preview, 'concurrency': concurrency,
             'batch_chars': batch_chars, 'skip_editing': bool(settings.get('skip_editing')),
             'skip_consistency': bool(settings.get('skip_consistency'))}
    bt.write_json(workdir / 'job.json', {'settings': clean, 'output': str(output),
                                         'title': info['title'], 'author': info['author'],
                                         'created': old.get('created') or time.time()})

    cmd = translator_command() + [str(book),
           '--language', language, '--provider', provider,
           '--model', models['model'], '--analysis-model', models['analysis_model'],
           '--qa-model', models['qa_model'], '--quality', quality,
           '--concurrency', str(concurrency), '--batch-chars', str(batch_chars),
           '--workdir', str(workdir), '--output', str(output)]
    if preview:
        cmd += ['--preview-chapters', str(preview)]
    if clean['skip_editing']:
        cmd.append('--skip-editing')
    if clean['skip_consistency']:
        cmd.append('--skip-consistency')

    rotate_logs(workdir)
    log = open(workdir / 'run.log', 'w', encoding='utf-8')
    log.write(f'===== {time.strftime("%Y-%m-%d %H:%M:%S")} '
              f'{"preview " + str(preview) + " chapter(s)" if preview else "full book"} =====\n')
    log.flush()
    # The translator replaces progress.json once it starts; remove the stale one so a
    # failure before that point is not reported as the previous run's result.
    (workdir / 'progress.json').unlink(missing_ok=True)
    # The key goes to the translator through its environment, never on the command line
    # (where other users could see it in the process list).
    env = {**os.environ, KEY_NAMES[provider]: api_key, 'BT_LOG_FILE': str(workdir / 'run.log')}
    proc = subprocess.Popen(cmd, cwd=DATA, env=env, stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, start_new_session=not WINDOWS,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if WINDOWS else 0)
    log.close()
    bt.write_json(workdir / 'progress.json', {'status': 'running', 'phase': 'starting', 'pid': proc.pid,
                                              'preview': preview, 'started': time.time(),
                                              'updated': time.time(), 'title': info['title'],
                                              'author': info['author']})
    with PROCESS_LOCK:
        PROCESSES[job_id] = proc
    return job_status(workdir)


KEPT_LOGS = 3


def rotate_logs(workdir: Path):
    """Start each run with an empty run.log; keep the last runs as run.1.log ... run.3.log."""
    current = workdir / 'run.log'
    if not current.exists():
        return
    (workdir / f'run.{KEPT_LOGS}.log').unlink(missing_ok=True)
    for i in range(KEPT_LOGS - 1, 0, -1):
        older = workdir / f'run.{i}.log'
        if older.exists():
            os.replace(older, workdir / f'run.{i + 1}.log')
    os.replace(current, workdir / 'run.1.log')


def translator_command() -> list[str]:
    """How to start the translator: the app binary itself when packaged, else the script."""
    if FROZEN:
        return [sys.executable, '--translate']
    return [sys.executable, '-u', str(HERE / 'book_translator.py')]


def stop_job(job_id: str) -> dict:
    path = job_dir(job_id)
    prog = bt.read_json(path / 'progress.json', {})
    with PROCESS_LOCK:
        proc = PROCESSES.get(job_id)
    pid = proc.pid if proc is not None else prog.get('pid')
    if not is_running(job_id, prog) or not pid:
        raise ApiError(409, 'The translation is not running')
    if WINDOWS:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        else:
            try:
                os.kill(int(pid), signal.SIGTERM)  # TerminateProcess on Windows
            except OSError:
                pass
    else:
        try:
            os.killpg(int(pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
        if proc is not None:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(int(pid), signal.SIGKILL)
    prog.update(status='stopped', updated=time.time())
    bt.write_json(path / 'progress.json', prog)
    return job_status(path)


# --------------------------------------------------------------------------- bible

BIBLE_MAX_ITEMS = 200
BIBLE_MAX_CHARS = 1000


def bible_line(item) -> str:
    """One bible entry as an editable line; a term found during translation is 'source = target'."""
    if isinstance(item, dict):
        return f"{item.get('source', '')} = {item.get('target', '')}".strip()
    return str(item)


def read_bible(job_id: str) -> dict:
    path = job_dir(job_id)
    bible = bt.read_json(path / 'checkpoint.json', {}).get('bible')
    if not bible:
        raise ApiError(404, 'The translation bible is written when the book has been read. Run a preview first.')
    return {'sections': {k: [bible_line(x) for x in bible.get(k) or []] for k in bt.BIBLE_KEYS},
            'running': is_running(path.name, bt.read_json(path / 'progress.json', {}))}


def save_bible(job_id: str, data: dict) -> dict:
    """Replace the bible's entries with the edited lines.

    The translator reads the bible from checkpoint.json when it starts, so edits are refused
    while it runs (it would overwrite them). A line left as it was keeps its original entry,
    so terms found during translation stay structured; edited and new lines become rules.
    """
    path = job_dir(job_id)
    if is_running(path.name, bt.read_json(path / 'progress.json', {})):
        raise ApiError(409, 'Stop the translation before editing the bible')
    sections = data.get('sections')
    if not isinstance(sections, dict) or set(sections) - set(bt.BIBLE_KEYS):
        raise ApiError(400, 'Invalid bible')
    checkpoint = path / 'checkpoint.json'
    state = bt.read_json(checkpoint, None)
    if not isinstance(state, dict) or not state.get('bible'):
        raise ApiError(404, 'The translation bible does not exist yet')
    bible = dict(state['bible'])
    for key, lines in sections.items():
        if not isinstance(lines, list) or not all(isinstance(x, str) for x in lines):
            raise ApiError(400, 'Invalid bible')
        lines = [' '.join(x.split()) for x in lines]
        lines = [x for x in lines if x]
        if len(lines) > BIBLE_MAX_ITEMS or any(len(x) > BIBLE_MAX_CHARS for x in lines):
            raise ApiError(400, f'Keep each section under {BIBLE_MAX_ITEMS} lines '
                                f'of at most {BIBLE_MAX_CHARS} characters')
        if not lines and key not in bible:
            continue
        original = {}
        for item in bible.get(key) or []:
            original.setdefault(' '.join(bible_line(item).split()), item)
        bible[key] = [original.get(x, x) for x in lines]
    changed = bible != state['bible']
    if changed:
        state['bible'] = bible
        bt.write_json(checkpoint, state)
        bt.write_json(path / 'book_bible.json', bible)
    return {'changed': changed}


def read_log(job_id: str, lines: int = 200) -> str:
    path = job_dir(job_id) / 'run.log'
    if not path.exists():
        return ''
    with open(path, 'rb') as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - 200_000))
        text = f.read().decode('utf-8', 'replace')
    return '\n'.join(text.splitlines()[-lines:])


def reveal_file(job_id: str, kind: str) -> dict:
    """Show a job's EPUB in the system file manager (Finder, Explorer, or the folder on Linux)."""
    path = download_path(job_id, kind)
    if sys.platform == 'darwin':
        cmd = ['open', '-R', str(path)]
    elif WINDOWS:
        cmd = ['explorer', f'/select,{path}']
    else:
        cmd = ['xdg-open', str(path.parent)]
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise ApiError(500, f'Could not open the folder: {exc}')
    return {'ok': True, 'path': str(path)}


def download_path(job_id: str, kind: str) -> Path:
    job = bt.read_json(job_dir(job_id) / 'job.json', {})
    output = Path(job.get('output', ''))
    if kind == 'preview':
        output = output.with_name(output.stem + '_preview.epub')
    if output.parent != BOOKS or not output.is_file():
        raise ApiError(404, 'The file does not exist yet')
    return output


# --------------------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = 'BookTranslator/1.0'

    def log_message(self, fmt, *args):  # keep the console quiet; errors are still reported
        pass

    # -- helpers
    def local_request(self) -> bool:
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0].strip('[]')
        return host in ('127.0.0.1', 'localhost', '::1')

    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def body(self) -> bytes:
        length = int(self.headers.get('Content-Length') or 0)
        if length > MAX_UPLOAD:
            raise ApiError(413, 'File too large')
        return self.rfile.read(length)

    def json_body(self) -> dict:
        if not (self.headers.get('Content-Type') or '').startswith('application/json'):
            raise ApiError(415, 'Expected JSON')
        try:
            data = json.loads(self.body() or b'{}')
        except ValueError:
            raise ApiError(400, 'Invalid JSON')
        if not isinstance(data, dict):
            raise ApiError(400, 'Invalid JSON')
        return data

    def dispatch(self, method: str):
        if not self.local_request():
            return self.send_json({'error': 'Forbidden'}, 403)
        # POSTs must carry a custom header: a browser only sends one cross-origin after a
        # CORS preflight, which this server never approves.
        if method == 'POST' and self.headers.get('X-Translator') != '1':
            return self.send_json({'error': 'Forbidden'}, 403)
        url = urlparse(self.path)
        parts = [p for p in url.path.split('/') if p]
        query = parse_qs(url.query)
        try:
            if method == 'GET' and not parts:
                return self.send_file(INDEX, 'text/html; charset=utf-8')
            if method == 'GET' and parts == ['help']:
                return self.send_file(HELP, 'text/html; charset=utf-8')
            if parts[:1] != ['api']:
                return self.send_json({'error': 'Not found'}, 404)
            route = parts[1:]
            if method == 'GET' and route == ['config']:
                return self.send_json(config())
            if method == 'GET' and route == ['books']:
                return self.send_json(list_books())
            if method == 'POST' and route == ['books']:
                name = (query.get('name') or ['book.epub'])[0]
                return self.send_json(save_upload(name, self.body()))
            if method == 'POST' and route == ['keys']:
                return self.send_json(save_key(self.json_body()))
            if method == 'POST' and route == ['keys', 'delete']:
                return self.send_json(delete_key(self.json_body()))
            if method == 'POST' and route == ['quit']:
                # Running translations are separate processes and keep going.
                # Shut down shortly after, so this response is delivered first.
                threading.Timer(0.5, SERVER.shutdown).start()
                return self.send_json({'ok': True})
            if method == 'POST' and route == ['estimate']:
                return self.send_json(estimate(self.json_body()))
            if method == 'GET' and route == ['jobs']:
                return self.send_json(list_jobs())
            if method == 'POST' and route == ['jobs']:
                return self.send_json(start_job(self.json_body()))
            if len(route) == 3 and route[0] == 'jobs':
                job_id, action = route[1], route[2]
                if method == 'POST' and action == 'stop':
                    return self.send_json(stop_job(job_id))
                if method == 'GET' and action == 'bible':
                    return self.send_json(read_bible(job_id))
                if method == 'POST' and action == 'bible':
                    return self.send_json(save_bible(job_id, self.json_body()))
                if method == 'GET' and action == 'log':
                    return self.send_json({'log': read_log(job_id)})
                if method == 'POST' and action == 'reveal':
                    return self.send_json(reveal_file(job_id, self.json_body().get('kind', 'final')))
                if method == 'GET' and action == 'download':
                    kind = (query.get('kind') or ['final'])[0]
                    path = download_path(job_id, kind)
                    return self.send_file(path, 'application/epub+zip', download=path.name)
            return self.send_json({'error': 'Not found'}, 404)
        except ApiError as exc:
            return self.send_json({'error': str(exc)}, exc.status)
        except Exception as exc:
            print(f'Error handling {method} {self.path}: {exc!r}', file=sys.stderr)
            return self.send_json({'error': f'Server error: {exc}'}, 500)

    def send_file(self, path: Path, content_type: str, download: str | None = None):
        data = path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        if download:
            from urllib.parse import quote
            self.send_header('Content-Disposition', f"attachment; filename*=UTF-8''{quote(download)}")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.dispatch('GET')

    def do_POST(self):
        self.dispatch('POST')


class AppServer(ThreadingHTTPServer):
    """HTTP server that never shares its port with another process.

    The standard server sets SO_REUSEADDR, which on Windows lets a second process bind
    a port that is already in use; there, ask for exclusive use instead.
    """
    allow_reuse_address = os.name != 'nt'
    daemon_threads = True

    def server_bind(self):
        if os.name == 'nt':
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def running_instance(port: int) -> bool:
    """True if a Book Translator server already answers on this port."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/config', timeout=1.5) as r:
            return 'default_provider' in json.loads(r.read().decode('utf-8'))
    except Exception:
        return False


def run_translator(argv: list[str]):
    """Desktop app only: run book_translator in this process (started by the server)."""
    # A windowed Windows/macOS build may have no usable stdout/stderr; then write the
    # log to the file the server reads (the server passes its path).
    log_file = os.environ.get('BT_LOG_FILE')
    if log_file and (sys.stdout is None or sys.stderr is None):
        stream = open(log_file, 'a', encoding='utf-8', buffering=1)
        sys.stdout = sys.stdout or stream
        sys.stderr = sys.stderr or stream
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    sys.argv = [sys.argv[0]] + argv
    bt.run()


def main():
    global BOOKS, SERVER
    if sys.argv[1:2] == ['--translate']:
        return run_translator(sys.argv[2:])
    ap = argparse.ArgumentParser(description='Local web interface for book_translator.py')
    ap.add_argument('--port', type=int, default=8000)
    ap.add_argument('--books', type=Path, default=BOOKS,
                    help='Folder for EPUBs, checkpoints and translations (default: %(default)s)')
    ap.add_argument('--open', action=argparse.BooleanOptionalAction, default=FROZEN,
                    help='Open the app in the web browser (default: on in the desktop app)')
    args = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    BOOKS = args.books.resolve()
    BOOKS.mkdir(parents=True, exist_ok=True)

    # Opening the desktop app twice should just show the running one.
    server = None
    for port in range(args.port, args.port + 20):
        if running_instance(port):
            print(f'Book Translator is already running: http://127.0.0.1:{port}')
            if args.open:
                webbrowser.open(f'http://127.0.0.1:{port}/')
            return
        try:
            server = AppServer(('127.0.0.1', port), Handler)
            break
        except OSError:
            continue  # port taken by another program
    if server is None:
        sys.exit(f'No free port between {args.port} and {args.port + 19}')
    SERVER = server
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    print(f'Book translator: {url}  (Ctrl+C to stop the server; '
          'running translations continue and can be resumed)')
    if args.open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
