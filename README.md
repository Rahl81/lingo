# Lingo - Sims 4 Translator

> ⭐ **Do you use Lingo and like it? Leave a star, it is free and it helps me a lot: [here is how](#-leave-a-star).**
>
> *In italiano: se usi Lingo e ti piace, lasciami una stella. È gratis e mi aiuta molto.*

## ⚠️ If Microsoft Defender blocks Lingo

**What happened:** with version 2.0.5, Defender may report `Lingo.exe` as `Trojan:Script/Wacatac.B!ml` or `Trojan:Win32/Wacatac.C!ml` and put it in quarantine. Lingo then closes or no longer starts. It happened on my own PC too.

**Version 2.0.10 is a new file:** on 1 January 2027 I scanned it with Defender on my PC and it found nothing. I cannot rule out a warning on other PCs.

**What I think:** I believe it is a false alarm. On 29 December 2026 I sent version 2.0.5 to Microsoft for analysis and I will update this note when they answer. The source code is public in this repository.

**Your data is safe:** Defender removes only `Lingo.exe`. Dictionaries, glossary, rules and settings stay in the program folder. Do not delete that folder.

**What you can do**
- **If you have 2.0.5:** download the latest version from the [Releases](https://github.com/Rahl81/lingo/releases) page and extract it over the program folder.
- **If Defender blocks the latest version too:** the safest choice is to wait and to open an issue with the name shown by Defender. It helps me report it.
- **If you decide to trust the file and restore it:**
  1. Open **Windows Security → Virus & threat protection → Protection history**.
  2. Open the entry about `Lingo.exe` and check that the path is your Lingo folder.
  3. Choose **Actions → Restore**. Defender may block it again.
  4. Before opening it, check that it is the original file. In PowerShell, inside the Lingo folder, run `Get-FileHash .\Lingo.exe`. The result must be the one written on the release page of your version. For 2.0.5 it is:
     `0B6711E8923FB06F29D7DFEAF83593B89261420CDAE8E97FDC672EE6BE6B0CAF`
     If it is different, do not open it.
- **Do not turn off your antivirus,** and download Lingo only from this page.

### In italiano: se Microsoft Defender blocca Lingo

**Cosa è successo:** con la versione 2.0.5 Defender può segnalare `Lingo.exe` come `Trojan:Script/Wacatac.B!ml` o `Trojan:Win32/Wacatac.C!ml` e metterlo in quarantena. Lingo allora si chiude o non parte più. È successo anche sul mio PC.

**La versione 2.0.10 è un file nuovo:** il 1 gennaio 2027 l'ho controllata con Defender sul mio PC e non ha trovato niente. Non posso escludere un avviso su altri PC.

**Cosa ne penso:** credo sia un falso allarme. Il 29 dicembre 2026 ho inviato la 2.0.5 a Microsoft per l'analisi e aggiornerò questa nota quando rispondono. Il codice è pubblico in questo progetto.

**I tuoi dati sono al sicuro:** Defender toglie solo `Lingo.exe`. Dizionari, glossario, regole e impostazioni restano nella cartella del programma. Non cancellarla.

**Cosa puoi fare**
- **Se hai la 2.0.5:** scarica l'ultima versione dalla pagina [Releases](https://github.com/Rahl81/lingo/releases) ed estraila sopra la cartella del programma.
- **Se Defender blocca anche l'ultima versione:** la scelta più prudente è aspettare e aprire una segnalazione con il nome indicato da Defender. Mi aiuta a segnalarlo.
- **Se decidi di fidarti e ripristinare il file:**
  1. Apri **Sicurezza di Windows → Protezione da virus e minacce → Cronologia protezione**.
  2. Apri la voce su `Lingo.exe` e controlla che il percorso sia la tua cartella di Lingo.
  3. Scegli **Azioni → Ripristina**. Defender potrebbe bloccarlo di nuovo.
  4. Prima di aprirlo, controlla che sia il file originale. In PowerShell, dentro la cartella di Lingo, scrivi `Get-FileHash .\Lingo.exe`. Il risultato deve essere quello scritto nella pagina della tua versione. Per la 2.0.5 è:
     `0B6711E8923FB06F29D7DFEAF83593B89261420CDAE8E97FDC672EE6BE6B0CAF`
     Se è diverso, non aprirlo.
- **Non spegnere l'antivirus** e scarica Lingo solo da questa pagina.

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

From version 2.0.7 you can also use the installer, `Lingo-x.y.z-setup.exe`. Or get `Lingo-x.y.z-windows.zip` from the [Releases](https://github.com/Rahl81/lingo/releases) page, extract it and run
`Lingo.exe`. The `.sig` file next to it is used by the program to verify its own updates.

Windows may show a warning because the program is not signed with a commercial certificate.

## Features

- Translation memory in dictionaries (`.dct`): no need to translate again when a mod is updated.
- Engines: Google, MyMemory, DeepL, AI services compatible with OpenAI (including **Ollama** and LM Studio on your
  PC, free) and Claude.
- Game codes and placeholders are protected and checked; quality check, glossary, AI review.
- Scan of the Mods folder to see what is still to translate, also inside scripts.
- Translation of the texts in mod scripts (`.ts4script`): you get a translated copy and the original is not touched.
- Update of your translations when a mod changes: only the new lines are translated.
- Check of the Mods folder: double, old or orphaned translation files.
- Recovery of unsaved work after a sudden stop, and a real spending limit for paid AI services.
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

Lingo è un programma gratuito per Windows che traduce le mod di The Sims 4, a partire dal progetto di voky1.

### Come si presenta

Le tre immagini qui sopra mostrano: la schermata di avvio, mentre Lingo cerca le tue mod; una mod aperta, con il testo
originale, la traduzione e lo stato di ogni riga; la scansione della cartella Mods, con quello che resta da tradurre.

### Scaricare

Dalla pagina [Releases](https://github.com/Rahl81/lingo/releases) prendi il file di installazione
`Lingo-x.y.z-setup.exe`, oppure `Lingo-x.y.z-windows.zip`: estrailo e apri `Lingo.exe`. Il file `.sig` serve al
programma per controllare i propri aggiornamenti. Windows può mostrare un avviso perché il programma non è firmato con
un certificato commerciale.

### Funzioni

- Dizionari: quando una mod si aggiorna non devi tradurre tutto di nuovo.
- Motori: Google, MyMemory, DeepL, servizi di intelligenza artificiale (anche **Ollama** e LM Studio sul tuo PC,
  gratis) e Claude.
- I codici del gioco sono protetti e controllati; controllo qualità, glossario, revisione con l'intelligenza artificiale.
- **Glossari condivisi:** scarichi i termini degli altri giocatori per la tua lingua e, se vuoi, condividi i tuoi.
- Scansione della cartella Mods per vedere cosa resta da tradurre, anche dentro gli script.
- Traduzione dei testi negli script dei mod (`.ts4script`): ricevi una copia tradotta e l'originale non viene toccato.
- Aggiornamento delle tue traduzioni quando una mod cambia: si traducono solo le righe nuove.
- Controllo della cartella Mods: traduzioni doppie, vecchie o senza la loro mod.
- Recupero del lavoro non salvato e limite di spesa per i servizi a pagamento.
- Regole di traduzione di partenza per tutte le lingue del gioco; puoi aggiungere le tue.
- Interfaccia in più lingue, che puoi correggere o completare.
- Importazione ed esportazione di dizionari, regole e glossario.
- Aggiornamenti automatici firmati.

La guida completa è in [GUIDA.md](GUIDA.md) e nel programma (Aiuto > Guida).

### Problema noto

Google può rispondere con l'errore 429 (troppe richieste). Il motore gratuito principale è **Ollama**, sul tuo PC; in
alternativa c'è **MyMemory**, con un limite giornaliero.

### Per i traduttori

Puoi aggiornare la tua lingua o aggiungerne una dal programma (**Opzioni > Opzioni... > Generale > Traduci
l'interfaccia...**, poi **Invia al progetto...**), oppure da GitHub con una **pull request**, cioè una proposta di
modifica che entra nel progetto solo se viene accettata.

### Privacy e sostegno

L'autore non raccoglie dati; alcune funzioni usano servizi in rete (vedi [PRIVACY.md](PRIVACY.md)). Lingo è gratuito:
se vuoi, puoi [lasciare una stella](#-leave-a-star) o offrire un caffè su [Ko-fi](https://ko-fi.com/rahl81).
