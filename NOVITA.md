## Versione 2.0.10 · 1 gennaio 2027

- **Novità: traduzione degli script dei mod** (.ts4script): i loro testi compaiono nella stessa tabella. Scrivo una copia tradotta e l'originale resta intatto.
- **Quali file devo tradurre?** (menu File): scegli i file di un mod e ti dico in parole semplici quali servono.
- **La scansione della cartella Mods vede anche gli script**: ti mostra, mod per mod, le frasi che stanno solo nel file .ts4script, senza ripetere quelle già nel package.
- **Un solo Salva**: crea insieme la traduzione dei package e la copia dello script. Se lo script resta da salvare ti avviso, e ti mostro una breve guida su cosa fare.
- **Maschile e femminile solo per le persone**: le cose restano normali ("letto rumoroso", non "rumoroso/a"). Se il motore sbaglia, richiedo la riga e, se resta, te la segnalo.
- **Glossari condivisi**: nel Glossario puoi scaricare i termini degli altri giocatori per la tua lingua e scegliere quali tenere. Puoi anche condividere i tuoi: partono solo quelli che spunti, e li alleghi tu su GitHub.
- **Parole rimaste in inglese**: se una parola comune resta in inglese dentro una frase italiana (come "Chiedi sul Soulmate"), richiedo la riga e, se resta, te la segnalo.
- **Meno righe gialle con Ollama**: quando ricopia l'inglese invece di tradurre, richiedo quelle righe una alla volta.
- **Metti nel gioco**: con un pulsante nuovo scrivo la traduzione dentro il mod. Prima tengo sempre una copia dell'originale, poi ti dico cosa fare nel gioco.
- **Più facile se sei nuovo**: la barra a sinistra parte larga, con il nome accanto a ogni icona. Ho usato parole più semplici (frasi, tabella, codice, mod).
- **Parole tra parentesi graffe**: ora faccio tradurre anche i pronomi inglesi, come `{M1.He}{F1.She}`, quando traduci con l'intelligenza artificiale. Se ne resta uno, ti segnalo la riga. Le frasi scritte tutte tra le parentesi vengono tradotte.
- **Se Google non risponde**: ti chiedo se vuoi provare MyMemory per le righe rimaste. Il motore che hai scelto non cambia.
- **Glossario**: ogni tuo termine ora ricorda la sua lingua (nuova colonna *Lingua*). I termini che avevi già continuano a valere per tutte.
- **"Sim" resta "Sim"**: correggo il plurale inglese "Sims" (non in "The Sims" e "Sims 4").
- **Nuovo tentativo col glossario**: se la risposta è la frase inglese ripetuta, tengo la traduzione buona che avevo.

## Versione 2.0.9 · 31 dicembre 2026

- **Apri con Lingo**: con il tasto destro su un file `.package` o `.stbl` lo apri in Lingo. Il doppio clic resta al programma di prima. Lo attivi nell'installazione o nelle Opzioni. Con il menu di serie di Windows 11 la voce è sotto *Mostra altre opzioni*. Se Lingo è già aperto, il file arriva in quella finestra.
- **Sfondi delle feste**: a Natale, Capodanno, Carnevale, San Valentino, Pasqua, d'estate e a Halloween la stanza di Lingo cambia da sola, poi torna la tua. Puoi spegnerlo nelle Opzioni, o scegliere quegli sfondi quando vuoi.
- **Cappelli delle feste**: a Capodanno gli assistenti mettono il cappellino a cono, a Natale quello di Babbo Natale.

## Versione 2.0.8 · 31 dicembre 2026

- **Lingo nell'installazione**: il file di installazione ora ha una schermata di benvenuto e mostra Lingo in ogni passaggio. Il programma funziona come nella 2.0.7.

## Versione 2.0.7 · 31 dicembre 2026

