# Lingo - Sims 4 Translator

_Created by Rahl81 with the help of [Claude Code](https://claude.com/claude-code) (Anthropic)._

_Fork of [The Sims 4 Translator by voky1](https://github.com/voky1/sims4-translator) (MIT license, see LICENSE):
all the credit for the original work goes to voky1._

A program for translating The Sims 4 mods, for Windows.

## Download

Get `Lingo-x.y.z-windows.zip` from the [Releases](https://github.com/Rahl81/lingo/releases) page, extract it and run
`Lingo.exe`. The `.sig` file next to it is used by the program to verify its own updates.

Windows may show a warning because the program is not signed with a commercial certificate.

## Features

- Translation memory in dictionaries (`.dct`): no need to translate again when a mod is updated.
- Engines: Google, MyMemory, DeepL, AI services compatible with OpenAI (including **Ollama** and LM Studio on your
  PC, free) and Claude.
- Game codes and placeholders are protected and checked; quality check, glossary, AI review.
- Scan of the Mods folder to see what is still to translate.
- Default translation rules for every language of the game; you can add your own (see `regole_modello.yaml`).
- Interface in several languages, with a built-in editor to fix or add one and propose it to the project.
- Import and export of dictionaries, rules and glossary (also from the original program).
- Signed automatic updates.

See the [user guide](GUIDE.md) (also inside the program, Help menu). In Italian: [GUIDA.md](GUIDA.md).

## For translators: add or improve your language

The program's interface comes in 12 languages. Many texts, including all the newer ones, were translated with AI and
have not been checked by native speakers, so corrections are welcome, and so are new languages. You need a free GitHub account.

**From the program (easiest):**

1. **Options > Options...**, *General* tab, **Translate the interface...**
2. To improve a language press **Load current translation**; to add one press **New language...** (code such as
   `es_MX` and its name).
3. Translate, keeping the `{}` codes as they are, then press **Save**.
4. Press **Send to the project...**: GitHub opens in your browser. Drag the saved file onto the page, press
   **Propose changes** and then **Create pull request**.

**By hand on GitHub:** fork this repository, add or edit the `.xml` file in
[`prefs/interface`](https://github.com/Rahl81/lingo/tree/main/prefs/interface) and open a **pull request**.

A *pull request* is the way to propose a change on GitHub: nothing changes until it is accepted. Accepted
translations are included in the next update.

## Known issues

- **Google Translate may answer error 429** ("too many requests"): Google temporarily blocks the free access from some
  networks. During development it did, so Google could not be properly tested. For this reason the main free engine
  is **Ollama**, which runs on your PC (a graphics card is recommended); **MyMemory** also works without one, with a
  daily limit.

## Run from source

`py -3.12 -m venv .venv`, `.venv\Scripts\pip install -r requirements.txt`, then `python main.py`.
Tests: `pip install -r requirements-dev.txt` and `pytest`. Build: `powershell -ExecutionPolicy Bypass -File build.ps1`.

## Fonts and credits

- [Roboto](https://fonts.google.com/specimen/Roboto), [Apache 2.0](fonts/LICENSE-Roboto.txt).
- [JetBrains Mono](https://www.jetbrains.com/lp/mono/), [SIL OFL 1.1](fonts/LICENSE-JetBrains.txt).
- The idea is taken from [xTranslator](https://www.nexusmods.com/skyrimspecialedition/mods/134).

## Privacy

No data is collected by the author; some functions use online services. See [PRIVACY.md](PRIVACY.md).

## Support the project

Lingo is free. If it is useful to you, you can offer a coffee on [Ko-fi](https://ko-fi.com/rahl81): entirely optional.

## In italiano

Lingo è un programma per tradurre le mod di The Sims 4, gratuito, a partire dal progetto di voky1. La guida completa
è in [GUIDA.md](GUIDA.md) e nel programma (Aiuto > Guida).

**Problema noto:** la traduzione con Google può rispondere con l'errore 429 (accesso bloccato per troppe richieste).
Durante lo sviluppo è successo, quindi non è stato possibile provarla a fondo: il motore gratuito principale è
**Ollama**, sul proprio PC; in alternativa c'è **MyMemory**, con un limite giornaliero.

**Per i traduttori:** puoi aggiornare la tua lingua o aggiungerne una nuova direttamente dal programma (**Opzioni >
Opzioni... > Generale > Traduci l'interfaccia...**, poi **Invia al progetto...**), oppure da GitHub con una **pull
request**, cioè una proposta di modifica che entra nel progetto solo se viene accettata.
