# Changelog

## Version 2.0.10 - 2027-01-01

- One Save writes the package translation and the translated script copy, warns when the script is still unsaved and shows a short guide
- Italian: gender tags are kept for people only; adjectives about things are asked again and flagged
- New: mod scripts (.ts4script) can be translated in the same table; Lingo writes a translated copy and never touches the original
- The Mods folder scan now also lists script texts that are not in the mod's packages
- New File > "Which files do I need to translate?": compares a mod's package, separate text files and scripts and answers in plain words
- Italian: English words left inside a translated sentence (also a single word such as "Soulmates") are asked again and then flagged to review
- Community glossaries: download the shared terms for your language (new and different ones chosen one by one) and share your own ticked terms through GitHub
- Local AI models that copy the English text back for whole groups of rows are now asked again, one row at a time
- New "Put it in the game" button: writes the translation into the mod (always keeping a copy of the original) and then says what to do in the game
- For new users the left bar starts wide, with names next to the icons; simpler words in the Italian interface (frasi, tabella, codice, mod)
- English pronouns left inside gender tags (`{M1.He}{F1.She}`) are now translated by AI engines, flagged to review, and ignored when they come from the dictionaries
- If Google stops answering, Lingo asks whether to try MyMemory for the rows left (your chosen engine does not change)
- Glossary: each of your terms now remembers its language (new "Language" column); older terms keep applying to all languages
- Italian: the English plural "Sims" becomes "Sim" (not in "The Sims", "Sims 4")
- A retry with glossary terms no longer replaces a good translation with the English sentence echoed back
- Sentences written entirely inside gender tags (`{M0.…}{F0.…}`) are now translated; dictionary entries left in English for them are ignored

## Version 2.0.9 - 2026-12-31

- "Open with Lingo" in the right-click menu of `.package` and `.stbl` files (installer task and Options), single window for files opened from Windows
- Holiday hats (`widgets/hats.py`): New Year party hat, fitted Santa hat per assistant and view
- Holiday room backgrounds with a calendar (`engines/holidays.py`), switched automatically, also past midnight

## Version 2.0.8 - 2026-12-31

- Installer: welcome page, Lingo wizard images (`installer/images`, four sizes)

## Version 2.0.7 - 2026-12-31

- First start: Mods folder (real Documents folder, localized game folders) and translation engine (`engines/setup_choices.py`); welcome window changes language at once
- Google and MyMemory give up after 3 short attempts; engine name shown while translating
- A translation identical to a source with two or more words is left to review
- Undo/Redo are icon buttons of fixed size
- Search: looks in source and translation by default; the unlabelled toggle is replaced by a drop-down (both, original, translation, ID)
- AI prompts: explicit rule about placeholders that become names. New `engines/invented.py`: double articles before a name placeholder
  (`Il/La {0.String}`) are removed in Italian, code names written outside the braces (`simName`, `String`) make the row be asked again and then reported;
  also in "Check translations" and for translations taken from dictionaries
- Manual translation with the DeepSeek chat (`utils/chat_file.py`, `windows/chat_dialog.py`): writes `chat/<mod>.xml` and copies the rules; the answer
  (one or more files, or pasted text) is matched by table, id and source, then checked like any engine. The program sends nothing to the site
- First start: "Your first mod in 3 steps" bar, also in the Help menu
- Sidebar: Close (red) and AI review
- Undo/Redo buttons in the header (Ctrl+Z, Ctrl+Y), 50 steps
- "Sima/Sime/Simi" and symbols missing from the original are reported; invented gender tags on "Sim" are fixed
- Ollama is now asked for JSON answers only (text in brackets often came back unreadable); doubled brackets are repaired
- Rows not translated or to review are written in the log with file, ID and reason (never the text)
- New update window (`windows/update_dialog.py`): versions, size, formatted notes, "do not show at startup" (`update/popup`); the last release found is kept in `prefs/update_release.json`
- Installer (`installer/Lingo.iss`, `tools/make_installer.py`, Inno Setup): per user, desktop shortcut, safety copy page, clean uninstall with the choice to keep data
- Safety copy on close (`engines/backup.py`, `save/backup_dir`)
- XML import: entries with an empty `<Dest>` are skipped (they used to blank the row)

## Version 2.0.6 - 2026-12-30