- **Al primo avvio**: Lingo chiede anche la cartella dei mod e il motore di traduzione (si possono saltare). Mentre traduci si vede quale motore lavora, e se Google non risponde lo sai in pochi secondi. Annulla e Ripeti sono due frecce ben visibili,.
- **Righe rimaste in inglese** (con almeno due parole): non vengono più convalidate da sole.
- **Finestra di aggiornamento nuova**: quando esce una versione, all'avvio vedi quella che hai, quella nuova, la dimensione e le novità. Si scarica solo se lo chiedi. Puoi dire di non mostrarla più all'avvio: il pulsante *Aggiornamento* resta colorato.
- **File di installazione**: se preferisci, installi Lingo come un normale programma, con il collegamento sul desktop, e lo disinstalli da Windows scegliendo se tenere i tuoi dizionari.
- **Copia di sicurezza**: scegli una cartella nelle Opzioni e, quando chiudi, Lingo ci salva dizionari, glossario e regole (restano le ultime 5 copie).
- **La ricerca trova tutto**: cerca insieme nell'originale e nella traduzione. Accanto alla casella c'è scritto dove sta cercando, e puoi limitarla a una sola colonna o all'ID.
- **Basta "Il/La" davanti ai nomi**: i modelli IA, soprattutto quelli piccoli di Ollama, a volte scrivevano `Il/La {0.String}` o aggiungevano parole come `simName`. Ora le istruzioni lo vietano, Lingo toglie da solo l'articolo doppio e rifà la riga se trova parole inventate. Se restano, la riga è da rivedere.
- **DeepSeek con la chat**: Lingo prepara il file e le regole, apre il sito, e poi importa il file tradotto controllando ogni riga. Il pulsante è sotto *Traduzione Automatica*.
- **Il primo mod in 3 passi**: al primo avvio Lingo ti accompagna da un pulsante all'altro. Si può saltare, e si ritrova in *Aiuto*.
- **Pulsanti nuovi nella barra laterale**: *Chiudi*, rosso e ben visibile, e *Revisione IA*.
- **Importa traduzione**: un file con righe non ancora tradotte non svuota più quelle righe.
- **Frasi tra parentesi con Ollama**: non danno più l'errore "JSON non valido" e Lingo toglie le parentesi raddoppiate e i trattini, i "$" e gli asterischi aggiunti dal modello.
- **Annulla e Ripeti**: due pulsanti in alto (Ctrl+Z e Ctrl+Y), fino a 50 passaggi, anche dopo una traduzione di molte righe. Non riportano indietro un file già salvato: dopo aver annullato, salva di nuovo.
- **"Sim" resta "Sim"**: Lingo corregge `un{M0.Sim}{F0.Sima}` e segnala "Sima", "Sime", "Simi" e gli asterischi aggiunti, anche quando arrivano da un dizionario.
- **Registro più utile**: per ogni riga non tradotta o da rivedere scrive il file, il numero di riga, l'ID e il motivo (mai il testo).

## Versione 2.0.6 · 30 dicembre 2026

- **Aggiorna le mie traduzioni**: quando un mod cambia versione, Lingo tiene le righe ancora buone, riusa i tuoi dizionari e traduce solo quelle nuove. Vedi tutto prima di salvare. Il pulsante è nella finestra della scansione.
- **Controllo della cartella Mods**: trova le traduzioni doppie, vecchie o rimaste senza il loro mod, spesso la causa dell'inglese nel gioco. Non cancella niente: se vuoi, sposta i file in una cartella di copia, e puoi rimetterli a posto. Da lì apri e traduci subito un mod, e la finestra resta aperta mentre lavori.
- **I codici interni non si traducono più**: nomi come `posturalpost_moduletwo_sub` o `Nome_File.package` non contano come righe da fare e non si mandano al motore, nemmeno con *Traduci da zero*. I mod che contengono solo quelli spariscono dall'elenco. Le traduzioni che hai già restano.
- **Ignora questo mod**: non compare più negli elenchi, nemmeno quando cambia. Si può sempre rimettere.
- **Seleziona tutti**: una casella in cima agli elenchi spunta o toglie tutto in un colpo.
- **Maschile e femminile sempre in coppia**: se il motore scrive `gelos{M0.o}` e dimentica `{F0.a}`, Lingo lo completa da solo. Quando non è sicuro richiede la riga, e se resta sbagliata la segnala. Il problema si legge anche aprendo la riga.
- **Un nuovo assistente, Lingo Androide**: una donna androide che cammina, saluta, parla e indica. Clicca su Lingo, poi *Scegli il tuo assistente*.
- **Assistenti più grandi, in proporzione alla stanza**: crescono con la finestra, e nel loro menu scegli la *Grandezza*. La stanza si allarga un po' quando c'è posto, così i gesti si vedono interi.
- **Il lavoro non si perde**: se il programma o il computer si spegne all'improvviso, alla riapertura Lingo propone di recuperare le righe che non avevi salvato.
- **Salvataggi più sicuri**: se qualcosa va storto mentre salvi, il dizionario e il mod restano com'erano. Di ogni dizionario resta anche la versione di prima. Vale anche per le impostazioni.
- **Finalizzare più volte** lo stesso mod ora funziona, e la copia dell'originale non viene mai sovrascritta.
- **Tetto di spesa vero**: con un servizio IA a pagamento Lingo dice prima il costo stimato, e si ferma prima di superare il limite che hai scelto. Ti avvisa anche se il motore di riserva è a pagamento e non ne conosce il prezzo.
- **DeepSeek**: Lingo usa il modello nuovo, deepseek-flash. Se avevi quello vecchio, deepseek-chat, cambia da solo.
- **Una stella su GitHub**: nella finestra Aiuto c'è come metterla, con le immagini. È gratis. Ogni tanto lo ricorda anche Lingo, al posto del caffè.
- **Uscire o aprire un altro file** chiede sempre se vuoi salvare.

## Versione 2.0.5 · 29 dicembre 2026

