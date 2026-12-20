# book translator

A command-line tool that translates EPUB novels into another language with **Claude** (Anthropic) or **GPT-5.6** (OpenAI). It analyses the whole book first, builds a compact *translation bible* (style, characters, glossary, conventions), and then translates it chapter by chapter, with automatic QA, repair and an editorial read of each finished chapter. Progress is saved after every batch, so an interrupted run resumes where it stopped.

The translator is intended for books you have the right to process: your own texts, public-domain works, or books whose rights holder has given permission. Do not use it to distribute translations of copyrighted books.

---

## How it works

1. **Full read and translation bible.** Like a human translator, the model first reads the *complete* book (in parts of ~40,000 characters), so late reveals, genders and relationships are known before translating. The notes are merged into one binding translation bible (`book_bible.json`) with decisions for the whole book:
   - `characters`: gender, role, target-language name forms and nicknames
   - `address`: formal/informal address between characters (Czech *vykání/tykání*), including where it changes
   - `naming`: feminine surname forms (e.g. Czech *-ová*), declension of foreign names, ranks and titles
   - `speech`: how each distinctive character speaks (register, slang, swearing level)
   - `wordplay`: puns, verses and jokes that need a creative equivalent rather than a literal translation
   - `glossary`, `recurring_motifs`, `conventions` (realia, quotations, typography), `risks` (ambiguities, late reveals)

   Because these decisions exist before translation starts, chapters translated in parallel stay consistent. To review and change these decisions before translating the whole book, use a preview run (see [Recommended workflow](#recommended-workflow)). Decisions are edited in the `bible` entry of `<workdir>/checkpoint.json`; `book_bible.json` is only a readable copy and edits there are overwritten.
2. **Chapter summaries.** Each chapter gets a short summary (scenes, characters, ambiguous pronouns) that is used as context.
3. **Translation.** Paragraphs are sent in batches (~20,000 characters). One call translates, revises and line-edits in a single pass. The last translated paragraphs and the next source lines are passed as context for continuity.
4. **QA.** A cheap model checks each batch for critical/major defects only (missing meaning, wrong name/gender/referent, English left next to the translation, broken markup).
5. **Repair.** Only the paragraphs flagged by QA are sent back to the translation model.
6. **Editorial read.** Like a publisher's editor, the translation model reads each finished chapter *in the target language only, without the original*, and flags paragraphs that read unnaturally: calques, awkward rhythm, repeated words, breaks in continuity (also at the seams between translation batches), address or name forms contradicting the bible. Only flagged paragraphs are rewritten, with the source as the authority on meaning. If this step fails, the translation is kept and the chapter is edited again on the next run. Skipped with `--quality fast` or `--skip-editing`.
7. **Glossary update.** After each chapter, new recurring names and terms are added to the glossary as *tentative* entries.
8. **Consistency audit.** Literary paragraphs that mention glossary terms or characters are checked for inconsistent names, titles and gender; flagged paragraphs are repaired.
9. **Export.** The translation is written back into the original XHTML, preserving inline formatting (italics, bold, links), with compact book typography.

Inline formatting is preserved via synthetic markers `⟦T0⟧ ⟦T1⟧ …`; the EPUB is never written if any paragraph's markup could not be restored.

### Cost optimisations

- The stable core of the bible is part of the system prompt, so the provider's **prompt cache** serves it at a fraction of the input price (OpenAI automatically, Anthropic via `cache_control`).
- Tentative glossary entries are sent only to batches in which the term occurs.
- QA, chapter summaries and the consistency audit run on the cheap model.
- Repairs and the editorial rewrite send only the flagged paragraphs, not whole batches or chapters.
- Front/back matter (cover, title page, copyright, TOC) is not translated or audited.

---

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/LanceDance/translate_epub.git
cd translate_epub
pip install -r requirements.txt
python app.py        # then open http://127.0.0.1:8000
```

`keyring` is optional: with it, API keys added in the web interface are stored encrypted in the system keychain (macOS Keychain, Windows Credential Manager, Linux Secret Service); without it they are stored in `.env`. You need only the provider package you use (`anthropic` or `openai`).

## API keys

The translator uses your own API key; the provider bills your account. Create a key at [console.anthropic.com](https://console.anthropic.com/settings/keys) (Claude) or [platform.openai.com](https://platform.openai.com/api-keys) (OpenAI).

- **Web interface:** click the provider badge in the top right and paste the key. It is verified with the provider (a free request), then stored in the system keychain, or in `.env` readable only by your user account if `keyring` is not installed. The full key is never sent back to the browser.
- **Command line:** put the key in `.env` (below), pass `--api-key`, or add it once in the web interface; `book_translator.py` also reads keys from the keychain.

## Configuration (`.env`)

Optional. Put a `.env` file next to `book_translator.py` (or in the current directory). Command-line options always override it.

```ini
# Anthropic (recommended)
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

Never commit `.env`.

---

## Web interface (recommended)

```bash
python app.py
```

Then open <http://127.0.0.1:8000>. It needs nothing beyond the packages above; add your API key with the badge in the top right. The *How it works* page (<http://127.0.0.1:8000/help>) explains the workflow, settings, costs and files for non-technical users.

- **Choose a book:** drag an EPUB onto the page, or put it in the `books/` folder.
- **Cost estimate before you start:** shown for the preview or the whole book, based on the book's length and the selected models. After a preview, it covers only the remaining chapters.
- **Run a preview or the whole book:** "Translate the whole book" continues after a preview without retranslating finished chapters.
- **Track progress and cost:** live progress per phase (reading the book, translating chapters, consistency audit, export), the running cost and the log.
- **Stop and resume:** "Resume" continues from the last saved batch.
- **Download** the preview or the finished translation.

Every translation runs as a separate `book_translator.py` process. You can close the browser tab, or stop the server with Ctrl+C, and the translation keeps running; after a restart of `app.py` its progress is shown again. Uploaded books, checkpoints (`books/<book>_<language>_work/`, including `run.log`) and translated EPUBs are all stored in `books/`. Use `--port` to change the port and `--books` to use another folder.

The server listens only on `127.0.0.1` and rejects requests from other web pages, so a website you visit cannot start a paid translation or change your key. Stored keys are never sent to the browser, and the translator process receives the key through its environment, not its command line.

## Command line

```bash
python book_translator.py <book.epub> [options]
```

### Examples

```bash
# Translate to Czech with Claude (Sonnet 5.5 + Haiku 5.5)
python book_translator.py "book.epub" --provider anthropic --language czech

# Higher quality: Opus 5.5 for translation and repairs
python book_translator.py "book.epub" --provider anthropic --model claude-opus-5-5

# Preview: translate only the prologue and first chapter, export book_czech_preview.epub
python book_translator.py "book.epub" --provider anthropic --preview-chapters 2

# Resume an interrupted run (or continue after a preview): just run the same command again

# Rebuild the EPUB from an existing checkpoint without any API calls
python book_translator.py "book.epub" --workdir "book_czech_work" --export-only
```

### Options

| Option | Default | Description |
|---|---|---|
| `--language`, `-l` | `czech` | Target language (any language name) |
| `--provider` | `openai` or `TRANSLATOR_PROVIDER` | `anthropic` or `openai` |
| `--api-key` | from `.env` | Overrides `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` |
| `--model` | `claude-sonnet-5-5` / `gpt-5.6-sol` | Translation, repair and editorial read |
| `--analysis-model` | translation model / `gpt-5.6-terra` | Bible analysis and glossary updates |
| `--qa-model` | `claude-haiku-5-5` / `gpt-5.6-luna` | QA, chapter summaries, consistency audit |
| `--quality` | `balanced` | `fast` = translation only; `balanced` = translation + QA + repair + editorial read; `thorough` = as balanced, plus a second QA pass after repair |
| `--batch-chars` | `20000` | Approximate source characters per batch |
| `--concurrency` | `4` | Parallel API calls: chapters during translation, text parts during analysis, audit windows during the consistency audit; use `1`–`2` if you hit rate limits (HTTP 429) |
| `--workdir` | `<book>_<language>_work` | Checkpoint and report directory |
| `--output` | `<book>_<language>.epub` | Output EPUB |
| `--skip-consistency` | off | Skip the final consistency audit |
| `--skip-editing` | off | Skip the editorial read of finished chapters |
| `--preview-chapters N` | off | Translate only the first N story chapters (front matter, dedications, epigraphs and notes are skipped) and export `<output>_preview.epub`; untranslated chapters stay in the original |
| `--export-only` | off | Build the EPUB from the checkpoint, no API calls |
| `--verbose` | off | Debug logging |

### Recommended workflow

1. Run with `--preview-chapters 2`. The full book is read and the bible built, then only the first two story chapters are translated.
2. Read `<book>_<language>_preview.epub` and check `<workdir>/book_bible.json`, especially `address`, `naming` and `characters`.
3. If a decision is wrong, edit the `bible` entry in `<workdir>/checkpoint.json` and run the preview command again. Preview chapters translated with an older bible are retranslated automatically (only in preview mode; a full run never retranslates finished chapters).
4. Run the same command without `--preview-chapters` to translate the rest of the book.

No automated step replaces a human reader: reading at least the first chapter is the best check of the result.

### Checkpoints

The checkpoint is tied to the EPUB, language and models. If you change a model for a book that is already partly translated, the script refuses to continue; use a new `--workdir` (this starts the book again).

---

## Output files

| File | Description |
|---|---|
| `<book>_<language>.epub` | Translated EPUB |
| `<book>_<language>_preview.epub` | Preview EPUB from `--preview-chapters` (only the preview chapters translated) |
| `<workdir>/checkpoint.json` | All translations, summaries, bible and token usage (resume support) |
| `<workdir>/book_bible.json` | Translation bible (style, characters, glossary, conventions) |
| `<workdir>/qa_report.json` | QA, editorial and consistency issues, unresolved items, cost summary |
| `<workdir>/progress.json` | Current phase, progress and running cost (read by the web interface) |
| `<workdir>/job.json`, `<workdir>/run.log` | Web interface only: the run's settings and its log |

At the end of the run the log prints the cost per phase, including how many input tokens were served from the prompt cache (`in=… (cached …)`). If `cached` stays at 0, prompt caching is not working.

---

## Models and costs

Default routing:

| Phase | Anthropic | OpenAI |
|---|---|---|
| Translation, repair, editorial read | Claude Sonnet 5.5 | GPT-5.6 Sol |
| Analysis, glossary | Claude Sonnet 5.5 | GPT-5.6 Terra |
| QA, summaries, consistency | Claude Haiku 5.5 | GPT-5.6 Luna |

Estimated cost per novel with the Anthropic defaults (December 2026 list prices, `balanced` quality):

| Book size | Typical length | Estimate |
|---|---|---|
| ~575,000 characters | ~350-page novel | ~$10–13 |
| ~735,000 characters | ~450-page novel | ~$13–16 |

This includes ~$1.5–2 for reading the full book and building the bible and ~$1–1.5 for the editorial read. Add ~20 % for retries. Opus 5.5 roughly doubles the translation phase; GPT-5.6 Sol at $5/$30 costs about 2.8× as much as Sonnet 5.5 for the translation phase.

Prices used for the cost report are in `MODEL_PRICING_USD_PER_MILLION` in `book_translator.py`. Cached-input prices are partly estimates; check the providers' price lists and update the table when prices change.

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

- EPUB 2 / EPUB 3, including Kobo EPUBs with `koboSpan` wrappers (removed from translated paragraphs)
- Inline formatting (italics, bold, links) is preserved
- Duplicate TOC labels from Kobo exports (`Chapter OneChapter One`) are cleaned up

---

## License

MIT

## Support

Book Translator is free and open source. If it saved you time, you can [buy me a coffee](https://buymeacoffee.com/lancemakedance). Bug reports and ideas are welcome in [issues](https://github.com/LanceDance/translate_epub/issues).