- Scan window > "Update my translations": for mods that changed, keeps valid rows, takes known ones from the mod's own dictionaries
  (also from the previous version's), sends only new or changed text to the engine (estimate, spending limit, Stop), shows a summary and
  writes only after confirmation. Only translation files are written (backup, atomic replace), never the mods; paid rows are kept in `recupero/`
- Scan window > "Check the Mods folder": reports translation files that are doubled, partly doubled, without their mod or behind it.
  Read-only; ticked files can be moved to a dated folder next to Mods and put back. The window is not modal: "Open and translate" opens the mod (with the rows of its translation file), "Update my
  translations" works on the chosen rows, and the report refreshes after each save. Rows deliberately left as in the original are not counted
- Internal codes (snake_case names, file names, camelCase identifiers, bare URLs) are left out of the scan counts, the check and the update,
  and the translation memory leaves them as they are. They are never sent in batch, right-click or "from scratch" translation (issue 3); only the edit
  window can still ask the engine for one. An existing translation of a code is kept, except when translating from scratch
- "Ignore this mod" in the scan, update and check windows: kept in `scan_marks.json`, survives changes of the file, can be undone
- Lists with tick boxes have a select/deselect all box in the header (partial state when only some are ticked); moving files still in use warns first
- Unpaired gender tags are now caught while translating (they were only found by the check afterwards): Italian endings that leave no doubt are
  completed (`gelos{M0.o}` -> `gelos{M0.o}{F0.a}`), others are asked again and then reported. Valid single or nested forms
  (`un{F0.a}`, `{M0.i}{F0.{M1.i}{F1.e}}`) are no longer reported. The edit window shows the problems of the row
- Tick boxes in tables now follow the theme (they were almost invisible in light ones)
- Settings file is written atomically; the fallback engine asks first when it is paid and its price is unknown
- New optional assistant `lingo-androide-f` in the catalog (pinned SHA-256); packages may declare the Christmas hat size (`hat`)
- Picture-based assistants scale with the room (body = 40, 60 or 75% of its height, menu "Size", default 60%); the room widens so that gestures fit,
  and the figure shrinks when they would not. Packages may declare `reach` in `model.json`. The basic Lingo is unchanged
- Dictionaries and packages are written to a temporary file and then swapped in: a failed save no longer truncates the target.
  The previous dictionary is kept as `.dct.bak`; `.package.backup` is always the first copy, later ones go to `.package.previous.backup`
  (finalizing twice with backups on used to fail with FileExistsError)
- Recovery journal in `recupero/`: every changed row is appended at once, offered on the next start after a crash, deleted on a normal exit
- `Spending limit per translation` is now enforced (it was only stored): cost estimate before starting, real token usage while running,
  stop before the request that would exceed it. Also for AI review and the fallback engine. Prices can be entered for unknown models
- DeepSeek: default model is now `deepseek-flash` with thinking disabled; a saved `deepseek-chat` (retired by DeepSeek) is read as `deepseek-flash`
- Help window: "Leave a star on GitHub" above the coffee; one of the four occasional invitations of the assistant is about the star
  (same timing, same option to turn them off)
- File > Exit, opening a file and dropping a file ask to save modified packages first

## Version 2.0.5 - 2026-12-29

- First start: a welcome window asks for the program language (English preselected), then for the source and target languages
  (once, also after updating). The target is preselected from Windows when possible; with English or unsupported Windows languages it is no longer silently set to Italian
- More assistants: optional data-only packages (WebP images and `model.json`, folder `assistenti`), chosen from Lingo's menu or
  Options; downloaded with a pinned SHA-256 or added from a file. The usual Lingo stays the default and the fallback
- Lingo walking freely: the room stays visible and he leaves it and returns on his own
- Lingo's room: realistic images (generated with Gemini) replace the drawn backgrounds, new "Christmas" room, softer shadow under Lingo
- Add to the rules / glossary: the translation of the row is always filled in, even if it equals the original
- German default rules: usual terms of the game (as guidance, not enforced) and more examples, suggested by a user;
  every language: words that fit the topic of the mod
- `regole.yaml`: a capitalized term with `maiuscole: esatte` ("Lot") is no longer enforced on ordinary words ("a lot of")
- Fixed a crash on exit while the update check, a download or the mod scan was still running

## Version 2.0.4 - 2026-12-29

- MyMemory: the real translation of the sentence is preferred to a similar one from its archive; HTML tags and entities
  that the original does not have are removed with every engine and from dictionary matches
- AI prompts: no Italian text or examples unless the target language is Italian (issue 1)
- AI review: the model must copy the source of each entry; answers that do not match their row are discarded and asked
  again one by one; groups of 4 for local models; reasons are written in the interface language (issue 2)

## Version 2.0.3 - 2026-12-29

- Lingo lives in a room on the right side of the window and stands still; drag him out (or use his menu) to let him
  walk around. Five backgrounds that follow the theme, plus your own images (folder `stanze`)
- Context menu: **Add to the rules...** and **Add to the glossary...** for one or more rows (`regole_aggiunte.yaml`,
  `glossario_utente.yaml`); the added rules are listed in Options > AI engines
- Glossary terms, added rules, placeholders, numbers, `§` and `&` are enforced with every engine, not only checked;
  texts made only of codes are never sent
- Translations in ALL CAPS are lowered when the original is not in capitals
- Rows that already have a translation in the file are **To validate** instead of **Not translated**

## Version 2.0.2 - 2026-12-29

- Ollama: rows appear one by one with the elapsed time, small groups, immediate stop, model reasoning switched off,
  error messages that say what to do; the engine lists show the name of the service
- **Use this model** is enabled only when the model is on the computer
- Default translation rules for every language of the game; `regole.yaml` is added to them and wins
- Mistakes in the rules and in the glossary are shown with their line; a damaged glossary can no longer be overwritten
- **Translate** in the context menu opens the translation window instead of blocking the program
- Export: number of rows next to each choice; Sims 4 Studio binary in a single file contained only the first table
- Interface complete in all 12 languages (new texts translated with AI, not yet checked by native speakers)

## Version 2.0.1 - 2026-12-23

- New **Help** window (Help button in the sidebar): Lingo takes you to the guide, reports, log and updates; what is new
  in the latest versions; who is behind the program, including the translators of the interface
- Sidebar: **Import translation** and **Export translation** are always visible right below **Batch translate**
- New **Flagged** filter: after **Check translations** one click shows only the rows with problems, with their number;
  a row leaves the list as soon as it is corrected, and **Show all rows** brings everything back
- **Different strings** says so when there is nothing to show, instead of leaving an empty table

## Version 2.0.0 - 2026-12-23

- Privacy notice in the Help menu and in PRIVACY.md
- Fewer antivirus false positives: own PyInstaller launcher, version and author written in the exe
- Startup screen with Lingo that scans the mods folder (can be turned off in Options)
- New Lingo: a redesigned 3D-style robot, bigger, seen from the side while walking

## Version 1.9.2 - 2026-12-22

- Fixed: starting Ollama from the program could open extra command windows

## Version 1.9.1 - 2026-12-22

- Fixed: the automatic update opened command windows and never finished (1.8.0 and 1.9.0). From those versions
  update by hand once: extract the new zip over the program folder

## Version 1.9.0 - 2026-12-22

- **File > Import data... / Export data...**: move dictionaries, rules, glossary, chosen translations and marks from
  another installation (also the original program) or a .zip. Nothing is deleted; a safety copy is made first

## Version 1.8.0 - 2026-12-22

First public release of **Lingo - Sims 4 Translator**, a fork of The Sims 4 Translator by voky1.

- New engines (MyMemory, AI services including local Ollama, Claude), translation memory, quality check, glossary
- Protection and check of game codes; scan of the Mods folder
- Protection against damaged or hostile mod files; signed automatic updates
- English user guide; interface language and destination language taken from Windows

## Versione 1.7.34 - 2026-12-22

- Protetti e controllati anche i codici `{0}`, `{}`, `{SimFirstName}` e simili; nei codici con parole
  (`{S.…}`, `{P.…}`, `{T.…}`) le parole si traducono e il programma avvisa se il codice sparisce

## Versione 1.7.33 - 2026-12-22

- Nuovo indirizzo per le donazioni: https://ko-fi.com/rahl81

## Versione 1.7.32 - 2026-12-22

- Registrata la chiave pubblica degli aggiornamenti: da questa versione il programma installa solo file firmati

## Versione 1.7.31 - 2026-12-22

- **Aggiornamenti firmati:** il programma installa solo file firmati con la chiave del proprietario
  (`tools/signing.py`); finché la chiave non è creata propone solo la pagina di scarico
- Pulsante **Sostieni** (Ko-fi) nella barra laterale e nel menu Aiuto
- Ogni tanto Lingo ricorda che si può fare una donazione, sempre facoltativa: dopo qualche minuto e poi una volta
  all'ora. Si spegne nelle Opzioni; tace anche se Lingo è nascosto o non deve parlare da solo

## Versione 1.7.30 - 2026-12-22

- Nuovo **modello di regole** (`regole_modello.yaml`): copiato in `regole.yaml` e compilato, vale per la propria lingua
- **Corretto:** traducendo in una lingua diversa dall'italiano venivano ignorati glossario (anche quello di
  Opzioni > Glossario) ed esempi; ora valgono per qualunque lingua

## Versione 1.7.29 - 2026-12-22

- La versione da pubblicare è **pulita**: niente dizionari, glossario, impostazioni né regole di traduzione
  (`regole_it.yaml`); un aggiornamento non sovrascrive mai le regole di chi usa il programma
- `tools/export_public.py` crea la copia del codice per il repository pubblico, senza file privati

## Versione 1.7.28 - 2026-12-22

Sicurezza:

- Un mod o dizionario rovinato, o costruito apposta, non può più **bloccare** il programma o **riempire la memoria**:
  ci sono limiti su numero di voci e dimensioni, e il file viene saltato con un messaggio