- **Le lingue si scelgono subito**: al primo avvio Lingo chiede in che lingua vuoi il programma e in che lingua vuoi tradurre. Chi aggiorna lo vede una volta, con le sue lingue già scelte.
- **Scegli il tuo assistente**: oltre al Lingo di sempre c'è Lingo 3D, che saluta, pensa, si siede e si stira. Clicca su Lingo, poi *Scegli il tuo assistente*.
- **La stanza di Lingo è realistica**: sei sfondi nuovi, compreso il Natale con albero e luci. Tasto destro sulla stanza per scegliere.
- **Lingo libero va e viene**: quando gira per la finestra la stanza resta aperta e lui ci torna da solo.
- **Aggiungi alle Regole** e **Aggiungi al Glossario**: la traduzione è sempre già compilata, anche quando è uguale all'originale.
- **Tedesco migliore con l'IA**: termini ed esempi del gioco proposti da un utente tedesco.
- **Chiusura corretta**: Lingo si chiude bene anche mentre controlla gli aggiornamenti o scansiona i mod.

## Versione 2.0.4 · 29 dicembre 2026

- **MyMemory**: niente più frasi "simili" prese dal suo archivio, con codici o parole che non c'entrano. I codici inventati si tolgono con ogni motore.
- **Revisione IA**: una proposta che non corrisponde alla sua riga viene scartata e richiesta da sola. Con Ollama si lavora a piccoli gruppi.
- **IA in tutte le lingue**: le istruzioni non contengono più esempi in italiano se traduci in un'altra lingua. Il motivo delle correzioni è nella lingua del programma.

## Versione 2.0.3 · 29 dicembre 2026

- **Lingo ha la sua stanza**, a destra della tabella: sta fermo lì finché non lo porti fuori tu. Scegli lo sfondo in **Opzioni > Generale** (biblioteca, aula, studio di notte, giardino, semplice) o aggiungi un'immagine tua.
- **Aggiungi alle Regole** e **Aggiungi al Glossario** con il tasto destro su una o più righe: valgono subito, con tutti i motori.
- **Il glossario comanda**: se il motore non lo rispetta, il programma glielo fa rifare con il termine giusto.
- **Codici al sicuro**: `{0.String}`, `§` e `&` restano come nell'originale, in tutte le lingue. Niente più traduzioni TUTTE MAIUSCOLE se l'originale non lo è.
- **Da convalidare**: le righe che nel file hanno già una traduzione non risultano più "Da tradurre".

## Versione 2.0.2 · 29 dicembre 2026

- **Ollama non sembra più bloccato**: vedi le righe arrivare una alla volta, con il tempo trascorso, e puoi fermarlo subito tenendo quelle già fatte.
- **Ollama si chiama Ollama** anche negli elenchi dei motori, e **Usa questo modello** si accende solo se il modello è davvero sul PC.
- **Regole predefinite per tutte le lingue del gioco**: tono informale, maiuscole giuste, niente trattini inventati. Le tue regole si aggiungono e vincono.
- **Errori nelle regole o nel glossario**: il programma ti dice in quale riga sono. Un pulsante crea o apre le tue regole.
- **Interfaccia completa in tutte le 12 lingue**. I testi nuovi sono tradotti con l'IA e non ancora controllati da madrelingua: le correzioni sono benvenute.
- **Esporta**: accanto a ogni scelta vedi quante righe finiranno nel file, e il formato binario in un file solo non perde più righe.

## Versione 2.0.1 · 23 dicembre 2026

- **Nuova pagina Aiuto**: guida, segnalazioni, aggiornamenti e novità in un posto solo, con Lingo che ti accompagna.
- **Importa Traduzione** ed **Esporta Traduzione** sono sempre visibili nella barra laterale, sotto Traduzione Automatica.
- **Solo le righe con problemi**: dopo Controlla traduzioni basta un clic su **Segnalate**. Le righe corrette spariscono dall'elenco.
- **Stringhe diverse** te lo dice quando non c'è nulla da mostrare.

## Versione 2.0.0 · 23 dicembre 2026

- **Lingo ha un aspetto nuovo**: più grande, in stile 3D, e quando cammina lo vedi di lato.
- **Schermata di avvio** che controlla la cartella dei mod (si può spegnere nelle Opzioni).
- **Informativa sulla privacy** nel menu Aiuto.
- **Meno falsi allarmi** degli antivirus.

## Versione 1.9.2 · 22 dicembre 2026

- Avviando Ollama dal programma non si aprono più finestre nere in più.

## Versione 1.9.1 · 22 dicembre 2026

- **Aggiornamento automatico corretto**: nelle versioni 1.8.0 e 1.9.0 non finiva mai. Da quelle versioni aggiorna una volta a mano: estrai il nuovo zip sopra la cartella del programma.

## Versione 1.9.0 · 22 dicembre 2026

- **Importa dati** ed **Esporta dati** (menu File): porti dizionari, regole, glossario e scelte da un'altra installazione, anche dal programma originale. Non si cancella nulla e prima viene fatta una copia di sicurezza.

## Versione 1.8.0 · 22 dicembre 2026

La prima versione pubblica di Lingo.

- **Nuovi motori di traduzione**: MyMemory, Claude, altri servizi IA e Ollama, che lavora sul tuo computer.
- **Memoria di traduzione, glossario e controllo della qualità**.
- **Codici del gioco protetti**: il programma avvisa se una traduzione ne perde uno.
- **Scansione della cartella dei mod** per vedere cosa c'è da tradurre.
- **Aggiornamenti firmati** e protezione dai file rovinati.
