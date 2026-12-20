# Book Translator

**Translate EPUB novels with AI, the way a literary translator would.**

Book Translator is a free, open-source app that runs on your computer. You drop in an EPUB, choose a language and get back a translated EPUB. It uses **Claude** (Anthropic) or **GPT** (OpenAI) with your own API key. Before translating, it reads the whole book and fixes names, tone and forms of address for every chapter. After translating, it checks and edits each chapter.

[Project page](https://lancedance.github.io/translate_epub/) · [Buy me a coffee](https://buymeacoffee.com/lancemakedance) · [Report a problem](https://github.com/LanceDance/translate_epub/issues)

![The Book Translator app: a selected book, target-language tiles, the choice between a preview and the whole book with cost estimates, and a list of running and finished translations](docs/screenshots/app-light.png)

---

## Features

- **Reads the whole book first.** Late reveals, genders and relationships are known before the first sentence is translated.
- **Translation bible.** These decisions are binding for every chapter:
  - characters
  - formal and informal address (e.g. Czech *vykání/tykání*)
  - name forms
  - speech styles
  - glossary
  - wordplay
- **Checked and edited.** Every batch is checked against the original and repaired where needed. Every chapter also gets an editorial read in the target language, which removes phrases that sound translated.
- **Your EPUB, intact.** Chapters, italics, links and the table of contents are kept.
- **Preview before you pay.** Translate the first chapters for a few dollars, read them, then translate the rest. Every run shows a cost estimate before it starts.
- **Private by design.** Everything runs locally. Your API key is stored encrypted in the system keychain. Your books are sent only to the AI provider you choose.
- **Any target language.** Pick a common language from the tiles or type any other one.

---

## Quick start

You need an API key from [Anthropic](https://console.anthropic.com/settings/keys) or [OpenAI](https://platform.openai.com/api-keys) with some credit on the account.

### Download the app (no Python needed)

| System | Download |
|---|---|
| macOS, Apple Silicon | [BookTranslator-macos-apple-silicon.dmg](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-macos-apple-silicon.dmg) |
| macOS, Intel | [BookTranslator-macos-intel.dmg](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-macos-intel.dmg) |
| Windows 10/11, 64-bit | [BookTranslator-windows-x64.zip](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-windows-x64.zip) |
| Linux, x86_64 | [BookTranslator-linux-x86_64.AppImage](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-linux-x86_64.AppImage) |

The app is not signed with a paid developer certificate, so the first launch needs one confirmation:

- **macOS:** open the `.dmg` and drag Book Translator to Applications. On the first launch macOS says it cannot verify the developer: open *System Settings → Privacy & Security* and click *Open Anyway*.
- **Windows:** unzip and run `BookTranslator.exe`. If SmartScreen warns you, click *More info → Run anyway*.
- **Linux:** run `chmod +x BookTranslator-linux-x86_64.AppImage`, then start the file.

The app opens in your web browser.

### Run from source

Requires Python 3.10 or newer.

```bash
git clone https://github.com/LanceDance/translate_epub.git
cd translate_epub
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:8000> in your browser.

### First translation

In the app:

1. Click **Anthropic + key** in the top right and paste your API key.
2. Drop an EPUB onto the page, or click the upload area to choose a file.
3. Choose the target language, keep **Preview** selected and press **Start preview**.
4. Download the preview and read it. If you like it, press **Translate the whole book**.
5. Download the finished translation.

You can close the browser tab at any time; the translation keeps running. The **How it works** page in the app (<http://127.0.0.1:8000/help>) explains every step, setting and file.

---

## The app

- **Book:** drop an EPUB, or click to upload. Books you added before are listed for one-click reuse.
- **Translation settings:**
  - Target language: tiles for common languages, or type any language.
  - Provider: Anthropic or OpenAI.
  - Quality: balanced, thorough or fast.
  - Advanced: models, parallel requests and batch size.
- **Preview or whole book:** each option shows its own cost estimate, based on the book's length and the selected models. After a preview, the whole-book estimate covers only the remaining chapters.
- **Progress:**
  - Live phase: reading the book, translating chapters, consistency audit or export.
  - Chapters and paragraphs done, running cost, elapsed time and the full log.
- **Stop and resume:** "Resume" continues from the last saved batch, so nothing finished is paid for twice.
- **Downloads:** the preview and the finished translation.

Every translation runs as a separate process. Closing the browser tab, or stopping the app with Ctrl+C, does not stop it. Its progress shows again when you restart `python app.py`.

Uploaded books, translations and working files are stored in the `books/` folder. Use `--port` to change the port and `--books` to use another folder.

### API keys and privacy

The translator uses your own API key; the provider bills your account.

- **Adding a key:** click the provider badge in the top right of the app and paste the key. It is verified with the provider by a free request before it is saved.
- **Where it is stored:** in the system keychain (macOS Keychain, Windows Credential Manager or Linux Secret Service) through the optional `keyring` package, which is in `requirements.txt`. Without `keyring`, the key goes to `.env`, readable only by your user account.
- **Who sees it:** the full key is never sent back to the browser. The translator process receives it through its environment, not its command line.
- **Local only:** the app listens only on `127.0.0.1` and rejects requests from other web pages. A website you visit cannot start a paid translation or change your key.

---

## How a book is translated

1. **Full read and translation bible.** The model reads the *complete* book in parts of ~40,000 characters. Its notes are merged into one binding translation bible (`book_bible.json`) with decisions for the whole book:
   - `characters`: gender, role, target-language name forms and nicknames
   - `address`: formal/informal address between characters (Czech *vykání/tykání*), including where it changes
   - `naming`: feminine surname forms (e.g. Czech *-ová*), declension of foreign names, ranks and titles
   - `speech`: how each distinctive character speaks (register, slang, swearing level)
   - `wordplay`: puns, verses and jokes that need a creative equivalent rather than a literal translation
   - `glossary`, `recurring_motifs`, `conventions` (realia, quotations, typography), `risks` (ambiguities, late reveals)

   Because these decisions exist before translation starts, chapters translated in parallel stay consistent.
2. **Chapter summaries.** Each chapter gets a short summary (scenes, characters, ambiguous pronouns) that is used as context.
3. **Translation.** Paragraphs are sent in batches of ~20,000 characters. One call translates, revises and line-edits in a single pass. The last translated paragraphs and the next source lines are passed as context for continuity.
4. **QA.** A cheap model checks each batch for critical or major defects only:
   - missing meaning
   - wrong name, gender or referent
   - English left next to the translation
   - broken markup
5. **Repair.** Only the paragraphs flagged by QA are sent back to the translation model.
6. **Editorial read.** Like a publisher's editor, the model reads each finished chapter *in the target language only, without the original*. It flags paragraphs that read unnaturally:
   - calques and awkward rhythm
   - repeated words
   - breaks in continuity, also at the seams between batches
   - address or name forms that contradict the bible

   Only flagged paragraphs are rewritten, with the source as the authority on meaning. If this step fails, the translation is kept and the chapter is edited again on the next run.
7. **Glossary update.** After each chapter, new recurring names and terms are added to the glossary as *tentative* entries.
8. **Consistency audit.** Paragraphs that mention glossary terms or characters are checked for inconsistent names, titles and gender. Flagged paragraphs are repaired.
9. **Export.** The translation is written back into the original XHTML. Inline formatting (italics, bold, links) is kept and compact book typography is applied.

Inline formatting is preserved via synthetic markers `⟦T0⟧ ⟦T1⟧ …`. The EPUB is never written if any paragraph's markup could not be restored.

### Changing a decision in the bible

Run a preview first, then check `books/<book>_<language>_work/book_bible.json`, especially `address`, `naming` and `characters`.

To change a decision, edit the `bible` entry in `checkpoint.json` in the same folder. `book_bible.json` is only a readable copy and edits there are overwritten.

Then press **Rerun preview** in the app, or run the preview command again. The preview chapters are retranslated with the new decisions. A whole-book run never retranslates finished chapters.

No automated step replaces a human reader: read at least the preview carefully.

---

## Models and costs

The app is free; you pay your AI provider for the text it processes. Default models:

| Phase | Anthropic | OpenAI |
|---|---|---|
| Translation, repair, editorial read | Claude Sonnet 5.5 | GPT-5.6 Sol |
| Analysis, glossary | Claude Sonnet 5.5 | GPT-5.6 Terra |
| QA, summaries, consistency | Claude Haiku 5.5 | GPT-5.6 Luna |

Typical cost with the Anthropic defaults (December 2026 list prices, `balanced` quality):

| Book | Preview (2 chapters) | Whole book |
|---|---|---|
| ~350-page novel (~575,000 characters) | ~$2.5–3 | ~$10–13 |
| ~450-page novel (~735,000 characters) | ~$2.5–3.5 | ~$13–16 |

**What is included:**
- The preview includes reading the full book and building the bible (~$1.5–2), which is not paid again for the whole book.
- The whole-book figure includes ~$1–1.5 for the editorial read.
- Add ~20 % for retries.

**Other models:** Opus 5.5 roughly doubles the translation phase. GPT-5.6 Sol ($5/$30) costs about 2.8× as much as Sonnet 5.5 for the translation phase.

**Cost optimisations:**
- The stable core of the bible is part of the system prompt, so the provider's **prompt cache** serves it at a fraction of the input price.
- Tentative glossary entries are sent only to batches in which the term occurs.
- QA, chapter summaries and the consistency audit run on the cheap model.
- Repairs and editorial rewrites send only the flagged paragraphs.
- Front and back matter (cover, title page, copyright, table of contents) is not translated.

The log prints the cost per phase at the end of a run, including the input tokens served from the prompt cache (`in=… (cached …)`). If `cached` stays at 0, prompt caching is not working.

Prices for the estimates and cost reports are in `MODEL_PRICING_USD_PER_MILLION` in `book_translator.py`. Cached-input prices are partly estimates; update the table when prices change.

---

## Command line

Everything the app does is also available from the terminal through `book_translator.py`. This is useful for scripting or for running on a server.

```bash
python book_translator.py <book.epub> [options]
```

### Examples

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

### Options

| Option | Default | Description |
|---|---|---|
| `--language`, `-l` | `czech` | Target language (any language name) |
| `--provider` | `openai` or `TRANSLATOR_PROVIDER` | `anthropic` or `openai` |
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

### Configuration (`.env`)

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

### Checkpoints

A book's checkpoint is tied to the EPUB, the language and the models. If you change a model for a book that is already partly translated, the translator refuses to continue rather than mixing results. Use a new `--workdir` (this starts the book again).

---

## Files

In the app, all of these are in `books/`; on the command line, next to the EPUB.

| File | Description |
|---|---|
| `<book>_<language>.epub` | Translated EPUB |
| `<book>_<language>_preview.epub` | Preview EPUB (only the preview chapters translated) |
| `<workdir>/checkpoint.json` | All translations, summaries, bible and token usage (resume support) |
| `<workdir>/book_bible.json` | Readable copy of the translation bible |
| `<workdir>/qa_report.json` | QA, editorial and consistency issues, unresolved items, cost summary |
| `<workdir>/progress.json` | Current phase, progress and running cost |
| `<workdir>/job.json`, `<workdir>/run.log` | App only: the run's settings and its log |

---

## Building the desktop app

The desktop app is the same code packaged with PyInstaller, with Python and all libraries included, so users do not need Python.

The same binary runs two ways:
- **Default:** it runs the local server and opens the browser.
- **With `--translate` as the first argument:** it runs the translator. The server starts translations this way.

In the packaged app, books, translations and settings are stored in the user's application-data folder:

| System | Folder |
|---|---|
| macOS | `~/Library/Application Support/Book Translator` |
| Windows | `%APPDATA%\Book Translator` |
| Linux | `~/.local/share/Book Translator` |

Releases are built by GitHub Actions (`.github/workflows/desktop.yml`):
- **Builds:** macOS (Apple Silicon and Intel), Windows and Linux.
- **Tests:** each packaged binary is run through `packaging/smoke_test.py`.
- **Publishing:** a version tag publishes all four files to a GitHub release:

```bash
git tag v0.1.0 && git push origin v0.1.0
```

To build locally on macOS (`.app` and `.dmg` for the current architecture) or Linux (AppImage):

```bash
packaging/build_macos.sh 0.1.0   # -> dist/Book Translator.app, dist/BookTranslator-macos-apple-silicon.dmg
packaging/build_linux.sh 0.1.0   # -> dist/BookTranslator-linux-x86_64.AppImage
```

The script creates a throwaway virtual environment in `build/`, generates the icons (`packaging/make_icon.py`) and runs `packaging/book_translator.spec`.

The build is signed ad hoc, not with an Apple Developer ID. A downloaded copy therefore needs to be allowed once: System Settings → Privacy & Security → *Open Anyway*.

The app has no Dock icon. Its window is the browser tab. Opening the app again shows the running instance, and *Quit* in the page stops it; running translations continue in the background.

---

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

---

## EPUB compatibility

- EPUB 2 and EPUB 3, including Kobo EPUBs with `koboSpan` wrappers (removed from translated paragraphs)
- Inline formatting (italics, bold, links) is preserved
- Duplicate TOC labels from Kobo exports (`Chapter OneChapter One`) are cleaned up

Every release is built for and automatically tested on macOS (Apple Silicon and Intel), Windows and Linux. Day-to-day use is mostly on macOS, so reports from Windows and Linux users are especially welcome.

---

## Permitted use

Use Book Translator only for books you have the right to process: your own texts, public-domain works, or books whose rights holder has given permission. Do not use it to distribute translations of copyrighted books.

## Support

Book Translator is free and open source. If it saved you time, you can [buy me a coffee](https://buymeacoffee.com/lancemakedance). Bug reports and ideas are welcome in [issues](https://github.com/LanceDance/translate_epub/issues).

## License

MIT. Not affiliated with Anthropic or OpenAI.
