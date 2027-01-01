# User guide – Lingo - Sims 4 Translator

This guide is in the repository (`GUIDE.md`) and inside the program (menu **Help > User guide...**, or
the **Help** button at the bottom of the sidebar: guide, reports, updates, news and credits in one page).

## 1. First start

1. The first time, Lingo asks first for the language of the program, then the one to translate **from** (usually English) and the one
   to translate **into**. Change them any time in **Options > Options...**, *General* tab (**Source** and **Destination**).
2. *Dictionaries* tab: set the **Game path** (for example `C:\Program Files (x86)\Steam\steamapps\common\The Sims 4`).
   Press **Update the pack list from the game** to add installed packs the program does not know yet, then
   **Build dictionaries**: the program reads the official game translations and uses them as suggestions.
3. You can translate for free with dictionaries, **MyMemory** or **Ollama** on your PC (see chapter 9). Google may
   block access from some networks; if so, use another engine.

## 2. Translating a mod

The first time, Lingo walks you through **Your first mod in 3 steps**: open, translate, save. You find it again in **Help**.

The sidebar on the left holds the everyday commands: open, save, translate, check, scan mods, glossary and (at the
bottom) options, update and support. Hover an icon to read its name. The first button widens the sidebar and shows
the labels. The top menu bar is hidden at start: use **Menu > Menu bar** to show it. Right below **Batch
translate** you always find **Import translation** and **Export translation** (the same commands as in the File menu;
Export lets you pick the format). They are active when a file is open.

**Focus view** (F6): one sentence at a time, with **Skip** and confirm-and-next (Ctrl+Enter).

1. **File > Load file...** and pick the mod's `.package` (**Add file...** opens another next to it).
2. The label on the right shows the status: not translated (same as the original), to validate (a translation is already
   there, but you have not checked it yet), partial, validated.
