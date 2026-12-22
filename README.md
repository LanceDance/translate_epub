# Book Translator – translate EPUB books with AI

**Translate EPUB novels and ebooks with AI, the way a literary translator would.**

Book Translator is a free, open-source EPUB translator for macOS, Windows and Linux. Drop in an EPUB, choose a language, and get back a translated EPUB with the original formatting. It works with **Claude** (Anthropic) or **GPT** (OpenAI) using your own API key, and runs entirely on your computer.

[**Download**](#download) · [Project page](https://lancedance.github.io/translate_epub/) · [Buy me a coffee](https://buymeacoffee.com/lancemakedance) · [Report a problem](https://github.com/LanceDance/translate_epub/issues)

![The Book Translator app: a selected book, target-language tiles, the choice between a preview and the whole book with cost estimates, and a list of running and finished translations](docs/screenshots/app-light.png)

## Why it reads better than machine translation

Pasting chapters into a chatbot loses names, tone and continuity. Book Translator works like a literary translator and an editor:

- **It reads the whole book first.** Late reveals, genders and relationships are known before the first sentence is translated.
- **It writes a translation bible.** These decisions hold for every chapter:
  - characters and their genders
  - formal or informal address (for Czech, *vykání* or *tykání*)
  - name forms
  - how each character speaks
  - a glossary and wordplay
- **It checks and edits.** Every passage is compared with the original. Every chapter then gets an editorial read in the target language, which removes phrases that sound translated.
- **It keeps your book intact.** Chapters, italics, links and the table of contents stay as they were.

## Download

No Python or other software needed.

| System | Download |
|---|---|
| macOS, Apple Silicon (M1 and newer) | [BookTranslator-macos-apple-silicon.dmg](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-macos-apple-silicon.dmg) |
| macOS, Intel | [BookTranslator-macos-intel.dmg](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-macos-intel.dmg) |
| Windows 10/11, 64-bit | [BookTranslator-windows-x64.zip](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-windows-x64.zip) |
| Linux, x86_64 | [BookTranslator-linux-x86_64.AppImage](https://github.com/LanceDance/translate_epub/releases/latest/download/BookTranslator-linux-x86_64.AppImage) |

The app is free and not signed with a paid developer certificate, so your system asks once before the first launch:

- **macOS:** open the `.dmg` and drag Book Translator to Applications. If macOS says it cannot verify the developer, open *System Settings → Privacy & Security* and click *Open Anyway*.
- **Windows:** unzip and run `BookTranslator.exe`. If SmartScreen warns you, click *More info → Run anyway*.
- **Linux:** make the file executable (`chmod +x BookTranslator-linux-x86_64.AppImage`) and run it.

The app opens in your web browser. All versions are on the [Releases](https://github.com/LanceDance/translate_epub/releases) page.

## Your first translation

You need an API key from [Anthropic](https://console.anthropic.com/settings/keys) or [OpenAI](https://platform.openai.com/api-keys) with some credit on the account. The provider bills you directly for what you translate.

1. Click **Anthropic + key** in the top right and paste your key.
2. Drop an EPUB onto the page.
3. Choose the target language, keep **Preview** selected and press **Start preview**. This translates the first two chapters for a few dollars.
4. Read the preview. If you like it, press **Translate the whole book**.
5. Download the finished EPUB.

While a translation runs, you can close the browser tab or quit the app; the translation keeps going. The app's **How it works** page explains every step and setting.

## What it costs

The app is free. You pay your AI provider; the app shows an estimate for your book before you start and the actual cost while it runs.

| Book | Preview (2 chapters) | Whole book |
|---|---|---|
| ~350-page novel | ~$2.5–3 | ~$10–13 |
| ~450-page novel | ~$2.5–3.5 | ~$13–16 |

These figures assume Claude Sonnet 5.5 and Haiku 5.5 at December 2026 prices, with balanced quality. Reading the whole book is included in the preview and not paid again for the rest. Other models are available under *Advanced settings*. Claude Opus, for example, gives higher quality at roughly double the translation cost.

## Privacy

- **The app runs on your computer.** Your books are sent only to the AI provider you choose.
- **Your API key is checked, then stored encrypted.** It goes into the system keychain: macOS Keychain, Windows Credential Manager or Linux Secret Service. It is never shown again in full.
- **Other websites cannot use it.** The app accepts requests only from your own computer, so a website cannot start a translation or read your key.

## Questions

**Is the result ready to publish?**
It is a strong draft that has been checked and edited, but nothing automatic replaces a human reader. Read the preview carefully, and have the book read before publishing it.

**Which languages work?**
Any language the AI writes well. Common ones have a tile in the app, and you can type any other. The translator is tuned for English fiction.

**Can I change how something is translated, for example formal instead of informal address?**
Yes. Run a preview, press **Edit bible** on the translation, change the decision and save, then press **Rerun preview**. The preview chapters are retranslated, and the whole book follows the edited bible. From the command line, see [Changing a decision in the bible](COMMAND_LINE.md#changing-a-decision-in-the-bible).

**What happens if a translation stops?**
Press *Resume*. Work is saved after every passage, so nothing finished is paid for twice.

## Which books may I translate?

Only books you have the right to process: your own texts, public-domain works, or books whose rights holder has given permission. Do not use Book Translator to distribute translations of copyrighted books.

## More documentation

- [**COMMAND_LINE.md**](COMMAND_LINE.md): the same translator from the terminal, with all options, files and helper scripts.
- [**DEVELOPMENT.md**](DEVELOPMENT.md):
  - running from source
  - how the translation pipeline works step by step
  - the cost model
  - building and releasing the desktop app

## Support

Book Translator is free and open source. If it saved you time, you can [buy me a coffee](https://buymeacoffee.com/lancemakedance). Bug reports and ideas are welcome in [issues](https://github.com/LanceDance/translate_epub/issues).

## License

MIT. Not affiliated with Anthropic or OpenAI.
