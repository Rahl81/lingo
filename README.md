# Lingo - Sims 4 Translator

> ⭐ **Do you use Lingo and like it? Leave a star, it is free and it helps me a lot: [here is how](#-leave-a-star).**
>
> *In italiano: se usi Lingo e ti piace, lasciami una stella. È gratis e mi aiuta molto.*

## ⚠️ If Microsoft Defender blocks Lingo 2.0.5

**What happens:** Defender may report `Lingo.exe` as `Trojan:Script/Wacatac.B!ml` or `Trojan:Win32/Wacatac.C!ml` and put it in quarantine, even while you are using it. Lingo then closes or no longer starts. It happened on my own PC too.

**What I think:** I believe it is a false alarm, but Microsoft has not confirmed it yet. On VirusTotal 3 engines out of 54 flag this file. The source code is public in this repository.

**What I have done:** on 29 December 2026 I sent the file to Microsoft for analysis. I will update this note when they answer.

**Your data is safe:** Defender removes only `Lingo.exe`. Dictionaries, glossary, rules and settings stay in the program folder. Do not delete that folder.

**What you can do**
- **Safest choice:** wait for Microsoft's answer. Meanwhile you can use [version 2.0.1](https://github.com/Rahl81/lingo/releases/tag/v2.0.1), extracted into a separate folder.
- **If you decide to trust the file and restore it:**
  1. Open **Windows Security → Virus & threat protection → Protection history**.
  2. Open the entry about `Lingo.exe` and check that the path is your Lingo folder.
  3. Choose **Actions → Restore**. Defender may block it again.
  4. Before opening it, check that it is the original file. In PowerShell, inside the Lingo folder, run `Get-FileHash .\Lingo.exe`. The result must be:
     `0B6711E8923FB06F29D7DFEAF83593B89261420CDAE8E97FDC672EE6BE6B0CAF`
     If it is different, do not open it.
- **Do not turn off your antivirus,** and download Lingo only from this page.

If it happens to you, open an issue and write the name shown by Defender: it helps me report it.

### In italiano: se Microsoft Defender blocca Lingo 2.0.5

**Cosa succede:** Defender può segnalare `Lingo.exe` come `Trojan:Script/Wacatac.B!ml` o `Trojan:Win32/Wacatac.C!ml` e metterlo in quarantena, anche mentre lo usi. Lingo allora si chiude o non parte più. È successo anche sul mio PC.

**Cosa ne penso:** credo sia un falso allarme, ma Microsoft non l'ha ancora confermato. Su VirusTotal lo segnalano 3 antivirus su 54. Il codice è pubblico in questo progetto.

**Cosa ho fatto:** il 29 dicembre 2026 ho inviato il file a Microsoft per l'analisi. Aggiornerò questa nota quando rispondono.

**I tuoi dati sono al sicuro:** Defender toglie solo `Lingo.exe`. Dizionari, glossario, regole e impostazioni restano nella cartella del programma. Non cancellarla.

**Cosa puoi fare**
- **La scelta più prudente:** aspetta la risposta di Microsoft. Intanto puoi usare la [versione 2.0.1](https://github.com/Rahl81/lingo/releases/tag/v2.0.1), estratta in una cartella separata.
- **Se decidi di fidarti e ripristinare il file:**
  1. Apri **Sicurezza di Windows → Protezione da virus e minacce → Cronologia protezione**.
  2. Apri la voce su `Lingo.exe` e controlla che il percorso sia la tua cartella di Lingo.
  3. Scegli **Azioni → Ripristina**. Defender potrebbe bloccarlo di nuovo.
  4. Prima di aprirlo, controlla che sia il file originale. In PowerShell, dentro la cartella di Lingo, scrivi `Get-FileHash .\Lingo.exe`. Il risultato deve essere:
     `0B6711E8923FB06F29D7DFEAF83593B89261420CDAE8E97FDC672EE6BE6B0CAF`
     Se è diverso, non aprirlo.
- **Non spegnere l'antivirus** e scarica Lingo solo da questa pagina.

Se succede anche a te, apri una segnalazione e scrivi il nome indicato da Defender: mi aiuta a segnalarlo.

---

_Created by Rahl81 with the help of [Claude Code](https://claude.com/claude-code) (Anthropic)._

_Fork of [The Sims 4 Translator by voky1](https://github.com/voky1/sims4-translator) (MIT license, see LICENSE):
all the credit for the original work goes to voky1._

A program for translating The Sims 4 mods, for Windows.

## ⭐ Leave a star

If you use Lingo and like it, please leave a star. It costs nothing, it takes a minute and it helps me a lot: other players can see that the program is used and appreciated, and it gets noticed more easily.

![How to leave a star in 3 steps](screenshots/come-mettere-la-stella-en.png)

**In italiano**

Se usi Lingo e ti piace, lasciami una stella. Non costa nulla, richiede un minuto e mi aiuta molto: gli altri giocatori vedono che il programma è usato e apprezzato, e si fa notare più facilmente.

![Come mettere una stella in 3 passi](screenshots/come-mettere-la-stella-it.png)

## What it looks like

![Lingo start screen while it scans the mods](screenshots/start-screen.png)

*At start-up Lingo looks for your mods and loads them.*

![Lingo with a mod open: original text on the left, translation on the right](screenshots/main-window.png)

*A mod open in Lingo: original text, translation and status of every line.*

![Scan of the Mods folder](screenshots/mods-scan.png)

*The scan of the Mods folder shows what is still to translate.*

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

Lingo is free. You can help in two ways, both optional:

- ⭐ **Leave a star** ([here is how](#-leave-a-star)): it is free.
- ☕ **Offer a coffee** on [Ko-fi](https://ko-fi.com/rahl81).

## In italiano

Lingo è un programma per tradurre le mod di The Sims 4, gratuito, a partire dal progetto di voky1. La guida completa
è in [GUIDA.md](GUIDA.md) e nel programma (Aiuto > Guida).

**Problema noto:** la traduzione con Google può rispondere con l'errore 429 (accesso bloccato per troppe richieste).
Durante lo sviluppo è successo, quindi non è stato possibile provarla a fondo: il motore gratuito principale è
**Ollama**, sul proprio PC; in alternativa c'è **MyMemory**, con un limite giornaliero.

**Per i traduttori:** puoi aggiornare la tua lingua o aggiungerne una nuova direttamente dal programma (**Opzioni >
Opzioni... > Generale > Traduci l'interfaccia...**, poi **Invia al progetto...**), oppure da GitHub con una **pull
request**, cioè una proposta di modifica che entra nel progetto solo se viene accettata.
