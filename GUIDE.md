# User guide – Lingo - Sims 4 Translator

This guide is in the repository (`GUIDE.md`) and inside the program (menu **Help > User guide...**, or
the **Help** button at the bottom of the sidebar: guide, reports, updates, news and credits in one page).

## 1. First start

1. **Options > Options...**, *General* tab: choose the **Source** language (usually `ENG_US`) and the **Destination**
   language (yours). Check the destination: it is preset from your Windows language.
2. *Dictionaries* tab: set the **Game path** (for example `C:\Program Files (x86)\Steam\steamapps\common\The Sims 4`).
   Press **Update the pack list from the game** to add installed packs the program does not know yet, then
   **Build dictionaries**: the program reads the official game translations and uses them as suggestions.
3. You can translate for free with dictionaries, **MyMemory** or **Ollama** on your PC (see chapter 9). Google may
   block access from some networks; if so, use another engine.

## 2. Translating a mod

The sidebar on the left holds the everyday commands: open, save, translate, check, scan mods, glossary and (at the
bottom) options, update and support. Hover an icon to read its name. The first button widens the sidebar and shows
the labels. The top menu bar is hidden at start: use **Menu > Menu bar** to show it. Right below **Batch
translate** you always find **Import translation** and **Export translation** (the same commands as in the File menu;
Export lets you pick the format). They are active when a file is open.

**Focus view** (F6): one sentence at a time, with **Skip** and confirm-and-next (Ctrl+Enter).

1. **File > Load file...** and pick the mod's `.package` (**Add file...** opens another next to it).
2. The colour of a row shows its status: not translated, work in progress, validated, translated automatically.
3. **Translate from dictionaries** fills the rows that already have a translation in your dictionaries.
4. **Batch translate...** sends rows to an engine (Google, MyMemory, DeepL, AI). Rows with problems (for example
   damaged placeholders) always stay to be reviewed.
5. Double-click a row to edit it by hand.
6. **File > Save** writes the translation into the package. The program then **reopens the file and checks it**.

**Finalize package** creates the package ready for the game (with a backup first, if that option is on).

## 3. Scanning your Mods folder

**File > Scan mods folder...** lists the mods that still have text to translate. Files are only read, never changed.
Each file is shown as **Not translated**, **Incomplete** or **To update**. Translations kept in a separate file (for
example `1_Name_POR_BR.package`) are recognised by their content. Double-click a file to open it. **Mark as
translated** hides a file you consider finished until the file changes. "Already translated" is an estimate.

## 4. Exporting only what is missing

**File > Export translation**: choose STBL, XML, XML (Deaderpool), JSON or Sims 4 Studio binary, then **Only
untranslated strings**. Translate the texts without changing the IDs and bring them back with **Import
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

Copy `regole_modello.yaml`, name the copy `regole.yaml` and fill it in (the explanations are inside). It is used when
`lingua_destinazione` matches the language you translate into. Updates never overwrite it.

## 7. Other options

- **Interface language and theme** (*General* tab): applied after a restart.
- **Translate the interface...**: fix a language or add a new one. **Send to the project...** saves the file and opens
  the project page on GitHub, where you drop it to propose your translation (a pull request). A free GitHub account is
  needed; the program sends nothing by itself.
- **Updates**: once a day at startup the program looks for a new release. **Nothing is downloaded or installed without
  your yes.** The download must match its checksum and carry the author's **signature**, otherwise it is refused.
  Your settings, dictionaries, glossary and rules are never touched. You can turn the check off.
- **Lingo, the assistant robot**: click it for quick actions; drag it anywhere. **Ask Lingo...** answers using Ollama
  on your PC, so nothing leaves your computer. Small models can be wrong: this guide counts.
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
| Ollama (local) | free | *Options > AI engines*: suggests a model for your graphics card and downloads it after you confirm. |
| LM Studio (local) | free | OpenAI-compatible service at `http://localhost:1234/v1`, empty key. |
| DeepL, DeepSeek, OpenRouter, Claude | paid | Optional. |

API keys are typed in *Options > AI engines* and kept in the **Windows Credential Manager**, never in plain text.

## 10. Where the files are

- `dictionary\` (`*.dct`): your translation memory.
- `glossario_utente.yaml`, `regole.yaml`: your terms and rules.
- `prefs\config.xml`: your settings (do not share it).
- `logs\sims4translator.log`: the log.
