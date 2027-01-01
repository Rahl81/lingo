# Guida d'uso – Lingo - Sims 4 Translator

Questa guida è nel repository (`GUIDA.md`) e dentro il programma (menu **Aiuto > Guida...**). Spiega il lavoro di
tutti i giorni e le funzioni aggiunte in questa versione. Le voci di menu sono scritte come appaiono con
l'interfaccia in italiano.

## 1. Primo avvio

1. La prima volta Lingo ti chiede prima la lingua del programma, poi quella **da** cui tradurre (di solito inglese) e quella **in**
   cui tradurre. Le cambi quando vuoi in **Opzioni > Opzioni...**, scheda *Generale* (**Fonte** e **Destinazione**).
2. Scheda *Dizionari*: indica il **Percorso del Gioco** (es. `C:\Program Files (x86)\Steam\steamapps\common\The Sims 4`).
   Premi **Aggiorna l'elenco dei pacchetti dal gioco** per aggiungere espansioni, game pack e kit installati che il
   programma ancora non conosce, poi **Costruisci Dizionari**: il programma legge le traduzioni ufficiali del gioco e
   le usa come suggerimenti.
3. Per tradurre senza spendere nulla bastano i dizionari, **MyMemory** (gratuito) oppure **Ollama** in locale
   (vedi il capitolo 7). Google può bloccare l'accesso dalla tua rete; se succede usa un altro motore.

## 2. Tradurre un mod

La prima volta Lingo ti accompagna con **Il primo mod in 3 passi**: apri, traduci, salva. Lo ritrovi in **Aiuto**.

La barra a icone a sinistra raccoglie i comandi di tutti i giorni: apri, salva, traduci, controlla, scansione mod,
glossario e (in basso) opzioni. Passa il mouse su un'icona per leggere il nome. Sopra la tabella vedi il nome del
file e quante righe sono già tradotte. I menu in alto restano quelli di sempre.

**Barra laterale**: il primo pulsante in alto la allarga mostrando anche le scritte, o la riduce a sole icone.
Il pulsante **Menu** apre tutti i menu (File, Traduzione, Visualizzazione, Opzioni, Aiuto); **Aiuto** in basso apre la
pagina di Lingo con guida, segnalazioni, aggiornamenti, novità e crediti. La barra dei menu in alto parte nascosta: per mostrarla usa **Menu > Barra dei menu** (o **Visualizzazione >
Barra dei menu**). Nascosta, i comandi restano nel pulsante Menu e le scorciatoie funzionano lo stesso.
Subito sotto **Traduzione Automatica** ci sono sempre **Importa Traduzione** ed **Esporta Traduzione** (gli stessi
comandi del menu File; Esporta fa scegliere il formato). Sono attivi quando c'è un file aperto.

**Vista focus** (icona col mirino nella barra, oppure **Visualizzazione > Vista focus**, tasto F6): una frase
alla volta. Scegli una riga dall'elenco a sinistra, correggi la traduzione a destra e premi **Convalida e avanti**
(Ctrl+Invio). **Proponi** chiede una traduzione al motore scelto; **Salta** (Alt+Destra) passa alla riga dopo senza
convalidare. Se cambi riga con un testo scritto a metà, resta come «Parziale». I filtri per stato in alto servono
bene qui: togli la spunta a tutto tranne «Non tradotte» e scorri solo quelle.


1. **File > Carica File...** e scegli il `.package` del mod (con **Aggiungi File...** ne affianchi un altro).
2. L'etichetta a destra indica lo stato: *Da tradurre* (la traduzione è uguale all'originale), *Da convalidare* (la
   traduzione c'è già, ma non l'hai ancora controllata), *Parziale*, *Convalidata*.
