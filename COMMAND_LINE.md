# Command line

Everything the app does is also available from the terminal through `book_translator.py`. This is useful for scripting, for running on a server, or if you prefer the terminal. For the app, see the [README](README.md).

Requires Python 3.10 or newer and the packages in `requirements.txt`:

```bash
git clone https://github.com/LanceDance/translate_epub.git
cd translate_epub
pip install -r requirements.txt
```

## Usage

```bash
python book_translator.py <book.epub> [options]
```

## Use a Chat Completions server

For a local server that does not implement the Responses API, choose
`compatible`. Include the API prefix in the URL and use a model served there:

```bash
python book_translator.py "book.epub" --provider compatible --base-url http://localhost:8000/v1 --model local-model --preview-chapters 1
```

Only use an endpoint you trust with the book. Set `COMPATIBLE_API_KEY` to a
key for that server if needed. Without one, the SDK sends a placeholder
(`local`), never your saved OpenAI or Anthropic key. All phases use the
specified model unless you override analysis or QA. The model must follow
the translator's JSON instructions. Prices are unknown even for familiar
model names. Use a separate work directory when switching providers.

## Examples

```bash
# Translate to Czech with Claude (Sonnet 5.5 + Haiku 5.5)
python book_translator.py "book.epub" --provider anthropic --language czech

# Higher quality: Opus 5.5 for translation and repairs
python book_translator.py "book.epub" --provider anthropic --model claude-opus-5-5

# Preview: translate only the first two story chapters, export book_czech_preview.epub
python book_translator.py "book.epub" --provider anthropic --preview-chapters 2

# Resume an interrupted run (or continue after a preview): run the same command again

# Rebuild the EPUB from an existing checkpoint without any API calls
python book_translator.py "book.epub" --workdir "book_czech_work" --export-only
```

## Options

| Option | Default | Description |
|---|---|---|
| `--language`, `-l` | `czech` | Target language (any language name) |
| `--provider` | `openai` or `TRANSLATOR_PROVIDER` | `anthropic`, `openai` or `compatible` |
| `--base-url` | Required for `compatible` | Chat Completions API root |
| `--api-key` | `.env` or keychain | Overrides `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` |
| `--model` | `claude-sonnet-5-5` / `gpt-5.6-sol` | Translation, repair and editorial read |
| `--analysis-model` | translation model / `gpt-5.6-terra` | Bible analysis and glossary updates |
| `--qa-model` | `claude-haiku-5-5` / `gpt-5.6-luna` | QA, chapter summaries, consistency audit |
| `--quality` | `balanced` | `fast` = translation only; `balanced` = translation + QA + repair + editorial read; `thorough` = as balanced, plus a second QA pass after repair |
| `--batch-chars` | `20000` | Approximate source characters per batch |
| `--concurrency` | `4` | Parallel API calls (chapters, analysis parts, audit windows); use `1`–`2` if you hit rate limits (HTTP 429) |
| `--workdir` | `<book>_<language>_work` | Checkpoint and report directory |
| `--output` | `<book>_<language>.epub` | Output EPUB |
| `--skip-consistency` | off | Skip the final consistency audit |
| `--skip-editing` | off | Skip the editorial read of finished chapters |
| `--preview-chapters N` | off | Translate only the first N story chapters (front matter, dedications, epigraphs and notes are skipped) and export `<output>_preview.epub` |
| `--export-only` | off | Build the EPUB from the checkpoint, no API calls |
| `--verbose` | off | Debug logging |

The command line finds API keys in this order:
1. `--api-key`
2. the environment or `.env`
3. the system keychain, for a key added in the app

## Configuration (`.env`)

Optional. Put a `.env` file next to `book_translator.py` (or in the current directory). Command-line options always override it. Never commit `.env`.

```ini
TRANSLATOR_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
# optional overrides:
# ANTHROPIC_MODEL=claude-sonnet-5-5
# ANTHROPIC_ANALYSIS_MODEL=claude-sonnet-5-5
# ANTHROPIC_QA_MODEL=claude-haiku-5-5

# OpenAI
# TRANSLATOR_PROVIDER=openai
# OPENAI_API_KEY=sk-...
# OPENAI_MODEL=gpt-5.6-sol
# OPENAI_ANALYSIS_MODEL=gpt-5.6-terra
# OPENAI_QA_MODEL=gpt-5.6-luna
```

## Checkpoints

A book's checkpoint is tied to the EPUB, the language and the models. If you change a model for a book that is already partly translated, the translator refuses to continue rather than mixing results. Use a new `--workdir` (this starts the book again).

## Changing a decision in the bible

The working folder of a book is `<book>_<language>_work`. Where it is depends on how you run Book Translator:

| How you run it | Folder |
|---|---|
| Command line | Next to the EPUB, or `--workdir` |
| App from source | `books/` next to `app.py` |
| Desktop app on macOS | `~/Library/Application Support/Book Translator/books/` |
| Desktop app on Windows | `%APPDATA%\Book Translator\books\` |
| Desktop app on Linux | `~/.local/share/Book Translator/books/` |

Run a preview first, then open `book_bible.json` in the book's working folder. Check especially `address`, `naming` and `characters`.

To change a decision, edit the `bible` entry in `checkpoint.json` in the same folder. `book_bible.json` is only a readable copy and edits there are overwritten.

Then press **Rerun preview** in the app, or run the preview command again. The preview chapters are retranslated with the new decisions. A whole-book run never retranslates finished chapters.

No automated step replaces a human reader: read at least the preview carefully.

## Files

The translated EPUBs are next to the working folder (see the table in [Changing a decision in the bible](#changing-a-decision-in-the-bible)).

| File | Description |
|---|---|
| `<book>_<language>.epub` | Translated EPUB |
| `<book>_<language>_preview.epub` | Preview EPUB (only the preview chapters translated) |
| `<workdir>/checkpoint.json` | All translations, summaries, bible and token usage (resume support) |
| `<workdir>/book_bible.json` | Readable copy of the translation bible |
| `<workdir>/qa_report.json` | QA, editorial and consistency issues, unresolved items, cost summary |
| `<workdir>/progress.json` | Current phase, progress and running cost |
| `<workdir>/job.json`, `<workdir>/run.log` | App only: the run's settings and the log of the current run; the three previous runs are kept as `run.1.log` to `run.3.log` |

## Helper scripts

Neither script calls the API.

**`scan_epub_english_leakage.py`** scans a finished EPUB for paragraphs where English prose remained in the translation.

```bash
python scan_epub_english_leakage.py book_czech.epub
# remove flagged paragraphs from the checkpoint so a rerun retranslates only them:
python scan_epub_english_leakage.py book_czech.epub --workdir book_czech_work --apply
```

**`find_translation_duplicates.py`** finds checkpoint entries where the source text was echoed next to the translation.

```bash
python find_translation_duplicates.py book.epub --workdir book_czech_work [--apply]
```

After `--apply`, run `book_translator.py` again with the same `--workdir`; only the removed paragraphs are retranslated.
