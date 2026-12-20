# Development

How Book Translator works inside, how to run it from source and how the desktop app is built and released. For using the app, see the [README](README.md); for the terminal, see [COMMAND_LINE.md](COMMAND_LINE.md).

## Project layout

| Path | Contents |
|---|---|
| `book_translator.py` | The translator: EPUB parsing, the translation pipeline, export, the command line |
| `app.py` | The local web server behind the app (standard library only); also the desktop app's entry point |
| `web/` | The app's pages: `index.html` (Translate) and `help.html` (How it works) |
| `packaging/` | PyInstaller spec, build scripts, icons and the smoke test for packaged builds |
| `.github/workflows/desktop.yml` | Builds, tests and releases the desktop app |
| `docs/` | The project page, published with GitHub Pages |

## Running from source

```bash
pip install -r requirements.txt
python app.py            # http://127.0.0.1:8000; --port to change the port, --books for another folder
```

When run from source, uploaded books, translations and working files are stored in `books/`, and API keys go to the system keychain or `.env` next to `app.py`.

Every translation runs as a separate process, so closing the browser tab or stopping the server with Ctrl+C does not stop it. After a restart, its progress is shown again.

The server listens only on `127.0.0.1` and rejects requests whose `Host` header is not local, and POSTs without its custom header, so other web pages cannot start a paid translation or change a key. Stored keys are never sent back to the browser; the translator process receives the key through its environment, not its command line.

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

## Cost model

**Cost optimisations:**
- The stable core of the bible is part of the system prompt, so the provider's **prompt cache** serves it at a fraction of the input price.
- Tentative glossary entries are sent only to batches in which the term occurs.
- QA, chapter summaries and the consistency audit run on the cheap model.
- Repairs and editorial rewrites send only the flagged paragraphs.
- Front and back matter (cover, title page, copyright, table of contents) is not translated.

The log prints the cost per phase at the end of a run, including the input tokens served from the prompt cache (`in=… (cached …)`). If `cached` stays at 0, prompt caching is not working.

Prices for the estimates and cost reports are in `MODEL_PRICING_USD_PER_MILLION` in `book_translator.py`. Cached-input prices are partly estimates; update the table when prices change.

The app's estimates use per-phase token ratios calibrated against these figures (`PHASE_TOKENS` in `app.py`).

## The desktop app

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

## EPUB compatibility

- EPUB 2 and EPUB 3, including Kobo EPUBs with `koboSpan` wrappers (removed from translated paragraphs)
- Inline formatting (italics, bold, links) is preserved
- Duplicate TOC labels from Kobo exports (`Chapter OneChapter One`) are cleaned up

Every release is built for and automatically tested on macOS (Apple Silicon and Intel), Windows and Linux. Day-to-day use is mostly on macOS, so reports from Windows and Linux users are especially welcome.