3. **Traduzione > Traduci dai Dizionari** riempie le righe di cui esiste già una traduzione nei dizionari.
4. **Traduzione > Traduzione Automatica...** manda le righe a un motore (Google, MyMemory, DeepL, IA).
   Le righe tradotte risultano **convalidate subito** (come nel programma originale); se preferisci che restino
   "tradotte, da controllare" spegni **Convalida subito le traduzioni automatiche** in Opzioni > Generale. Le righe
   con problemi (segnaposto rovinati) restano sempre da rivedere. Per rifare una traduzione senza
   riusare i dizionari (anche quello del file stesso) attiva **Traduci da zero (non usare i dizionari)**.
   **Con la chat di DeepSeek** (sotto *Traduzione Automatica*): Lingo prepara il file in `chat\`, copia le regole e apre il sito.
   Nella chat premi Ctrl+V, trascina il file e invia; poi scarichi il file tradotto e premi **Importa il file tradotto...**.
   Serve un account DeepSeek. Se la chat si ferma a metà importa quello che c'è, poi prepara di nuovo solo le righe mancanti.
5. **Cerca**: la casella in alto cerca insieme nell'originale e nella traduzione; accanto scegli se limitarla a una colonna o all'ID.
   Doppio clic su una riga per modificarla a mano. Tasto destro: *Convalida come [tradotto]*, *[lavori in corso]*,
   *Annulla la Traduzione*.
6. **File > Salva** scrive la traduzione nel pacchetto. Dopo il salvataggio il programma **riapre il file e lo
   verifica** (lingua, tabelle, frasi): se trova problemi te lo dice.

**Metti nel gioco** è il modo più semplice: scrive la traduzione dentro il mod, tiene sempre una copia dell'originale
(`.backup`) e alla fine dice che cosa fare nel gioco.

**Script dei mod (`.ts4script`).** I testi dello script compaiono nella stessa tabella. Quelli segnati "da confermare" restano in inglese finché non li controlli. Premi **Salva** una volta: Lingo crea il file di traduzione del mod e la copia tradotta dello script, in Documenti, nella cartella "Lingo - script tradotti". A gioco chiuso metti la copia in Mods al posto dello script originale e tieni l'originale fuori da Mods: mai tutti e due. Quando il mod si aggiorna, apri lo script nuovo e salva di nuovo. **File > Quali file devo tradurre?** ti dice quali file di un mod servono.

**Finalizza il mod** crea il pacchetto pronto per il gioco. Se l'opzione è attiva, prima fa una copia: `.backup` è
l'originale e non cambia più, `.previous.backup` è il mod com'era prima dell'ultima volta.

## 3. Scansionare la cartella dei mod

Per sapere quali mod hanno ancora testi da tradurre: **File > Scansiona cartella mod...**

1. Scegli la cartella (di serie `Documenti\Electronic Arts\The Sims 4\Mods`) e premi **Scansiona**. Il programma
   legge ogni `.package` **senza modificarlo**; con migliaia di file basta qualche decina di secondi, e le volte
   dopo è più rapido perché ricorda i file che non sono cambiati.
2. L'elenco mostra, per ogni file: **Non tradotto**, **Incompleto** (righe ancora uguali all'inglese),
   **Da aggiornare** (il mod ha righe nuove, o la traduzione ne ha di non più esistenti). I file senza testi
   (quasi tutti i CC) e quelli completi sono nascosti: la casella *Mostra anche i file completi* li fa vedere.
3. Con *Solo file con almeno questo numero di righe da fare* togli i file con una o due righe (per esempio i nomi
   dei CC) e guardi i mod con testi veri. Clicca sulle intestazioni per ordinare.
3b. Se la traduzione è in un file a parte (`1_Nome_ITA_IT.package`, anche in un'altra sottocartella o con un nome
   diverso, anche "unito" per più moduli), la scansione la riconosce dal contenuto: il mod risulta completo, o con
   le sole righe che mancano. Dopo un salvataggio l'elenco si riaggiorna da solo. *Vai al file* apre la cartella; *Rinomina...* serve per dare
   a un file di traduzione il nome con `_ITA_IT`, così viene riconosciuto.
3b2. L'elenco dell'ultima scansione si ricorda: alla riapertura compare subito e il programma controlla da solo
   (in sottofondo) quali mod sono cambiati, nuovi o spariti, guardando data e dimensione dei file.
3c. Il campo **Cerca nell'elenco** filtra mentre scrivi: "wicked kinky" mostra solo i file che hanno entrambe le
   parole nel nome o nel percorso.
4. I file di traduzione fatti dal programma (con `_ITA_IT` nel nome) non vengono analizzati: restano fuori
   dall'elenco, oppure compaiono **in verde** come *Tradotto* con la casella *Mostra anche i file di traduzione*.
   Nel campo sotto puoi indicare altri pezzi di nome da trattare allo stesso modo (separati da virgola).
5. **Doppio clic** su un file lo apre nel programma, pronto da tradurre. Con **Ctrl** o **Maiusc** scegli più
   file e li apri insieme con *Apri i file selezionati*. La finestra della scansione **resta aperta**: la chiudi
   tu. Per riaprirla c'è l'icona del mirino nella barra laterale (o **File > Scansiona cartella mod...**).
6. **Segna come tradotto** (pulsante o tasto destro) mette da parte un file che consideri finito: non compare più
   nelle scansioni e, con *Mostra anche i file tradotti*, lo vedi in verde. Se il file cambia (per esempio il
   mod si aggiorna) la segnalazione decade da sola e il file torna in elenco. *Togli la segnalazione* lo
   rimette in elenco subito.
   **Ignora questo mod** fa di più: il mod non compare più da nessuna parte, nemmeno quando cambia. Lo trovi anche in
   *Aggiorna le mie traduzioni* e in *Controlla la cartella Mods*. Per rimetterlo in elenco usa *Togli la segnalazione*
   (con *Mostra anche i file tradotti*), oppure *Mod ignorati* nella finestra del controllo.

7. **Aggiorna le mie traduzioni...** serve quando i mod cambiano versione. Lingo tiene le righe ancora buone, prende dai
   tuoi dizionari quelle che conosce e ti mostra quante restano da tradurre. Scegli i mod, premi *Traduci le righe
   nuove* (con un servizio a pagamento vedi prima il costo stimato), controlla e correggi con un doppio clic, poi
   *Salva...*: compare un riepilogo e solo dopo il tuo sì i file vengono scritti. I mod non si toccano mai: cambiano
   solo i file di traduzione, e di ognuno resta una copia accanto.
8. **Controlla la cartella Mods...** cerca la causa più comune dell'inglese nel gioco: traduzioni doppie, rimaste
   senza il loro mod, o indietro rispetto al mod. È solo un rapporto. Se vuoi, metti la spunta ai file che non ti
   servono e spostali: finiscono in *Lingo - traduzioni spostate*, accanto alla cartella Mods, e si possono rimettere a
   posto. Non viene cancellato niente.
   Per una riga *Da aggiornare* premi *Apri e traduci* (o doppio clic): il mod si apre con la traduzione che hai già.
   Se la traduzione è unita, scegli prima quale mod. *Aggiorna le mie traduzioni...* lavora sulle righe spuntate o
   selezionate, e scrive nel file di traduzione che hai già: per i file uniti è la strada migliore. La finestra resta
   aperta mentre lavori e si aggiorna dopo ogni salvataggio.

Questi due pulsanti si accendono a scansione finita, con *Includi le sottocartelle* attivo.

I **codici interni** dei mod, come `posturalpost_moduletwo_sub` o `Nome_File.package`, non sono frasi: Lingo non li conta e
non li traduce. Se ne hai già tradotto uno, la tua traduzione resta. Restano così anche con
**Traduci da zero**. Per tradurne uno lo stesso, apri la riga e scrivi il testo a mano.

Negli elenchi con le caselle, quella in cima alla colonna spunta o toglie tutto in un colpo; un trattino vuol dire che ne
hai scelti solo alcuni.

Il «già tradotto» è una **stima**: una frase che in italiano si scrive uguale all'inglese risulta non tradotta
(nomi propri e sigle in maiuscolo non contano). La proposta di scansione compare una sola volta al primo avvio.

## 4. Esportare solo le righe non tradotte

Utile se vuoi far tradurre a mano o con un altro strumento soltanto ciò che manca.

1. **File > Esporta Traduzione** e scegli il formato (STBL, XML, XML per l'editor di Deaderpool, JSON o Binario di
   Sims 4 Studio).
2. Nella finestra, sotto *Righe esportate*, scegli **Solo le frasi non tradotte**.
3. Nel file ci sono solo le righe ancora da tradurre, con il **testo originale**. Traducile (in un editor di testo o
   in un altro strumento) **senza cambiare gli identificativi** (`Key` / `id` / `InstanceID`).
4. Torna nel programma: **File > Importa Traduzione...**, scegli il file e *Importa*. Il programma abbina le righe
   per identificativo e **non tocca** quelle già tradotte.

Le altre scelte: **Tutto**, **Tutto tranne le frasi non tradotte** (la scelta di prima), **Solo Selezione**
(le righe selezionate, qualunque stato abbiano). Accanto a ogni scelta c'è **quante righe** finiranno nel file. Se con la scelta fatta non c'è niente da esportare, il programma
te lo dice e non crea il file.

## 5. Se qualcosa non va: il registro

Il programma scrive un **registro** di ciò che fa (file aperti, traduzioni con motore e numeri, salvataggi,
scansioni, errori) in `logs\sims4translator.log`. Non contiene chiavi API, testi dei mod né il tuo nome utente.
Con **Aiuto > Esporta il registro (log)...** lo salvi in un file da allegare quando segnali un problema;
**Aiuto > Apri la cartella del registro** apre la cartella.

Se The Sims 4 è aperto e provi a salvare su un file che esiste già, il programma ti avvisa prima di scrivere:
chiudi il gioco e premi *Riprova*.

Cerca e sostituisci cerca il testo **così com'è** (anche parentesi e graffe, come `Deluso(a)` o `{M0.o}`)
e dice quante righe ha cambiato.

## 6. Controllare la qualità

- **Traduzione > Controlla traduzioni**: corregge da solo ciò che è certo (per esempio i tag di genere) e colora
  le celle della colonna *Traduzione* che hanno problemi (segnaposto rovinati, maiuscole, regole del progetto).
  Passa il mouse su una cella colorata per leggere il motivo. Se la frase va bene così, convalidala a mano (tasto
  destro > *Convalida come [tradotto]*): il colore sparisce e torna solo se cambi il testo.
  Per vedere **solo le righe segnalate** premi **Mostra solo le righe segnalate** nel messaggio di fine controllo,
  oppure il pulsante **Segnalate** (triangolo giallo, con il numero) sopra la tabella. Quando correggi una riga
  sparisce dall'elenco; **Mostra tutte le righe** riporta tutto come prima.
- **Frasi diverse** (il pulsante accanto) è un'altra cosa: mostra le righe in cui il testo originale è cambiato
  rispetto al tuo dizionario (per esempio dopo un aggiornamento del mod) o la traduzione importata è diversa dalla tua.
  Se non ce ne sono, il programma te lo dice.
- **Opzioni > Glossario...**: aggiungi i tuoi termini fissi (file `glossario_utente.yaml`); si sommano a quelli di
  `regole_it.yaml` e vengono dati ai motori IA e al controllo.
- **Traduzione > Incoerenze dei dizionari...**: trova lo stesso testo tradotto in modi diversi nei dizionari e ti
  fa scegliere quello giusto (la scelta resta salvata in `scelte_traduzioni.yaml`).
- **Traduzione > Revisione IA...**: un motore IA propone correzioni; le caselle sono spente di partenza, scegli tu
  riga per riga e poi applica (si può annullare).

## 7. Altre opzioni utili

- **Ignora la traduzione già presente nel file** (Opzioni > Generale): le righe ripartono dal testo originale,
  come se il mod non avesse la traduzione. Vale dalla prossima apertura di un file.
- **Salvataggio della traduzione senza conflitti** (sperimentale) e **backup prima della finalizzazione**.
- **Lingua dell'interfaccia e tema** (**Opzioni > Opzioni...**, scheda *Generale*, gruppo *Interfaccia*): cambiano
  dopo il riavvio. I temi sono: Segui Windows, Chiaro, Scuro, Plumbob
  (chiaro, verde), Mezzanotte (scuro, blu), Carta calda (chiaro, beige), **Natale** (chiaro, rosso e verde) e Alto
  contrasto (nero e giallo). Con il tema **Natale** (dopo il riavvio) Lingo indossa il cappello di Babbo Natale e sulle
  schermate compaiono una ghirlanda di lucine e la neve che cade; non intralciano il mouse. Nella riga *Icona* c'è anche
  *Lingo con il cappello di Babbo Natale*.
  Nella tabella lo stato di ogni riga è l'etichetta colorata nell'ultima colonna.
- **Tradurre l'interfaccia** (stessa scheda, pulsante **Traduci l'interfaccia...** accanto alla lingua): apre l'editor
  delle traduzioni. Mostra ogni frase del programma con l'originale inglese e la tua traduzione; le righe **da
  tradurre** sono ambra, quelle che rompono i codici `{}` dell'originale sono **rosse**. In alto vedi quante frasi
  hai tradotto. Puoi **correggere una lingua** (*Carica la traduzione in uso* o *Apri...*) oppure **aggiungerne una
  nuova** (*Nuova lingua...*: codice come `es_ES` e nome come `Español (Spanish)`). *Salva* scrive il file in
  `prefs\interface`; la lingua compare nell'elenco e i testi nuovi si vedono al riavvio.
  **Invia al progetto...** salva il file, copia il titolo negli appunti, ti mostra il file in Esplora risorse e apre la
  pagina del progetto su GitHub: lì trascini il file e premi il pulsante verde, e GitHub propone la tua traduzione
  (una *Pull Request*) al progetto. Se viene accettata, entra negli aggiornamenti per tutti. Serve un account GitHub
  gratuito; **il programma non invia nulla da solo** e non usa chiavi.
- **Aggiornamenti** (menu **Aiuto > Controlla aggiornamenti...**, o il pulsante **Aggiornamento** nella barra laterale
  sotto Opzioni, che si colora quando c'è una versione nuova): all'avvio il programma guarda, al massimo una volta
  al giorno, se il progetto ha pubblicato una versione più recente. Se sì, ti chiede se scaricarla: **senza il tuo sì
  non scarica né installa nulla**. Il file viene controllato (impronta SHA-256 e **firma** dell'autore) prima dell'uso; poi il programma si
  chiude (chiedendo di salvare), si aggiorna e si riapre da solo. Impostazioni, dizionari, registri e glossario restano
  dove sono; se l'aggiornamento non riesce, torna la versione di prima (il resoconto è in `logs\update.log`). Per non
  controllare all'avvio togli la spunta a *Controlla gli aggiornamenti all'avvio del programma* (stessa scheda).
- **Icona del programma** (stessa scheda, riga *Icona*): puoi scegliere tra Lingo (predefinita), Fumetti, Libro aperto e
  Globo. Il cambio è **immediato** (finestra e barra delle applicazioni). L'icona del file `.exe` nella cartella resta
  quella di Lingo: è incisa nel file e non si può cambiare da dentro il programma.
- **Proxy**: automatico (di sistema), nessuno o manuale.
- **Lingo, il robottino assistente**: sta fermo nella sua stanza, a destra della tabella. Lo sfondo si sceglie con il
  tasto destro sulla stanza o in **Opzioni > Generale > Stanza di Lingo**, dove puoi anche aggiungere un'immagine tua.
  Se lo trascini fuori, o scegli *Fammi girare per la finestra* nel suo menu, va in giro liberamente: la stanza
  resta al suo posto e lui ci torna a riposarsi quando vuole. La stessa voce lo fa restare sempre a casa. Saluta e dà
  qualche consiglio. Cliccalo: ti propone le azioni più semplici (Carica File, Scansione cartella mod, Glossario,
  Opzioni, Guida...). Puoi **trascinarlo** dove vuoi (si ricorda il posto), e nel suo menu trovi **Resta fermo**,
  **Non parlare da solo** e **Nascondi**. Per farlo tornare: menu **Visualizzazione > Mostra assistente**.
- **Scegliere un altro assistente**: clicca su Lingo e poi **Scegli il tuo assistente...** (oppure **Opzioni > Generale**).
  Il Lingo di base c'è sempre; gli altri si scaricano o si aggiungono da un file `.zip`, e si possono eliminare. I pacchetti
  contengono solo immagini: Lingo rifiuta quelli con dentro altro. Con questi assistenti nel menu c'è anche **Grandezza**:
  piccola, grande o molto grande.
- **Chiedere a Lingo**: nel suo menu scegli **Chiedi a Lingo...**, scrivi la domanda e premi Invio. Risponde con
  **Ollama in locale** (gratis, nulla esce dal tuo computer): serve Ollama con almeno un modello (vedi sezione 9).
  Se nella domanda nomini un'azione (aprire un file, la scansione, il glossario...), nel fumetto compare un
  pulsante **Apri: ...** che la esegue solo se lo clicchi. Le risposte di un modello piccolo possono essere imprecise:
  per le cose importanti vale la Guida.

### Importare ed esportare i tuoi dati

**File > Importa dati...** prende dizionari, regole, glossario, traduzioni scelte e segni di scansione dalla cartella
di un'altra installazione (anche il programma originale) o da uno .zip creato con **Esporta dati...**. Le voci si
aggiungono, non si cancella nulla; sui doppioni resta la tua, salvo spuntare la casella. Prima viene fatta una copia
di sicurezza in `backup_import\`. Le impostazioni passano solo se le spunti; le chiavi API mai. Poi riavvia.

## 8. Il gioco non carica la traduzione

Se il programma non segnala problemi e in gioco vedi comunque l'inglese, di solito il problema è fuori dal file:

1. **Mod attivati**: in gioco Opzioni > Altro > *Abilita contenuti personalizzati e mod* (e *Consenti mod con
   script*). Dopo un aggiornamento del gioco queste caselle si disattivano spesso.
2. **Lingua del gioco** impostata su Italiano (nell'app EA o su Steam).
3. **Cartella**: `Documenti\Electronic Arts\The Sims 4\Mods`, al massimo 5 sottocartelle; i mod con script a 1 livello.
4. **Più file per lo stesso testo**: se due pacchetti hanno la stessa tabella nella stessa lingua ne vale uno solo.
5. **Cache**: a gioco chiuso cancella `localthumbcache.package` e la cartella `cache` in
   `Documenti\Electronic Arts\The Sims 4`.
6. **Mod aggiornato dopo la traduzione**: rifai la traduzione sul file nuovo.

## 9. Motori di traduzione

| Motore | Costo | Note |
|---|---|---|
| Dizionari (`.dct`) | gratis | Si usano sempre per primi (memoria di traduzione). |
| MyMemory | gratis | Con limite giornaliero; di solito raggiungibile. |
| Google | gratis | Può rispondere 429 (accesso bloccato) da alcune reti. |
| Ollama (locale) | gratis | Opzioni > *Motori IA* > riquadro **Ollama**: il programma guarda la tua scheda video, ti propone il modello adatto, lo scarica (dopo la tua conferma) e con **Usa questo modello** imposta tutto da solo (il pulsante si accende quando il modello è sul PC). Negli elenchi dei motori lo trovi con il nome **Ollama**. La prima volta il modello deve caricarsi in memoria e può volerci qualche minuto; poi le righe arrivano a gruppi piccoli e **Interrompi** ferma subito, tenendo quelle già fatte. Se Ollama non è installato, **Scarica Ollama...** apre la pagina ufficiale. Serve un PC con scheda video. |
| LM Studio (locale) | gratis | Opzioni > *Motori IA* > servizio compatibile OpenAI; indirizzo `http://localhost:1234/v1`, un modello a tua scelta, chiave vuota. |
| DeepL, DeepSeek, OpenRouter, Claude | a pagamento | Facoltativi. |