3. **Translate from dictionaries** fills the rows that already have a translation in your dictionaries.
4. **Batch translate...** sends rows to an engine (Google, MyMemory, DeepL, AI). Rows with problems (for example
   damaged placeholders) always stay to be reviewed.
   **With the DeepSeek chat** (below *Batch translate*): Lingo prepares the file in `chat\`, copies the rules and opens the website.
   In the chat press Ctrl+V, drag the file in and send; then download the translated file and press **Import the translated file...**.
   You need a DeepSeek account. If the chat stops halfway, import what you have, then prepare only the missing rows again.
5. **Search**: the box at the top looks in the original and in the translation together; next to it you can limit it to one column
   or to the ID. Double-click a row to edit it by hand.
6. **File > Save** writes the translation into the package. The program then **reopens the file and checks it**.

**Finalize package** creates the package ready for the game (with a backup first, if that option is on).

## 3. Scanning your Mods folder

**File > Scan mods folder...** lists the mods that still have text to translate. Files are only read, never changed.
Each file is shown as **Not translated**, **Incomplete** or **To update**. Translations kept in a separate file (for
example `1_Name_POR_BR.package`) are recognised by their content. Double-click a file to open it. **Mark as
translated** hides a file you consider finished until the file changes. "Already translated" is an estimate.

**Update my translations...** is for mods that got a new version: Lingo keeps the lines that are still good, takes the
ones it knows from your dictionaries and translates only the rest. Nothing is written until you confirm the summary, and
the mods themselves are never changed: only the translation files, each with a copy next to it.

**Check the Mods folder...** looks for the most common reason why the game shows English text: translations that are
doubled, left without their mod, or behind it. It is only a report. You can tick files and move them to a backup folder
next to Mods, and put them back later. Nothing is deleted. For a translation to update, **Open and translate** (or a
double-click) opens the mod with the translation you already have, and **Update my translations...** works on the ticked
or selected rows and writes in the translation file you already have, which is best for merged files. The window stays
open while you work and refreshes after each save.

**Ignore this mod** (in all three windows) hides a mod for good, even when it changes. To bring it back use **Remove the
mark** in the scan window, or **Ignored mods** in the check window. In lists with tick boxes, the box at the top of the
column selects or deselects everything.

**Internal codes** of a mod, such as `posturalpost_moduletwo_sub` or `File_Name.package`, are not sentences: they are not
counted and not translated. If you already translated one, your translation stays. They stay as they are even when
you translate from scratch. To translate one anyway, open the row and type the text yourself.

## 4. Exporting only what is missing

**File > Export translation**: choose STBL, XML, XML (Deaderpool), JSON or Sims 4 Studio binary, then **Only
untranslated strings**. Next to each choice you see **how many rows** will go into the file. Translate the texts without changing the IDs and bring them back with **Import
translation...**.

## 5. If something goes wrong: the log

The program writes `logs\sims4translator.log`. It contains no API keys, no mod texts and not your user name. Use
**Export the log...** in the Help menu to attach it to a report.

## 6. Quality checks

- **Check translations**: fixes what is certain and highlights cells with problems. Hover a cell to read why.
  To see **only the flagged rows** press **Show only the flagged rows** in the final message, or the **Flagged** button
  (yellow triangle, with the number) above the table. A corrected row leaves the list; **Show all rows** brings
  everything back.
- **Different strings** (the button next to it) shows the rows whose original has changed since your dictionary (for
  example after a mod update) or whose imported translation differs from yours. If there are none, the program says so.
- **Options > Glossary...**: your fixed terms (file `glossario_utente.yaml`), given to AI engines and to the check.
- **Dictionary inconsistencies...**: the same text translated in different ways; pick the right one.
- **AI review...**: an AI engine proposes corrections; you accept or reject each row.

Codes such as `{0.SimFirstName}`, `{M0.he}{F0.she}`, `{0}` and `<b>` must stay as they are. The program protects
them and warns you if one is lost or changed.

### Your own translation rules

Select one or more rows, right click, **Add to the rules...** (the whole text will always be translated like that) or
**Add to the glossary...** (the term also counts inside sentences). They work at once, with every engine; the added
rules are listed in **Options > AI engines > Rules I added...**.

Every language of the game already has **default rules** for the AI engines (tone, capital letters, compound words,
gender). To add your own, use **Options > AI engines > Translation rules > Create my rules**: it creates `regole.yaml`
and opens it (the explanations are inside). Your rules are added to the default ones and win. They are used when
`lingua_destinazione` matches the language you translate into. If the file has a mistake, the program tells you the line.
Updates never overwrite it.

## 7. Other options

- **Interface language and theme** (*General* tab): applied after a restart.
- **Translate the interface...**: fix a language or add a new one. **Send to the project...** saves the file and opens
  the project page on GitHub, where you drop it to propose your translation (a pull request). A free GitHub account is
  needed; the program sends nothing by itself.
- **Updates**: once a day at startup the program looks for a new release. **Nothing is downloaded or installed without
  your yes.** The download must match its checksum and carry the author's **signature**, otherwise it is refused.
  Your settings, dictionaries, glossary and rules are never touched. You can turn the check off.
- **Lingo, the assistant robot**: he stands in his room, to the right of the table (background: right click on the room,
  or **Options > General**). Drag him out to let him walk around: the room stays, and he goes back there whenever he likes. Click him for quick actions. **Ask Lingo...** answers using Ollama
  on your PC, so nothing leaves your computer. Small models can be wrong: this guide counts.
- **Choose another assistant**: click Lingo, then **Choose your assistant...** (or **Options > General**). The usual Lingo is
  always there; the others are downloaded or added from a `.zip` file, and can be deleted. The packages hold only images. With these assistants the menu also has **Size**:
  small, large or very large.
- **Support Lingo**: the program is free. Lingo may remind you now and then that you can offer a coffee; you can turn
  the reminder off in Options.

### Import and export your data

**File > Import data...** takes dictionaries, rules, glossary, chosen translations and marks from another
installation folder (also the original program) or from a .zip made with **Export data...**. Entries are added,
nothing is deleted; on duplicates yours is kept unless you tick the box. A safety copy goes to `backup_import\`.
Settings are imported only if you tick them; API keys never. Restart the program afterwards.

## 8. The game does not show the translation

1. Custom content and mods must be enabled in the game options (game updates often turn them off).
2. The game language must be the one you translated into.
3. The file must be in `Documents\Electronic Arts\The Sims 4\Mods`, at most 5 folders deep (script mods: 1).
4. Two packages with the same table in the same language: only one is used.
5. With the game closed, delete `localthumbcache.package` and the `cache` folder.
6. If the mod was updated after you translated it, translate the new file.

## 9. Translation engines

| Engine | Cost | Notes |
|---|---|---|
| Dictionaries (`.dct`) | free | Always used first (translation memory). |
| MyMemory | free | Daily limit. |
| Google | free | May answer 429 (blocked) from some networks. |
| Ollama (local) | free | *Options > AI engines*: suggests a model for your graphics card and downloads it after you confirm; **Use this model** lights up when the model is on your PC. The first time the model has to load into memory, which can take a few minutes; then rows arrive in small groups and **Stop translate** stops at once, keeping the rows already done. |
| LM Studio (local) | free | OpenAI-compatible service at `http://localhost:1234/v1`, empty key. |
| DeepL, DeepSeek, OpenRouter, Claude | paid | Optional. |

API keys are typed in *Options > AI engines* and kept in the **Windows Credential Manager**, never in plain text. With a paid AI service
Lingo tells you the estimated cost first, and stops before going over the **spending limit** set there. If it does not know the
price of the model it says so, and you can enter it (DeepL charges by the character: the limit does not apply).

## 10. Where the files are

- `dictionary\` (`*.dct`): your translation memory.
- `glossario_utente.yaml`, `regole.yaml`: your terms and rules.
- `prefs\config.xml`: your settings (do not share it).
- `logs\sims4translator.log`: the log.
- `recupero\`: the copy of the rows not saved yet. If Lingo closes suddenly, it offers to recover them at the next start.
- `dictionary\name.dct.bak`: the dictionary as it was before the last save.

## Community glossaries

In the **Glossary** window:

- **Download community terms...** gets the ones for your language. **New** ones are already ticked; for **Different** ones yours stays unless you choose the other. **Remove downloaded terms** removes them all.
- **Share my terms...**: tick only the ones you want to give, save the file and attach it on GitHub (free account needed; it is public there). They enter the common glossary only after a check.