- Il traduttore Google usa una connessione **cifrata** (`https`)
- Gli elenchi di file che puntano a **cartelle di rete estranee** vengono ignorati
- La **password del proxy** passa nel Gestore credenziali di Windows (quella vecchia viene spostata all'avvio)
- I programmi di Windows sono chiamati con il percorso completo
- Versioni delle librerie **bloccate** (`constraints.txt`)

## Versione 1.7.27 - 2026-12-22

- Crediti in «Informazioni» e nel README: creato da **Rahl81** con l'aiuto di **Claude Code**, a partire dal progetto di
  **voky1**

## Versione 1.7.26 - 2026-12-22

- Nella barra laterale, sotto **Opzioni**, c'è il pulsante **Aggiornamento**. Quando il programma trova una versione
  nuova il pulsante **si colora** (con il colore del tema) e il suggerimento dice quale versione; resta colorato anche
  dopo il riavvio finché non aggiorni. Cliccandolo si apre la richiesta di scaricarla; se non ce n'è una nota, controlla

## Versione 1.7.25 - 2026-12-22

**Aggiornamento automatico dalle Release del progetto su GitHub.**

- All'avvio (al massimo una volta al giorno) il programma guarda in silenzio se esiste una versione più recente. Se c'è,
  chiede: «È disponibile la versione X: scaricarla e installarla?», con le novità. **Non scarica né installa mai
  nulla senza il tuo sì**
- Il menu **Aiuto > Controlla aggiornamenti...** fa il controllo quando vuoi; l'opzione **Controlla gli aggiornamenti
  all'avvio** (Opzioni > Generale > Interfaccia) lo spegne
- Sicurezza: si guarda solo il repository del progetto; il file scaricato deve avere l'impronta SHA-256 pubblicata da
  GitHub, si estrae in una cartella temporanea e si controlla che il programma sia completo prima di toccare qualcosa
- Dopo il tuo «Continua» il programma si chiude (chiedendo di salvare), uno script sostituisce i file e lo riapre.
  Se qualcosa va storto rimette la versione precedente. Impostazioni, dizionari, registri, glossario e scansioni non
  si toccano mai; le traduzioni dell'interfaccia vecchie restano in `prefs\interface.bak`. Il resoconto è in `logs\update.log`
- Le traduzioni dell'interfaccia accettate dal progetto arrivano così a tutti con ogni aggiornamento
- `tools\make_release.py` crea lo zip da pubblicare (senza i dati dell'utente)
- Se il programma parte dal codice sorgente (non dall'.exe) non si aggiorna da solo: propone la pagina di download

## Versione 1.7.24 - 2026-12-22

**Correzione: un dizionario rovinato non blocca più l'apertura dei file.**

- Se un file `.dct` della cartella `dictionary` è illeggibile (per esempio tutto a zero dopo un arresto del PC o un
  problema di sincronizzazione), il programma lo **salta**, scrive il nome nel registro e carica gli altri. Prima il
  caricamento si fermava quasi al 100% con un errore e il file non si apriva
- Il registro riporta «Dizionario illeggibile, lo salto: nome.dct» per ogni file saltato e il totale

## Versione 1.7.23 - 2026-12-22

**Editor delle traduzioni dell'interfaccia** (per chi traduce il programma in un'altra lingua).

- **Opzioni > Generale > Interfaccia > Traduci l'interfaccia...** apre un editor: tabella con contesto, originale
  inglese e traduzione modificabile, ricerca, filtro «Solo da tradurre», avanzamento («124 di 542 frasi tradotte») e
  colori (ambra = da tradurre, rosso = i codici `{}` non coincidono con l'originale)
- Si può **correggere una lingua** (quella in uso, o un file qualsiasi con *Apri...*) o **crearne una nuova**
  (*Nuova lingua...*: codice `es_ES`, nome, autori). Una lingua che esiste già si apre invece di essere coperta.
  Il salvataggio è sicuro (mai un file a metà) e la lingua compare subito nell'elenco
- **Invia al progetto...**: salva il file, copia il titolo («Translation: Nome (codice)») negli appunti, mostra il file
  in Esplora risorse e apre la pagina GitHub del progetto per caricarlo; GitHub propone la modifica (Pull Request)
  e, se accettata, la traduzione entra negli aggiornamenti per tutti. Il programma non invia nulla da solo, non usa
  chiavi né account suoi; chiede conferma prima di aprire il browser
- `english.xml` ora contiene **tutte** le frasi (prima ne mancava più di un terzo): è l'elenco su cui lavora
  l'editor. `tools/sync_english.py` lo aggiorna e un test avvisa se ci si dimentica
- Le altre lingue (spagnolo, francese, tedesco...) hanno così le frasi nuove già pronte da tradurre

## Versione 1.7.22 - 2026-12-22

**Nuovo nome: Lingo - Sims 4 Translator** (senza «ITA»: il programma è per tutti).

- Il programma si chiama **Lingo - Sims 4 Translator**: titolo della finestra, «Informazioni», registro, intestazioni
  dei file di glossario e scelte, Guida e README
- L'eseguibile diventa **`Lingo.exe`** nella cartella **`dist\Lingo`**; `build.ps1` porta da solo i dati dell'utente
  (impostazioni, glossario, dizionari, registri) dalla vecchia cartella `Sims4TranslatorITA`
- Le **chiavi API** salvate nel Gestore credenziali con il vecchio nome si spostano da sole sotto il nuovo (la vecchia
  si cancella solo dopo aver riletto la nuova identica: non si perde nulla)
- Il testo «versione italiana» nelle Informazioni è sparito; il credito a voky1 e la licenza restano
- Restano com'erano i codici lingua (`ITA_IT`...), le regole italiane e tutto il resto

## Versione 1.7.21 (fork italiano) - 2026-12-22

**Tema Natale.**

- Nuovo tema **Natale** (Opzioni > Generale > Interfaccia > Tema, vale dopo il riavvio): fondo color panna, rosso per i
  pulsanti e verde per i bordi attivi
- **Lingo indossa il cappello di Babbo Natale** e, al saluto, augura Buon Natale
- **Decorazioni**: ghirlanda di lucine colorate che si accendono a turno in cima alla finestra, neve che cade e un
  po' di neve a terra, anche sulle finestre di dialogo (Opzioni, scansione, glossario...). Non bloccano il mouse, si
  fermano se la finestra è ridotta a icona e ridisegnano solo le zone che cambiano
- Nuova icona **Lingo con il cappello di Babbo Natale** tra quelle selezionabili (rosso e verde)
- I temi esistenti restano uguali: le decorazioni compaiono solo con il tema Natale

## Versione 1.7.20 (fork italiano) - 2026-12-22

**Nuova icona del programma** (e scelta tra quattro).

- Via la bandiera italiana: la nuova icona predefinita è **Lingo**, il robottino dell'assistente (blu e viola)
- In **Opzioni > Generale > Interfaccia > Icona** si può scegliere anche tra **Fumetti** (la «A» e il «文» che si
  parlano), **Libro aperto** (con il rombo dei Sims) e **Globo**. Il cambio è subito visibile, senza riavvio, e
  resta salvato
- Le icone sono disegni vettoriali dentro il programma (`utils/app_icons.py`), nitidi a ogni dimensione, da 16 a 256 px
- L'icona del file `.exe` nella cartella resta quella di Lingo (è incisa nel file alla costruzione);
  `tools/make_logo.py` rigenera `logo.ico` e `logo.png` dal disegno

## Versione 1.7.19 (fork italiano) - 2026-12-21

**Correzioni.**

- **Ollama non tiene più occupata la cartella del programma.** Se il programma avviava Ollama (pulsante «Avvia Ollama»
  o fine dell'installazione), questo ereditava la cartella del programma come cartella di lavoro e, restando acceso,
  ne bloccava dei file: non si poteva più aggiornare o ricostruire il programma. Ora parte dalla propria cartella
- Lo script di costruzione (`build.ps1`), se la compilazione falliva, rimetteva i dizionari in una sottocartella
  `dictionary\dictionary`. Ora ripristina i file nel posto giusto

## Versione 1.7.18 (fork italiano) - 2026-12-21

**Lingo: chat con Ollama** (seconda parte dell'assistente).

- Nel menu di Lingo c'è **Chiedi a Lingo...**: compare una casella sopra il robot, scrivi la domanda e premi Invio
  (Esc per chiudere). La risposta arriva nel fumetto, in poche frasi e nella lingua dell'interfaccia
- Usa **solo Ollama in locale**: gratis e nulla esce dal computer; a Ollama si manda solo la domanda scritta e una
  descrizione del programma (mai file, percorsi o dati personali). Non usa mai servizi a pagamento, anche se nelle
  Opzioni ne hai scelto uno. Usa il modello scelto nelle Opzioni oppure il più capace tra quelli installati
- Mentre scrivi la domanda Ollama **carica già il modello** (la prima risposta, altrimenti, sarebbe lenta)
- **Le azioni le decide il programma, non il modello**: se nella domanda ci sono parole chiare (aprire, scansione,
  glossario, opzioni...) nel fumetto compare un pulsante «Apri: ...» che agisce solo quando lo clicchi
- Se Ollama non c'è, o non ha modelli, Lingo lo dice e propone il pulsante per aprire le Opzioni
- Ricorda le ultime 3 domande, per poter continuare il discorso
- Corretto: chiudere la finestra mentre Lingo sta pensando non fa più abortire il programma

## Versione 1.7.17 (fork italiano) - 2026-12-21

**Lingo, il robottino assistente** (prima parte).

- Un piccolo robot bianco con cuffie, antenna e schermo «A文» sul petto, **disegnato dal programma** (nessuna immagine
  nel repository): respira, sbatte gli occhi, ha l'antenna che pulsa e saluta con il braccio
- **Si muove da solo** (ogni tanto fa un giretto) e **parla con un fumetto** (si chiude da solo o con un clic):
  saluto all'avvio (diverso a seconda dell'ora), consigli ogni tanto, un commento quando apri un file («ho aperto N
  frasi») e quando salvi. Le frasi le scrive il programma: **non usa nessuna IA** e non costa nulla
- **Cliccandolo** si apre un menu con le azioni più semplici (Carica File, Scansione cartella mod, Traduzione
  Automatica, Controlla traduzioni, Glossario, Opzioni, Guida), un consiglio a richiesta, **Resta fermo**,
  **Non parlare da solo** e **Nascondi**. Le azioni non possibili (per esempio tradurre senza un file aperto) non compaiono
- **Si trascina** dove si vuole e il programma ricorda il posto; resta sempre dentro la finestra
- Menu **Visualizzazione > Mostra assistente** per farlo tornare. Le scelte si salvano nelle impostazioni

## Versione 1.7.16 (fork italiano) - 2026-12-21

**Ollama: rifiniture dopo la prova.**

- **Un solo pulsante** per procurarsi Ollama, «Installa Ollama» (via «Scarica Ollama...»). Se GitHub non è
  raggiungibile, si apre al suo posto la pagina ufficiale di download
- Finita l'installazione **il programma si chiude e si riapre da solo** (se ci sono modifiche non salvate chiede prima
  se salvarle; se rispondi «annulla» non si riavvia) e il pulsante di installazione sparisce. Se Ollama non parte da solo,
  lo avvia il programma
- **Barre di avanzamento moderne**: sottili, con angoli arrotondati e sfumatura; la percentuale è scritta sotto
  (anche per lo scaricamento dei modelli)

## Versione 1.7.15 (fork italiano) - 2026-12-21

**Ollama: installazione guidata e controllo aggiornamenti.**

- Se scegli «Ollama (locale)» come servizio e Ollama **non è installato**, il programma lo nota e ti chiede il permesso di
  scaricarlo e installarlo (circa 2 GB). C'è anche il pulsante **Installa Ollama**
- **Barra di avanzamento** per lo scaricamento e poi per l'installazione; a fine lavoro Ollama viene avviato e il
  riquadro si aggiorna da solo, così puoi subito scaricare i modelli (senza bisogno di riavviare il programma)
- **Sicurezza**: l'installer arriva solo dal repository ufficiale di Ollama su GitHub e **non viene eseguito** se
  l'impronta (SHA-256) non coincide con quella pubblicata o se la firma digitale di Windows non è valida e intestata a
  Ollama. Il file temporaneo viene cancellato a fine lavoro
- **Controlla gli aggiornamenti**: confronta la versione di Ollama con l'ultima uscita, e ogni modello installato con
  la versione più recente nel registro di Ollama, **senza scaricare nulla**. Se c'è qualcosa di nuovo compaiono
  **Aggiorna Ollama alla X** e **Aggiorna i modelli** (sempre dopo conferma; di un modello si scaricano solo le parti
  cambiate)
- Pulsanti del riquadro su due righe, per non tagliare le scritte

## Versione 1.7.14 (fork italiano) - 2026-12-21

**Ollama assistito.** Opzioni > Motori IA ha ora un riquadro «Ollama (locale e gratuito)».

- Il programma **riconosce la scheda video** (nome e memoria) e dice se Ollama è installato, avviato e quanti modelli ha
- **Elenco di modelli adatti a tradurre in italiano** (Qwen3 4B/8B/14B, Gemma3 4B/12B, Aya Expanse 8B/32B, Mistral
  Nemo 12B) con il peso del download; ti segna quello **consigliato per la tua scheda** (per 8 GB: Aya Expanse 8B) e
  quelli **troppo pesanti**, e quali sono già installati
- **Scarica il modello** direttamente dal programma, con barra di avanzamento e pulsante Interrompi. Parte **solo dopo
  la tua conferma** (dice quanto pesa). Il solo scaricamento è quello del modello, preso da Ollama stesso
- **Usa questo modello** imposta in un clic servizio, indirizzo e modello
- Se Ollama è installato ma spento c'è **Avvia Ollama**; se manca, **Scarica Ollama...** apre la pagina ufficiale (il
  programma non scarica né installa Ollama da solo)

## Versione 1.7.13 (fork italiano) - 2026-12-21

- Barra laterale estesa: tutte le scritte hanno la maiuscola a inizio di ogni parola (Controlla Traduzioni, Scansiona
  Cartella Mod, Vista Focus, Riduci La Barra Laterale...), non solo alcune

## Versione 1.7.12 (fork italiano) - 2026-12-21

- Il clic destro sul **nome del file** sopra la tabella non apre più il menu (Copia / Seleziona tutto), che non serviva
- I menu standard delle caselle di testo (Annulla, Ripeti, Taglia, Copia, Incolla, Elimina, Seleziona tutto) ora escono
  **nella lingua dell'interfaccia** (prima in inglese). Si usano le traduzioni che Qt ha già; l'autodiagnosi controlla
  che siano incluse nel programma

## Versione 1.7.11 (fork italiano) - 2026-12-21

- **Pulsante per chiudere il file**: un cerchio con la X accanto al nome del file, sopra la tabella. Compare solo a
  file aperto e fa la stessa cosa di File > Chiudi (se ci sono modifiche non salvate, chiede prima cosa fare)

## Versione 1.7.10 (fork italiano) - 2026-12-21

Ultimo ritocco del restyling grafico.

- **Nuova icona del programma**: un plumbob verde su fondo verde con il tricolore in basso (finestra, barra delle
  applicazioni e file .exe)
- **Icone dei filtri in alto vettoriali**, nei colori degli stati e del tema: cerchio vuoto = «Da tradurre»,
  mezzo cerchio = «Parziale», cerchio con spunta = «Convalidata», cerchio pieno = «Tradotta», giallo «≠» = «Stringhe
  diverse». Filtro acceso = icona piena, spento = sbiadita
- Anche le tre icone della ricerca (originale, traduzione, ID) sono vettoriali

## Versione 1.7.9 (fork italiano) - 2026-12-21

- Grafica: la barra in alto (ricerca, filtri di stato, file e istanze) ora ha un po' di spazio sopra, sotto e ai
  lati, invece di stare attaccata al bordo della finestra e al contenuto

## Versione 1.7.8 (fork italiano) - 2026-12-21

- **Tema uguale in tutte le finestre**: il programma ora usa lo stile Fusion di Qt (uguale su ogni PC) e dà ai colori
  di Qt la tavolozza del tema scelto. Prima gli elementi non coperti dal foglio di stile (sfondi, caselle da spuntare,
  griglie) uscivano con i colori di Windows, e questo faceva sembrare diverse la finestra della scansione, il glossario
  e le altre. Le finestre di scelta file/cartella restano quelle di Windows
- La barra dei menu in alto è nascosta di partenza anche per chi aveva salvato «visibile» con la 1.7.6/1.7.7
  (la scelta si salva ora con un nome nuovo); si rimette da Menu > Barra dei menu

## Versione 1.7.7 (fork italiano) - 2026-12-21

- Correzione: allargando la barra laterale a finestra aperta i testi risultavano tagliati. Ora larghezza e
  allineamento sono impostati direttamente su ogni pulsante
- La **barra dei menu in alto parte nascosta** (File, Traduzione... sono nel pulsante **Menu** della barra laterale).
  Per rimetterla: pulsante Menu > Barra dei menu, oppure Visualizzazione > Barra dei menu. Chi l'aveva già scelta
  in 1.7.6 la ritrova com'era; per chi non ha mai scelto, ora è nascosta

## Versione 1.7.6 (fork italiano) - 2026-12-21

- **Barra laterale compatta o estesa**: il pulsante in alto la passa da solo icone a icone con la scritta (e viceversa);
  la scelta si ricorda alla riapertura
- Nuovi pulsanti nella barra: **Menu** (apre tutti i menu File, Traduzione, Visualizzazione, Opzioni, Aiuto) e **Aiuto**
  (guida, informazioni, registro)
- **Barra dei menu in alto nascondibile**: Visualizzazione > Barra dei menu. Nascosta, i comandi restano nel pulsante
  Menu e le scorciatoie da tastiera continuano a funzionare
- Tolto il pulsante «Scansione mod» in alto a destra: c'è già nella barra laterale

## Versione 1.7.5 (fork italiano) - 2026-12-21

- **Filtro giallo** ("stringhe diverse"): ora mostra da solo tutte le righe colorate di giallo, qualunque sia il loro
  stato. Prima si sommava ai quattro filtri di stato e, se questi erano spenti, non compariva nessuna riga. Finché il
  giallo è acceso i quattro filtri di stato sono grigi e non contano; spegnendolo tornano come prima

## Versione 1.7.4 (fork italiano) - 2026-12-21

- Grafica: l'**intestazione** sopra la tabella (nome del file e avanzamento) si prendeva tutto lo spazio libero in
  altezza e la tabella restava schiacciata in basso. Ora l'intestazione occupa solo il necessario e la tabella
  (o l'elenco della vista focus) prende tutto il resto. Un test controlla l'altezza a due dimensioni di finestra

## Versione 1.7.3 (fork italiano) - 2026-12-21

Terzo blocco del restyling: la **vista focus**.

- **Vista focus** (icona nella barra laterale, oppure **Visualizzazione > Vista focus**, tasto **F6**): l'elenco si
  restringe a numero, originale e stato e a destra compare il pannello della riga scelta, con originale, traduzione,
  commento e i pulsanti **Precedente**, **Salta**, **Proponi** (chiede una proposta al motore scelto),
  **Editor completo...** (la finestra di sempre) e **Convalida e avanti**
- Funziona con tutto quello che c'è già: ricerca, filtri per stato, ordinamento, controllo regole (l'avviso della
  riga compare sotto la traduzione). Con i filtri puoi, per esempio, mostrare solo le righe "Da tradurre" e scorrerle
- Scorciatoie: **Ctrl+Invio** convalida e va avanti, **Alt+Sinistra** / **Alt+Destra** riga precedente / successiva;
  **Invio** nell'elenco porta il cursore nella traduzione
- Se scrivi nella traduzione e cambi riga senza convalidare, il testo **non si perde**: resta come "Parziale"
- La scelta (vista focus accesa o spenta) si ricorda alla riapertura
- Interno: la convalida di una riga è una sola funzione (`commit_translation`) usata dalla finestra di modifica e
  dalla vista focus

## Versione 1.7.2 (fork italiano) - 2026-12-21

- Grafica: nella scheda **Motori IA** delle Opzioni lo sfondo restava scuro con il testo scuro (illeggibile con i
  temi chiari) e la casella numerica della **scansione** ("Solo file con almeno questo numero di righe") non seguiva
  il tema. Ora le aree scorrevoli, le caselle numeriche e i riquadri di testo seguono il tema
- Un test controlla che ogni tipo di controllo usato nelle finestre abbia una regola nel tema

## Versione 1.7.1 (fork italiano) - 2026-12-21

Secondo blocco del restyling grafico: barra laterale e intestazione.

- **Barra laterale a icone** a sinistra: Apri, Salva, Traduci (traduzione in blocco), Controlla traduzioni,
  Scansione mod, Glossario e, in basso, Opzioni. Ogni pulsante fa la stessa cosa della voce di menu (stesso
  testo nel suggerimento, stesso stato attivo/disattivo); i menu restano tutti dove erano
- **Intestazione** sopra la tabella: nome del file aperto (o "N file aperti"), righe tradotte
  ("2563 di 2569 stringhe (99%)") e una barra di avanzamento sottile. Si aggiorna a ogni modifica
- **Icone vettoriali** nuove (nitide a qualsiasi dimensione dello schermo) che cambiano colore con il tema
- Interfaccia italiana: tolta la dicitura degli autori della vecchia traduzione accanto alla lingua
- Autodiagnosi: prova anche il disegno delle icone vettoriali (QtSvg) dentro l'.exe

## Versione 1.7.0 (fork italiano) - 2026-12-21

Primo blocco del restyling grafico (vedi `PIANO_GRAFICA.md`): temi e tabella.

- **Temi a scelta** in Opzioni > Opzioni..., scheda Generale, gruppo Interfaccia, voce Tema: Segui Windows, Chiaro, Scuro e quattro nuovi: **Plumbob** (chiaro,
  verde), **Mezzanotte** (scuro, blu), **Carta calda** (chiaro, beige) e **Alto contrasto** (nero e giallo).
  Il tema cambia dopo il riavvio, come la lingua. Un tema "Segui Windows" si adatta a ogni avvio
- **Tabella con etichette di stato**: le righe sono neutre e lo stato (Da tradurre, Parziale, Convalidata,
  Tradotta, Sostituita) è un'etichetta colorata arrotondata nell'ultima colonna; restano colorate solo le celle
  con problemi del controllo regole e quelle con testo diverso
- Pulsanti, campi, menu, tabelle e barre di avanzamento con **angoli arrotondati** e più respiro
- Interno: i colori vivono in `themes/palettes.py` (una palette = poche righe); `resource_rc.py` va rigenerato
  con `pyside6-rcc` quando si cambia `theme.qss` (c'è un test che lo controlla)

## Versione 1.6.10 (fork italiano) - 2026-12-21

- Scansione: la finestra è ora **indipendente**, con i pulsanti per **ridurre a icona** e ingrandire; cliccando
  la finestra principale la scansione passa dietro (prima restava sempre sopra), e si chiude insieme al programma
- Traduzione con IA: il modello a volte leggeva "{0.String} Enemies" come un unico segnaposto e scriveva
  `{0.Nemici}`; il ripristino riportava `{0.String}` e la parola "Nemici" andava persa. Ora il prompt ha
  l'esempio giusto (`Scegli {0.String} nemici per {1.String}`) e, se succede comunque, il ripristino tiene la
  parola accanto al segnaposto. Vale solo per i segnaposto generici `{N.String}` (non per `{0.Number}` ecc.)

## Versione 1.6.9 (fork italiano) - 2026-12-21

- Scansione: l'**elenco dell'ultima scansione si ricorda** tra una sessione e l'altra (`prefs\scan_last.json`).
  Aprendo la finestra compare subito (frazioni di secondo) con la data dell'ultima scansione, e in sottofondo
  il programma controlla le modifiche: i mod con data o dimensione cambiate vengono riletti, quelli nuovi
  aggiunti, quelli spariti tolti; gli altri restano com'erano. Se cambi cartella o l'opzione sottocartelle,
  l'elenco vecchio non si usa

## Versione 1.6.8 (fork italiano) - 2026-12-21

- Scansione: **Vai al file** funziona anche con spazi nel percorso ("Electronic Arts", "The Sims 4"): prima Esplora
  file apriva la cartella Documenti invece di quella del mod

## Versione 1.6.7 (fork italiano) - 2026-12-21

- Scansione: campo **Cerca nell'elenco**: scrivendo una o più parole l'elenco si restringe subito ai file il cui
  nome o percorso le contiene tutte (senza badare alle maiuscole), e il conteggio "da guardare" si aggiorna

## Versione 1.6.6 (fork italiano) - 2026-12-21

- Opzioni > Dizionari: se le lingue scelte (Fonte/Destinazione) non sono installate nel gioco, la finestra spiega
  quali lingue ci sono e quali mancano (di solito con Steam in italiano esiste solo `Strings_ITA_IT.package`,
  quindi ENG_US non c'è); le righe dicono "Manca ENG_US" invece di un testo troncato, e "Costruisci Dizionari"
  non resta più muto quando non c'è nulla da costruire

## Versione 1.6.5 (fork italiano) - 2026-12-21

- **Cerca e sostituisci** non fallisce più in silenzio: il testo cercato è letterale (prima era un'espressione
  regolare, quindi `Deluso(a)` con le parentesi non trovava mai nulla) e la sostituzione resta letterale (`{M0.o}`
  e `\1` si scrivono così come sono). Dice quante righe ha cambiato, o che non ha trovato nulla. I campi non
  completano più da soli con un termine già usato (il vecchio difetto delle maiuscole)
- Traduzione: le forme `Sopraffatto/a`, `sopraffatto(a)`, `stanc(o/a)`, `amici/e` scritte dal motore vengono
  trasformate nei tag del gioco (`Sopraffatt{M0.o}{F0.a}`), con lo stesso numero di Sim dei segnaposto del testo
- Scansione: se come lingua di partenza è impostato l'italiano (uguale alla destinazione) l'originale per il
  conteggio è l'inglese; prima in questo caso la scansione non riconosceva le traduzioni già fatte
- Registro: ogni voce di menu scelta viene registrata, e anche Cerca e sostituisci (numero di righe)

## Versione 1.6.4 (fork italiano) - 2026-12-21

- Scansione: le righe già tradotte si riconoscono ora **dal contenuto**, in qualsiasi file `_ITA_IT` della
  cartella scansionata, anche in un'altra sottocartella o con un nome diverso (per esempio i file "uniti" di più
  moduli come `1_deviousdesires_merged_DD_module_ITA_IT.package`). Prima si cercava solo un file con lo stesso nome
  nella stessa cartella: DeviousDesires risultava 10 righe tradotte su 2569, ora 2563 su 2569. Sul tuo archivio i
  file "da guardare" scendono da circa 12.490 a circa 10.240
- Scansione: dopo un salvataggio, se la finestra è aperta l'elenco si riaggiorna da solo (pochi secondi grazie
  alla memoria); la memoria si rilegge anche quando un file di traduzione cambia o sparisce
- La scansione completa resta veloce (circa 30 secondi la prima volta, 3 le volte dopo)

## Versione 1.6.3 (fork italiano) - 2026-12-21

- Scansione: se accanto a un mod c'è la sua traduzione fatta a parte dal programma (`1_Nome_ITA_IT.package`,
  `z_Nome_ITA_IT.package`) le righe tradotte lì si sommano a quelle del mod: lo stato è quello vero (prima
  risultava sempre "da tradurre"). Nella nota del file si vede in quale file sta la traduzione
- Scansione: pulsanti **Vai al file** (apre la cartella e seleziona il file) e **Rinomina...** (propone
  `Nome_ITA_IT`, così il file di traduzione viene riconosciuto), anche dal tasto destro
- Scansione: i pulsanti Scansiona e Ferma non si tagliano più all'apertura della finestra
- Salvataggio: se il file esiste già ed è **bloccato** (di solito perché The Sims 4 è aperto) il programma lo dice
  prima di salvare (Riprova/Annulla); se il gioco è aperto e il file esiste, chiede conferma; un errore di
  scrittura dà un messaggio chiaro invece di un salvataggio che non parte
- **Registro (log)** in `logs/sims4translator.log`: aperture, traduzioni (motore e numeri), salvataggi, scansioni,
  rinomine ed errori. Non contiene chiavi API, testi dei mod né il tuo nome utente (i percorsi personali diventano
  `~`). **Aiuto > Esporta il registro (log)...** lo salva in un file da allegare a una segnalazione
- La ricostruzione dell'exe conserva anche le segnalazioni "già tradotto", la memoria della scansione e il registro

## Versione 1.6.2 (fork italiano) - 2026-12-21

- Scansione: la finestra **resta aperta** dopo aver aperto un file (la chiudi tu); si può **scegliere più file**
  (Ctrl/Maiusc + clic) e aprirli insieme
- Pulsante **Scansione mod** nella barra dei menu, in alto a destra, per riaprire la finestra in un clic
- **Segna come tradotto** (pulsante o tasto destro): il file esce dalle scansioni e, se lo mostri, compare in verde
  come "Segnato come tradotto". La segnalazione decade da sola se il file cambia (data o dimensione), per
  esempio quando il mod si aggiorna. "Togli la segnalazione" lo rimette in elenco con il suo stato vero.
  Le segnalazioni stanno in `prefs/scan_marks.json`, separato dalla cache dei risultati

## Versione 1.6.1 (fork italiano) - 2026-12-21

- I pulsanti standard delle finestre (Yes/No, Cancel, Save...) sono ora nella lingua dell'interfaccia
  ("Sì", "No", "Annulla"...), in tutto il programma
- Scansione: le intestazioni delle colonne numeriche sono sempre leggibili e le colonne si allargano a mano
- Scansione: i file di traduzione fatti dal programma (nome con la lingua di destinazione, es. `_ITA_IT`) non si
  leggono più e restano fuori dall'elenco; con "Mostra anche i file di traduzione" compaiono in **verde** con lo
  stato "Tradotto". Un campo permette di aggiungere altri pezzi di nome da trattare allo stesso modo

## Versione 1.6.0 (fork italiano) - 2026-12-18

- Nuovo: **File > Scansiona cartella mod...** Legge tutti i `.package` della cartella dei mod (sottocartelle
  comprese, se vuoi) senza modificarli e dice quali hanno testi da tradurre, da completare o da aggiornare
- Stati: Non tradotto, Incompleto (righe ancora uguali all'originale), Da aggiornare (righe nuove o non più
  esistenti); file senza testi e file completi nascosti (si possono mostrare)
- Filtro "almeno N righe da fare", ordinamento per colonna, doppio clic per aprire il file nel programma
- Scansione in un thread separato (con barra di avanzamento e Ferma) e con memoria dei file già visti
  (`prefs/scan_cache.json`): su 52.749 pacchetti circa 40 secondi la prima volta, 3 secondi le successive
- Al primo avvio il programma propone la scansione, una volta sola
- La guida (GUIDA.md) ha una nuova sezione

## Versione 1.5.13 (fork italiano) - 2026-12-18

- "Tradurre" del tasto destro con un motore IA (Ollama...) ora applica le stesse correzioni degli altri percorsi:
  tag di genere, maiuscole dell'originale e ripristino dei segnaposto (prima le saltava)
- Maiuscole rispettate **riga per riga** nei testi su più righe ("Game Version: ..." / "Mod Version: ..." danno
  "Versione del Gioco" / "Versione del Mod")
- Le entità `&amp;`, `&lt;`, `&gt;` che un motore trasforma in `&`, `<`, `>` vengono rimesse a posto da sole
- Fine traduzione: le righe "da rivedere" si segnalano con un avviso giallo, non con la finestra rossa degli errori;
  quella rossa resta solo per gli errori veri (servizio non raggiungibile, blocco 429...)
- Celle colorate dai controlli: se convalidi a mano la riga (menu tasto destro, "Convalida tutte", oppure OK nella
  finestra di modifica senza cambiare il testo) il colore sparisce e non torna finché il testo non cambia

## Versione 1.5.12 (fork italiano) - 2026-12-18

- Il comando "Tradurre" del tasto destro (righe selezionate) ora convalida subito le righe tradotte, come la
  Traduzione Automatica del menu (rispetta l'opzione "Convalida subito le traduzioni automatiche")

## Versione 1.5.11 (fork italiano) - 2026-12-18

- Le righe appena tradotte dalla Traduzione Automatica tornano a essere **convalidate subito**, come nel programma
  originale (prima restavano "tradotte", senza colore). Nuova opzione in Opzioni > Generale "Convalida subito le
  traduzioni automatiche" (attiva di serie): se la spegni tornano "tradotte, da controllare". Le righe con segnaposto
  rovinati restano sempre "da rivedere"

## Versione 1.5.10 (fork italiano) - 2026-12-18

- Traduzione Automatica: nuova casella "Traduci da zero (non usare i dizionari)". Con la casella attiva il motore traduce
  tutte le righe scelte senza cercare prima nei dizionari (utile dopo "Annulla la Traduzione" per rifare un file senza
  cancellare il suo dizionario). I dizionari non vengono toccati; la scelta resta salvata

## Versione 1.5.9 (fork italiano) - 2026-12-18

- Aiuto > Informazioni su...: nuova finestra in italiano con versione, crediti a voky1, licenza MIT e i dati del
  programma; da lì si arriva anche alle informazioni su Qt (prima la voce "Su Qt" era l'unica e parlava solo di Qt)
- `build.ps1`: la ricostruzione non cancella più i file dell'utente accanto all'.exe (`prefs\config.xml`, `dictionary`,
  `glossario_utente.yaml`, `scelte_traduzioni.yaml`); prima ogni aggiornamento azzerava le impostazioni

## Versione 1.5.8 (fork italiano) - 2026-12-18

- **Esporta solo le righe non tradotte:** nella finestra di esportazione (STBL, XML, XML Deaderpool, JSON e Binario di
  Sims 4 Studio) c'è la nuova scelta "Solo le stringhe non tradotte". Il file contiene l'originale da tradurre e si
  reimporta con "Importa Traduzione" senza toccare le righe già fatte. Se non c'è nulla da esportare il programma avvisa
- **Elenco dei pacchetti aggiornato:** aggiunti a `prefs/dlc.ini` EP20 (All'Avventura), EP21 (Intrighi a Palazzo) e i kit
  SP76, SP77, SP80, con i nomi in 18 lingue letti dai dati dell'installer del gioco
- Opzioni > Dizionari: nuovo pulsante "Aggiorna l'elenco dei pacchetti dal gioco", che aggiunge da solo i pacchetti
  installati ancora mancanti (non modifica le voci esistenti)
- **Guida d'uso** in italiano: file `GUIDA.md` nel repository e nel programma (Aiuto > Guida..., tasto F1)

## Versione 1.5.7 (fork italiano) - 2026-12-18

- Dopo ogni salvataggio o finalizzazione il pacchetto scritto viene riaperto e verificato: file leggibile, tabelle di
  testo presenti nella lingua di destinazione, stesso numero di stringhe, nessuna tabella doppia. Se tutto va bene non
  dice nulla; se trova problemi li elenca (issue #38 del progetto originale)
- README: guida "Il gioco non carica la traduzione" con le cause più comuni fuori dal file
  (mod disattivati dopo un aggiornamento, lingua del gioco, cartella, conflitti, cache)

## Versione 1.5.6 (fork italiano) - 2026-12-18

- Nuova opzione "Ignora la traduzione già presente nel file" (Opzioni > Generale, issue #25 del progetto originale):
  se un mod contiene già la lingua di destinazione, le stringhe ripartono dal testo originale
- Se il file non contiene la lingua originale scelta, all'apertura il programma dice quale lingua ha usato al suo posto
  (prima lo faceva in silenzio)

## Versione 1.5.5 (fork italiano) - 2026-12-18

- Interfaccia italiana completa: aggiunte le 3 frasi mancanti e le 8 traduzioni vuote o rimaste in inglese
  (esporta in JSON/Binario, messaggi di fine traduzione, errori, "GIOCO BASE", "Pacchetti"...)
- Corretti refusi: "Elimina" al posto di "Annulla", "Instanza", puntini di troppo nei menu
- Scheda Opzioni > Motori IA: ora scorre e le etichette non si tagliano più
- Nuovo test che fallisce se una frase del programma non ha la traduzione italiana

## Versione 1.5.4 (fork italiano) - 2026-12-18

- Nuovo comando Traduzione > Revisione IA: un motore IA (Ollama, OpenAI-compatibile, Claude) rilegge le traduzioni
  e propone correzioni con il motivo; tu spunti quelle che condividi e premi "Applica le selezionate"
- Niente cambia da solo: le spunte partono tutte spente, l'annulla del programma riporta indietro le modifiche
- Si sceglie cosa rivedere: righe con problemi, traduzioni non validate, tutte, o la selezione
- Le righe già validate da te non si toccano se non scegli "tutte"; una riga cambiata nel frattempo non viene sovrascritta
- Proposte scartate in automatico: segnaposto alterati, rifiuti del modello, forme con la barra ("stanco/a")
- Usa le regole e il glossario (anche il tuo) come la traduzione; gruppi rifiutati divisi per isolare la riga

## Versione 1.5.3 (fork italiano) - 2026-12-18

- Nuovo comando Traduzione > Incoerenze dei dizionari: trova i testi originali che i dizionari traducono in modi
  diversi, mostra quali dizionari usano ogni variante e ti fa scegliere quale tenere (anche "la più usata per tutti")
- La scelta non modifica i .dct: va in scelte_traduzioni.yaml (cambiabile in config.xml, sezione memory > choices_file)
  e da allora 'Traduci dai dizionari' e la memoria di traduzione usano quella traduzione, senza segnare "da rivedere"
- "Applica al file aperto" aggiorna le righe del file (non quelle già validate da te), con annulla
- Lettura dei dizionari in sola lettura: circa 3 secondi per 2.000 dizionari

## Versione 1.5.2 (fork italiano) - 2026-12-18

- Nuova finestra Opzioni > Glossario: vedi le voci di regole_it.yaml (in grigio) e aggiungi, modifichi o togli le tue
- Le tue voci stanno in glossario_utente.yaml (cambiabile in config.xml, sezione glossary > file, ad esempio verso
  una cartella sincronizzata tra due PC); a parità di termine inglese vince la tua
- Il glossario unito viene usato dai motori IA (nel prompt) e da 'Controlla traduzioni'

## Versione 1.5.1 (fork italiano) - 2026-12-18

- Nuovo comando Traduzione > Controlla traduzioni: corregge da solo i tag di genere (regole_it.yaml) e colora la
  cella della traduzione con problemi (gialla = avviso, arancione = errore); il suggerimento mostra il problema
- Controlli: tag di genere in coppia, segnaposto, tag HTML, a capo, maiuscole, frasi non tradotte, glossario
- Il controllo si rifà da solo dopo traduzioni automatiche, traduzione dai dizionari e modifiche manuali
- Salva con nome (e le altre finestre di salvataggio) parte dalla cartella del file aperto
- Tag di genere aggiunti dal traduttore non sono più segnalati come segnaposto in più
- Prompt dei motori IA con esempi completi (sezione esempi_traduzione di regole_it.yaml)

## Versione 1.5 (fork italiano) - 2026-12-18

- Nuovi motori: servizio IA compatibile con OpenAI (DeepSeek, OpenRouter, Ollama, LM Studio) e Claude
- Chiavi API nel Gestore credenziali di Windows (mai in chiaro); la vecchia chiave DeepL viene spostata da sola
- Memoria di traduzione: i dizionari si consultano prima di chiamare un motore
- Prompt dei motori IA costruito da `regole_it.yaml` (regole, glossario, tag di genere)
- Maiuscole dell'originale rispettate; controllo dei segnaposto con righe "da rivedere"
- Rifiuti dei servizi IA gestiti con motore di riserva; le traduzioni automatiche non sono mai "convalidate"
- Google/MyMemory: pause e nuovi tentativi, messaggi chiari in caso di blocco (429) o limite giornaliero
- Proxy configurabile; tabella delle lingue corretta; destinazione predefinita italiano
- La lingua dell'interfaccia segue quella di Windows (italiano se non disponibile), modificabile nelle Opzioni
- Eseguibile con `build.ps1`; autodiagnosi con `--selftest`

## Version 1.4 - 2025-08-05

- Resolved issues with Google Translate (It's not perfect, so check the results)
- Added support for MyMemory translator as an alternative to Google Translate
- Added support for translating multiple text selections simultaneously
- Added support for JSON and binary files used by Sims 4 Studio
- Added Danish language
- Added French language
- Added Indonesian language
- Added Ukrainian language

Many changes are taken from other forks, for which special thanks to their authors (TURBODRIVER, EliD-Dev, etc).

## Version 1.3.1 - 2024-08-02

- Added German language
- Fixed working with merged packages
- Variables in curly brackets are no longer translated using translators (such as {0.String}, {0.Number}, etc)

## Version 1.3 - 2024-07-09

- Added light and dark themes
- Added Polish language

## Version 1.2 - 2024-06-18

- Added a visual indicator of translation progress
- Fixed several bugs

## Version 1.2 RC - 2024-06-15

- Added the possibility of automatic translation
- Added DeepL support
- The translation files of this application are placed in separate files
- The Sims 4 language settings are placed in a separate file

## Version 1.1.2 - 2020-12-07

- Fixed translation using Google Translate
- Fixed a bug related to incorrect line selection when editing (Windows 7)
  
## Version 1.1 - 2020-11-18

- The list of extensions is made in a separate file, so that I don't have to upload a new version every time, and you download it (for those who use the dictionaries of the base game and extensions)
- Fixed crash with a large number of dictionaries
  
## Version 1.0.1 - 2020-09-24

- Fixed bug with access to settings
  
## Version 1.0 - 2020-09-24

- Added Chinese language
- Аdded 64-bit version (32-bit version will no longer be supported)
- A lot of fixes that are a bit lazy to list
  
## Version 1.0 RC - 2020-08-24

- Added support for STBL files
- Added support for exporting XML files for the Deaderpool's STBL editor
- Added the ability to insert new record
- Added the ability to set the high-bit for groups
- Added the ability to translate from dictionaries created for other mods
- Improved export
- Fixed an error when starting the program if there are non-Latin characters in the path
  
## Version 0.4 - 2020-07-10

- Added Google Translate
- Trying to get rid of virus warnings in Avast antivirus
  
## Version 0.3 - 2020-07-04

- Added support for import XML files created with Deaderpool's STBL editor
- Attempt to fix some problems in the interface
  
## Version 0.2 - 2020-07-02

- Added support for simplified Chinese (CHS_CN)
