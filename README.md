# book_translator.py

A command-line tool that translates EPUB novels into another language with **Claude** (Anthropic) or **GPT-5.6** (OpenAI). It analyses the whole book first, builds a compact *translation bible* (style, characters, glossary, conventions), and then translates it chapter by chapter, with automatic QA and repair. Progress is saved after every batch, so an interrupted run resumes where it stopped.

The translator is intended for books you have permission to process.
# translate_epub.py — AI-powered EPUB book translator

**Translate any EPUB ebook to any language** using Claude (Anthropic) or GPT-4.1 (OpenAI) — a single Python script with no dependencies beyond the API client.

Translate English novels to German, French, Czech, Spanish, Japanese, or any other language. The script reads the entire book first, builds a detailed style guide, then translates chapter by chapter with full context awareness — producing literary-quality output rather than word-for-word machine translation.

```bash
pip install anthropic
python translate_epub.py "book.epub" "sk-ant-api03-..." german
```

> **Translate EPUB to German · French · Czech · Spanish · Italian · Polish · Japanese · Dutch · Portuguese** and [30+ other languages](#language-support).

---

## Why this tool?

Most AI translation tools send text paragraph by paragraph with no context. This script works the way a professional translator would:

1. **Reads the whole book first** — builds a *Translation Blueprint* covering narrative voice, authorial fingerprints, all characters with grammatical gender, places, recurring terminology, cultural specifics
2. **Translates with context** — each batch gets the style guide + a chapter summary + the previously translated paragraph
3. **Handles dialogue and narration differently** — dialogue gets a colloquial style, narration gets a literary style
4. **Audits consistency** — `--threadweave` scans the finished translation for inconsistencies (e.g. a character name translated two different ways) and auto-fixes them
5. **Supports fantasy/sci-fi lore** — `--lore "Forgotten Realms"` fetches established terminology from Fandom wikis so Drizzt stays Drizzt and Baldur's Gate gets its official translated name

---

## How it works

1. **Analysis.** Samples of every chapter are analysed and reduced into one translation bible (`book_bible.json`).
2. **Chapter summaries.** Each chapter gets a short summary (scenes, characters, ambiguous pronouns) that is used as context.
3. **Translation.** Paragraphs are sent in batches (~20,000 characters). One call translates, revises and line-edits in a single pass. The last translated paragraphs and the next source lines are passed as context for continuity.
4. **QA.** A cheap model checks each batch for critical/major defects only (missing meaning, wrong name/gender/referent, English left next to the translation, broken markup).
5. **Repair.** Only the paragraphs flagged by QA are sent back to the translation model.
6. **Glossary update.** After each chapter, new recurring names and terms are added to the glossary as *tentative* entries.
7. **Consistency audit.** Literary paragraphs that mention glossary terms or characters are checked for inconsistent names, titles and gender; flagged paragraphs are repaired.
8. **Export.** The translation is written back into the original XHTML, preserving inline formatting (italics, bold, links), with compact book typography.

Inline formatting is preserved via synthetic markers `⟦T0⟧ ⟦T1⟧ …`; the EPUB is never written if any paragraph's markup could not be restored.

### Cost optimisations

- The stable core of the bible is part of the system prompt, so the provider's **prompt cache** serves it at a fraction of the input price (OpenAI automatically, Anthropic via `cache_control`).
- Tentative glossary entries are sent only to batches in which the term occurs.
- QA, chapter summaries and the consistency audit run on the cheap model; only repairs use the expensive one.
- Front/back matter (cover, title page, copyright, TOC) is not translated or audited.
- **Any target language** — pass any language name; the LLM handles it
- **Translation Blueprint** — full-book style guide: narrative voice, authorial fingerprints, characters with grammatical gender, places, recurring terminology, cultural specifics
- **Dialogue detection** — paragraphs starting with `"`, `„`, `'`, `–`, `—` get a colloquial translation style; narration gets a literary one
- **Chapter summaries** — a brief summary is generated and injected as context before each chapter
- **Sentence continuity** — the last translated paragraph is passed as context to the next batch
- **Translation memory** — identical paragraphs are cached and never translated twice
- **Resumable** — progress is saved after every chapter; re-run the same command to continue
- **`--proofread`** — second pass per chapter: fixes grammar, awkward phrasing, inconsistent declension
- **`--threadweave`** — full-book consistency audit with automatic fix application
- **`--lore "World Name"`** — fetches lore glossary from Fandom wiki for fantasy/sci-fi universes

---

## Installation

```bash
pip install anthropic python-dotenv   # for Claude
pip install openai python-dotenv      # for OpenAI
```

## Configuration (`.env`)

Put a `.env` file next to `book_translator.py` (or in the current directory). Command-line options always override it.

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
No other dependencies — uses only the Python standard library.

---

## Usage

```bash
python book_translator.py <book.epub> [options]
```
python translate_epub.py <epub> <api_key> <language> [options] [title] [author]
```

| Argument | Required | Description |
|---|---|---|
| `epub` | ✓ | Path to the input EPUB file |
| `api_key` | ✓ | `sk-ant-...` for Anthropic, `sk-...` for OpenAI |
| `language` | ✓ | Target language name or ISO code |
| `title` | — | Override book title (read from EPUB metadata if omitted) |
| `author` | — | Override author name (read from EPUB metadata if omitted) |

| Option | Description |
|---|---|
| `--provider openai` | Use OpenAI GPT-4.1 instead of Claude |
| `--proofread` | Proofread each chapter after translation |
| `--threadweave` | Consistency audit + auto-fix after all chapters |
| `--lore "Name"` | Load lore glossary from Fandom wiki |

### Examples

```bash
# Translate to Czech with Claude (Sonnet 5.5 + Haiku 5.5)
python book_translator.py "book.epub" --provider anthropic --language czech

# Higher quality: Opus 5.5 for translation and repairs
python book_translator.py "book.epub" --provider anthropic --model claude-opus-5-5

# Resume an interrupted run: just run the same command again

# Rebuild the EPUB from an existing checkpoint without any API calls
python book_translator.py "book.epub" --workdir "book_czech_work" --export-only
```

### Options

| Option | Default | Description |
|---|---|---|
| `--language`, `-l` | `czech` | Target language (any language name) |
| `--provider` | `openai` or `TRANSLATOR_PROVIDER` | `anthropic` or `openai` |
| `--api-key` | from `.env` | Overrides `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` |
| `--model` | `claude-sonnet-5-5` / `gpt-5.6-sol` | Translation and repair model |
| `--analysis-model` | translation model / `gpt-5.6-terra` | Bible analysis and glossary updates |
| `--qa-model` | `claude-haiku-5-5` / `gpt-5.6-luna` | QA, chapter summaries, consistency audit |
| `--quality` | `balanced` | `fast` = translation only; `balanced` = translation + QA + repair; `thorough` = adds a second QA pass after repair |
| `--batch-chars` | `20000` | Approximate source characters per batch |
| `--concurrency` | `4` | Chapters processed in parallel; use `1`–`2` if you hit rate limits (HTTP 429) |
| `--workdir` | `<book>_<language>_work` | Checkpoint and report directory |
| `--output` | `<book>_<language>.epub` | Output EPUB |
| `--skip-consistency` | off | Skip the final consistency audit |
| `--export-only` | off | Build the EPUB from the checkpoint, no API calls |
| `--verbose` | off | Debug logging |

### Checkpoints

The checkpoint is tied to the EPUB, language and models. If you change a model for a book that is already partly translated, the script refuses to continue; use a new `--workdir` (this starts the book again).

---

## Output files

| File | Description |
|---|---|
| `<book>_<language>.epub` | Translated EPUB |
| `<workdir>/checkpoint.json` | All translations, summaries, bible and token usage (resume support) |
| `<workdir>/book_bible.json` | Translation bible (style, characters, glossary, conventions) |
| `<workdir>/qa_report.json` | QA and consistency issues, unresolved items, cost summary |

At the end of the run the log prints the cost per phase, including how many input tokens were served from the prompt cache (`in=… (cached …)`). If `cached` stays at 0, prompt caching is not working.

---

## Models and costs
# Translate EPUB to German
python translate_epub.py "book.epub" "sk-ant-api03-..." german

# Translate to French with proofreading
python translate_epub.py "book.epub" "sk-ant-api03-..." french --proofread

# Full pipeline: translate + proofread + consistency audit
python translate_epub.py "book.epub" "sk-ant-api03-..." czech --proofread --threadweave

# Translate a Forgotten Realms novel — keeps Drizzt, translates dwarf, adapts place names
python translate_epub.py "drizzt.epub" "sk-ant-api03-..." czech --lore "Forgotten Realms"

# Use OpenAI instead of Claude
python translate_epub.py "book.epub" "sk-openai-..." --provider openai spanish

# Resume an interrupted translation (just run the same command again)
python translate_epub.py "book.epub" "sk-ant-..." german
```

---

## Language support

Any language name works — it is passed directly to the LLM. ISO codes are also accepted:

| Language | Argument | ISO code |
|---|---|---|
| Czech | `czech` | `cs` |
| Slovak | `slovak` | `sk` |
| German | `german` | `de` |
| French | `french` | `fr` |
| Spanish | `spanish` | `es` |
| Italian | `italian` | `it` |
| Polish | `polish` | `pl` |
| Russian | `russian` | `ru` |
| Japanese | `japanese` | `ja` |
| Dutch | `dutch` | `nl` |
| Portuguese | `portuguese` | `pt` |
| Romanian | `romanian` | `ro` |
| Hungarian | `hungarian` | `hu` |
| Swedish | `swedish` | `sv` |
| Norwegian | `norwegian` | `no` |
| Finnish | `finnish` | `fi` |
| Danish | `danish` | `da` |
| Turkish | `turkish` | `tr` |
| Korean | `korean` | `ko` |
| Chinese | `chinese` | `zh` |
| Arabic | `arabic` | `ar` |

Any other name (e.g. `catalan`, `hindi`, `ukrainian`) is passed through directly.

---

## Lore mode — translate fantasy and sci-fi books correctly

When translating books set in well-known fictional universes, the `--lore` flag fetches established terminology from the universe's Fandom wiki. It tells the LLM exactly what to keep untranslated (character names, unique proper nouns) and what to translate or adapt (races, titles, place names with official translations).

```bash
# Translate a D&D / Forgotten Realms novel
python translate_epub.py "book.epub" "sk-ant-..." czech --lore "Forgotten Realms"

# Translate a Dragonlance novel
python translate_epub.py "book.epub" "sk-ant-..." czech --lore "Dragonlance"

# Translate a Witcher book
python translate_epub.py "book.epub" "sk-ant-..." german --lore "Witcher"
```

**Supported universes:**

| Universe | Source wiki |
|---|---|
| Forgotten Realms (D&D) | forgottenrealms.fandom.com |
| Dragonlance | dragonlance.fandom.com |
| Eberron | eberron.fandom.com |
| Wheel of Time | wot.fandom.com |
| The Witcher | witcher.fandom.com |
| Stormlight Archive / Cosmere | coppermind.net |
| Game of Thrones / ASOIAF | awoiaf.westeros.org |
| Star Wars | starwars.fandom.com |
| Lord of the Rings | lotr.fandom.com |
| Warhammer 40,000 | warhammer40k.fandom.com |
| Discworld | wiki.lspace.org |
| Ravenloft | ravenloft.fandom.com |
| Spelljammer | spelljammer.fandom.com |
| Greyhawk | greyhawk.fandom.com |

The glossary is cached locally after the first run. To add any other universe:

```python
# Edit LORE_WIKIS in the script
LORE_WIKIS['my world'] = 'mywiki.fandom.com'
```

Default routing:

| Phase | Anthropic | OpenAI |
|---|---|---|
| Translation, repair | Claude Sonnet 5.5 | GPT-5.6 Sol |
| Analysis, glossary | Claude Sonnet 5.5 | GPT-5.6 Terra |
| QA, summaries, consistency | Claude Haiku 5.5 | GPT-5.6 Luna |

Estimated cost per novel with the Anthropic defaults (December 2026 list prices, `balanced` quality):

| Book size | Example | Estimate |
|---|---|---|
| ~575,000 characters | Karla's Choice | ~$8–10 |
| ~735,000 characters | The Severed Streets | ~$10–13 |

Add ~20 % for retries. Opus 5.5 roughly doubles the translation phase; GPT-5.6 Sol at $5/$30 costs about 2.8× as much as Sonnet 5.5 for the translation phase.

Prices used for the cost report are in `MODEL_PRICING_USD_PER_MILLION` in `book_translator.py`. Cached-input prices are partly estimates; check the providers' price lists and update the table when prices change.
## How the translation pipeline works

```
EPUB input
    │
    ▼
[1] Parse chapters — skip frontmatter/backmatter (cover, TOC, copyright...)
    │
    ▼
[2] Build Translation Blueprint
    ├── Read book in 3 sections (rate-limit safe)
    ├── Extract: characters + gender, places, terminology, cultural specifics
    └── Synthesise into style guide (narrative voice, authorial fingerprints, ...)
    │
    ▼  (optional)
[3] Fetch lore glossary from Fandom wiki  ──── --lore flag
    │
    ▼
[4] Translate chapter by chapter
    ├── Generate chapter summary (context)
    ├── Detect dialogue vs narration (different prompt style)
    ├── Translate in batches of 25 paragraphs
    ├── Pass previous paragraph for continuity
    └── Save progress after each chapter
    │
    ▼  (optional)
[5] Proofread each chapter  ──────────────── --proofread flag
    │
    ▼  (optional)
[6] Threadweaver consistency audit  ──────── --threadweave flag
    ├── Build consistency map across full translated text
    ├── Generate JSON fix list
    └── Auto-apply fixes to all chapters
    │
    ▼
EPUB output
```

---

## Output files

| File | Description |
|---|---|
| `<epub>_<LANG>.epub` | Translated EPUB, ready to read |
| `<epub>.<LANG>.progress.json` | Per-chapter progress (enables resume) |
| `<epub>.<LANG>.index.json` | Translation Blueprint / style guide |
| `<epub>.<LANG>.memory.json` | Translation memory cache |
| `<epub>.<LANG>.lore.json` | Lore glossary (`--lore` only) |
| `<epub>.<LANG>.threadweave.json` | Consistency audit report (`--threadweave` only) |

The language suffix is a 2-letter code: `_DE`, `_FR`, `_CZ`, `_JA`, etc.

**Tip:** After the style guide is built you can press `Ctrl+C`, open `<epub>.<LANG>.index.json`, edit the `index` field, and restart. Your changes apply to all subsequent translation.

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
- Standard EPUB 2 / EPUB 3
- Kobo DRM-free EPUBs (handles self-closing `<script/>` tags that break standard HTML parsers)
- Non-standard NCX filenames (e.g. `9780593833506_ncx.ncx`)
- Chapter filenames with numeric prefixes (`09_Chapter_1.xhtml`)

Frontmatter and backmatter are detected and skipped automatically: cover, title page, copyright, table of contents, dedication, acknowledgements, author bio, and more.

---

## Cost estimates

Using **Claude Sonnet 4.6** ($3/M input · $15/M output):

| Book | Paragraphs | Base | + proofread | + threadweave |
|---|---|---|---|---|
| Short novel | ~1,500 | ~$1.30 | ~$1.70 | ~$1.85 |
| Standard novel | ~3,000 | ~$2.50 | ~$3.25 | ~$3.50 |
| Long novel | ~5,000 | ~$4.00 | ~$5.20 | ~$5.60 |

*Prices as of March 2026. OpenAI GPT-4.1 pricing differs — check current rates.*

---

## EPUB compatibility

- EPUB 2 / EPUB 3, including Kobo EPUBs with `koboSpan` wrappers (removed from translated paragraphs)
- Inline formatting (italics, bold, links) is preserved
- Duplicate TOC labels from Kobo exports (`Chapter OneChapter One`) are cleaned up
Designed to stay within Anthropic's **30,000 tokens/minute** free-tier limit:
- 4-second pause between translation batches
- 65-second pause between the three style-guide analysis passes
- Automatic retry with exponential backoff on HTTP 429

---

## License

MIT