Le **chiavi** si scrivono in *Opzioni > Motori IA* e vengono conservate nel **Gestore credenziali di Windows**, mai
in chiaro nei file né nel repository. Con un servizio IA a pagamento Lingo dice prima il costo stimato, e si ferma prima di
superare il **Tetto di spesa** scelto lì. Se non conosce il prezzo del modello te lo dice: puoi scriverlo tu (DeepL si paga a
caratteri, il tetto non vale). Se un servizio IA rifiuta una frase (contenuti per adulti), la riga viene
segnata e passata al **motore di riserva** scelto nelle Opzioni.

### Il dizionario dice "Manca ENG_US"

Il dizionario ufficiale mette in corrispondenza i testi inglesi del gioco con quelli italiani, quindi servono i
file di entrambe le lingue (`Data\Client\Strings_ENG_US.package` e `Strings_ITA_IT.package`). Se Steam ha il gioco
in italiano, di solito c'è solo l'italiano: il programma te lo dice in Opzioni > Dizionari. Per avere anche
l'inglese bisogna installarlo dal launcher del gioco (la lingua di Steam può togliere l'altra: fai prima una copia
di `Data\Client`). Senza, si traduce lo stesso: manca solo il suggerimento delle frasi ufficiali.

## 10. Dove sono i file

