#!/usr/bin/env python3
"""Smoke test for a packaged Book Translator binary (used by CI on macOS, Windows and Linux).

    python packaging/smoke_test.py <path to the BookTranslator executable>

Starts the app with a temporary data folder, checks the pages, uploads a generated test
EPUB, starts a preview translation (the API is pointed at a closed local port, so nothing
leaves the machine and no key is needed), waits until the translator process reports
progress, stops it, checks that opening the app again finds the running instance, and quits.
Uses only the standard library.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

PORT = 8799
BASE = f'http://127.0.0.1:{PORT}'


def make_epub(path: Path):
    """A minimal valid EPUB with one story chapter of generated text."""
    para = ('The lighthouse keeper climbed the stairs again, counting each step as his father had taught him, '
            'and at the top he wound the clock that nobody else remembered. ')
    body = ''.join(f'<p>{para * 3}</p>' for _ in range(12))
    files = {
        'mimetype': 'application/epub+zip',
        'META-INF/container.xml': '<?xml version="1.0"?><container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
            '</rootfiles></container>',
        'OEBPS/content.opf': '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="2.0" '
            'unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            '<dc:title>Smoke Test Book</dc:title><dc:creator>CI</dc:creator><dc:identifier id="id">smoke</dc:identifier>'
            '<dc:language>en</dc:language></metadata><manifest>'
            '<item id="c1" href="chapter1.xhtml" media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="c1"/></spine></package>',
        'OEBPS/chapter1.xhtml': '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml">'
            f'<head><title>Chapter One</title></head><body><h1>Chapter One</h1>{body}</body></html>',
    }
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('mimetype', files.pop('mimetype'), compress_type=zipfile.ZIP_STORED)
        for name, data in files.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)


def request(path: str, data: bytes | None = None, json_body: dict | None = None, timeout: float = 10):
    headers = {'X-Translator': '1'}
    if json_body is not None:
        data = json.dumps(json_body).encode()
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method='POST' if data is not None else 'GET')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        return json.loads(body) if r.headers.get_content_type() == 'application/json' else body


def wait_for(check, what: str, timeout: float = 60):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            result = check()
            if result:
                return result
        except Exception as exc:  # server not up yet, job not started yet...
            last = exc
        time.sleep(0.5)
    raise SystemExit(f'FAIL: timed out waiting for {what} (last error: {last})')


def main():
    binary = Path(sys.argv[1]).resolve()
    tmp = Path(tempfile.mkdtemp(prefix='bt-smoke-'))
    env = {**os.environ, 'HOME': str(tmp), 'APPDATA': str(tmp), 'XDG_DATA_HOME': str(tmp),
           'USERPROFILE': str(tmp), 'ANTHROPIC_API_KEY': 'sk-ant-smoke-test-not-a-real-key-0000',
           'ANTHROPIC_BASE_URL': 'http://127.0.0.1:9', 'TRANSLATOR_PROVIDER': 'anthropic'}
    log = open(tmp / 'server.log', 'w')
    server = subprocess.Popen([str(binary), '--no-open', '--port', str(PORT)], env=env, stdout=log,
                              stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    ok = False
    try:
        config = wait_for(lambda: request('/api/config'), 'the server to start', 90)
        assert config['desktop'] is True, config
        print('ok: server running, desktop mode, keychain =', config['keychain'])
        assert b'Book Translator' in request('/'), 'index page'
        assert b'How a book is translated' in request('/help'), 'help page'
        print('ok: pages served')

        epub = tmp / 'smoke.epub'
        make_epub(epub)
        book = request('/api/books?name=smoke.epub', data=epub.read_bytes())
        assert book['title'] == 'Smoke Test Book' and book['story_chapters'] == 1, book
        est = request('/api/estimate', json_body={'book': 'smoke.epub', 'language': 'czech', 'preview_chapters': 1})
        assert est['high'] > 0, est
        print('ok: upload and estimate')

        job = request('/api/jobs', json_body={'book': 'smoke.epub', 'language': 'czech',
                                              'provider': 'anthropic', 'preview_chapters': 1})
        job_id = job['id']

        def translator_started():
            jobs = request('/api/jobs')
            j = next(x for x in jobs if x['id'] == job_id)
            return j['status'] == 'running' and j['progress'].get('phase') == 'analysis' and j
        wait_for(translator_started, 'the translator process to start reading the book', 90)
        log_text = request(f'/api/jobs/{job_id}/log')['log']
        assert 'Book: Smoke Test Book' in log_text, log_text[-2000:]
        print('ok: translator process started from the packaged binary and logs to run.log')

        stopped = request(f'/api/jobs/{job_id}/stop', json_body={})
        assert stopped['status'] == 'stopped', stopped
        print('ok: translation stopped')

        second = subprocess.run([str(binary), '--no-open', '--port', str(PORT)], env=env, timeout=60,
                                capture_output=True, text=True)
        assert second.returncode == 0, second
        print('ok: second launch found the running instance')

        request('/api/quit', json_body={})
        server.wait(timeout=30)
        print('ok: quit')
        ok = True
    finally:
        if server.poll() is None:
            server.kill()
        log.close()
        if not ok:
            print('--- server log ---')
            print((tmp / 'server.log').read_text(errors='replace')[-4000:])
            for run_log in tmp.rglob('run.log'):
                print(f'--- {run_log} ---')
                print(run_log.read_text(errors='replace')[-4000:])
    print('SMOKE TEST PASSED')


if __name__ == '__main__':
    main()