- `prefs\dlc.ini`: elenco dei pacchetti del gioco (nomi nelle varie lingue).
- `regole_it.yaml` (se presente): regole e glossario di base; `glossario_utente.yaml`: i tuoi termini.
- Ogni lingua del gioco ha già **regole predefinite** per i motori IA (tono, maiuscole, parole composte, generi).
- **Insegnare al programma**: seleziona una o più righe, tasto destro, **Aggiungi alle Regole...** (il testo intero sarà
  sempre tradotto così) o **Aggiungi al Glossario...** (la parola vale anche dentro le frasi). Valgono subito, con tutti
  i motori. Le regole aggiunte si rivedono in **Opzioni > Motori IA > Regole aggiunte da me...**.
- Regole tue, per qualunque lingua: **Opzioni > Motori IA > Regole di traduzione > Crea le mie regole** crea
  `regole.yaml` e lo apre (le spiegazioni sono dentro, in inglese). Si aggiungono a quelle predefinite e vincono. Se nel
  file c'è un errore, il programma ti dice in quale riga. Vale quando `lingua_destinazione` è quella in cui stai traducendo.
- `*.dct`: i dizionari (formato invariato, compatibile con quelli già in uso).
- `prefs\config.xml`: le tue impostazioni (non va condiviso).
- `prefs\scan_cache.json`: la memoria della scansione dei mod (si può cancellare, si rifà da sola).
- `logs\sims4translator.log`: il registro (si esporta da Aiuto).
- `recupero\`: la copia delle righe non ancora salvate. Se Lingo si chiude all'improvviso, alla riapertura propone di recuperarle.
- `dictionary\nome.dct.bak`: il dizionario com'era prima dell'ultimo salvataggio.
- `prefs\scan_marks.json`: i file che hai segnato come tradotti (non cancellarlo, o le segnalazioni si perdono).

La pagina **Aiuto** (pulsante in fondo alla barra laterale) raccoglie guida, segnalazioni, aggiornamenti, novità e chi ha
collaborato. La finestra **Aiuto > Informazioni su...** mostra la versione del programma e i crediti tecnici.

Per segnalare un problema o proporre una modifica, apri una segnalazione nel repository del progetto.

## Glossari condivisi

Nella finestra **Glossario**:

- **Scarica i termini della comunità...** prende quelli della tua lingua. I **Nuovi** sono già spuntati; per quelli **Diversi** resta il tuo, se non scegli l'altro. **Togli i termini scaricati** li rimuove tutti.
- **Condividi i miei termini...**: spunti solo quelli che vuoi dare, salvi il file e lo alleghi su GitHub (serve un account gratuito, e lì è pubblico). Entrano nel glossario comune solo dopo un controllo.
