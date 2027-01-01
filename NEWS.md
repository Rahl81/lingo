## Version 2.0.10 · 1 January 2027

- **New: translating mod scripts** (.ts4script): their texts show up in the same table. I write a translated copy and the original stays untouched.
- **Which files do I need to translate?** (File menu): choose the files of a mod and I tell you in plain words which ones you need.
- **The Mods folder scan also looks at scripts**: it shows, mod by mod, the sentences found only in the .ts4script file, without repeating those already in the package.
- **One single Save**: it writes the package translation and the script copy together. If the script still needs saving I warn you, and show a short guide on what to do.
- **Italian gender tags only for people**: things agree with their noun ("letto rumoroso"). If the engine gets it wrong I ask again and, if it stays, I flag the row.
- **Community glossaries**: in the Glossary you can download other players' terms for your language and choose which ones to keep. You can also share yours: only the ones you tick, and you attach the file on GitHub yourself.
- **English words left behind** (Italian): if a common word stays in English inside a translated sentence, I ask for the row again and, if it stays, I flag it.
- **Fewer yellow rows with Ollama**: when it copies the English text instead of translating, I ask for those rows again one at a time.
- **Put it in the game**: a new button writes the translation into the mod. I always keep a copy of the original first, then tell you what to do in the game.
- **Easier for new users**: the left bar starts wide, with a name next to each icon.
- **Words in curly brackets**: English pronouns such as `{M1.He}{F1.She}` are now translated by AI engines. If one is left, I flag the row. Sentences written entirely inside the brackets are translated.
- **If Google does not answer**: I ask whether to try MyMemory for the rows left. Your chosen engine does not change.
- **Glossary**: each of your terms now remembers its language (new *Language* column). Your older terms still apply to all languages.
- **Italian "Sim"**: the English plural "Sims" becomes "Sim" (not in "The Sims" or "Sims 4").
- **Retry with the glossary**: if the answer is the English sentence repeated, I keep the good translation I had.

## Version 2.0.9 · 31 December 2026

- **Open with Lingo**: right-click a `.package` or `.stbl` file to open it in Lingo. Double-click still opens your usual program. Turn it on in the installer or in Options. With the default Windows 11 menu it is under *Show more options*. If Lingo is already open, the file goes to that window.
- **Holiday backgrounds**: at Christmas, New Year, Carnival, Valentine's Day, Easter, in summer and at Halloween Lingo's room changes by itself, then yours comes back. You can turn it off in Options, or pick those backgrounds any time.
- **Holiday hats**: at New Year the assistants wear a party hat, at Christmas a Santa hat.

## Version 2.0.8 · 31 December 2026

- **Lingo in the installer**: the setup file now has a welcome screen and shows Lingo at every step. The program works as in 2.0.7.

## Version 2.0.7 · 31 December 2026

- **First start**: Lingo also asks for your Mods folder and translation engine (you can skip both). While translating you see which engine is working, and if Google or MyMemory do not answer you know within seconds.
- **Rows left in English** (with at least two words) are no longer validated on their own.
- **New update window**: when a version is out, at startup you see yours, the new one, its size and what is new. It is downloaded only if you ask. You can tell it not to show at startup: the *Update* button stays coloured.
- **Installer**: if you like, install Lingo as a normal program, with a desktop shortcut, and uninstall it from Windows, choosing whether to keep your dictionaries.
- **Safety copy**: choose a folder in Options and, when you close, Lingo saves dictionaries, glossary and rules there (the last 5 copies are kept).
- **Search finds everything**: it looks in the original and in the translation together. Next to the box you read where it is searching, and you can limit it to one column or to the ID.
- **No more double articles before names**: AI models, especially small ones in Ollama, sometimes wrote things like `Il/La {0.String}` or added words such as `simName`. Now the instructions forbid it, and Lingo asks again when it finds invented words. If they stay, the row is marked to review.
- **DeepSeek with the chat**: Lingo prepares the file and the rules, opens the website, then imports the translated file and checks every row. The button is below *Batch translate*.
- **Your first mod in 3 steps**: at the first start Lingo walks you from one button to the next. You can skip it, and find it again in *Help*.
- **New sidebar buttons**: *Close*, red and easy to see, and *AI review*.
- **Import translation**: a file with rows not translated yet no longer empties those rows.
- **Text in brackets with Ollama**: no more "invalid JSON" error, and Lingo removes doubled brackets and dashes, "$" or asterisks added by the model.
- **Undo and Redo**: two arrows at the top (Ctrl+Z and Ctrl+Y), up to 50 steps, also after translating many rows. They do not roll back a saved file: after undoing, save again.
- **"Sim" stays "Sim"**: Lingo fixes `un{M0.Sim}{F0.Sima}` and reports "Sima", "Sime", "Simi" and added asterisks, also when they come from a dictionary.
- **A more useful log**: for every row not translated or to review it writes the file, row number, ID and reason (never the text).

## Version 2.0.6 · 30 December 2026

- **Update my translations**: when a mod gets a new version, Lingo keeps the lines that are still good, reuses your dictionaries and translates only the new ones. You see everything before saving. The button is in the scan window.
- **Mods folder check**: it finds double, old or orphaned translations, often the reason why the game shows English text. Nothing is deleted: if you want, it moves the files to a backup folder, and you can put them back. From there you can open and translate a mod at once, and the window stays open while you work.
- **Internal codes are no longer translated**: names such as `posturalpost_moduletwo_sub` or `File_Name.package` do not count as lines to do and are not sent to the engine, not even when you translate from scratch. Mods that contain only those disappear from the list. Translations you already have stay.
- **Ignore this mod**: it no longer appears in the lists, not even when it changes. You can always bring it back.
- **Select all**: a box at the top of the lists ticks or clears everything at once.
- **Gender codes always in pairs**: if the engine writes `{M0.x}` and forgets `{F0.y}`, Lingo asks again, and tells you if the row is still wrong. For Italian it completes the safe endings by itself. The problem is also shown when you open the row.
- **A new assistant, Lingo Androide**: a female android who walks, waves, talks and points. Click Lingo, then *Choose your assistant*.
- **Bigger assistants, in proportion to the room**: they grow with the window, and you choose their *Size* in their menu. The room gets a little wider when there is space, so that gestures are never cut off.
- **Your work is safe**: if the program or the computer stops suddenly, Lingo offers to recover the rows you had not saved the next time you open it.
- **Safer saving**: if something goes wrong while saving, the dictionary and the mod stay as they were. The previous version of each dictionary is kept too. The same goes for your settings.
- **Finalizing more than once** the same mod now works, and the copy of the original is never overwritten.
- **A real spending limit**: with a paid AI service Lingo tells you the estimated cost first, and stops before going over the limit you chose. It also warns you if the fallback engine is paid and its price is unknown.
- **DeepSeek**: Lingo uses the new model, deepseek-flash. If you had the old one, deepseek-chat, it changes by itself.
- **A star on GitHub**: the Help window shows how to leave one, with pictures. It is free. Now and then Lingo mentions it too, instead of the coffee.
- **Exiting or opening another file** always asks whether you want to save.

## Version 2.0.5 · 29 December 2026

- **Languages first**: on the first start Lingo asks which language the program should use and which one you want to translate into. If you are updating you see it once, with your languages already selected.
- **Choose your assistant**: besides the usual Lingo there is Lingo 3D, who waves, thinks, sits and stretches. Click Lingo, then *Choose your assistant*.
- **Lingo's room is realistic**: six new backgrounds, including Christmas with a lit tree. Right-click the room to choose.
- **Lingo comes and goes**: when he walks around the window his room stays open, and he returns there on his own.
- **Add to the rules** and **Add to the glossary**: the translation is always filled in, even when it is the same as the original.
- **Better German with AI**: game terms and examples suggested by a German user.
- **Closing fixed**: Lingo closes properly even while it is checking for updates or scanning your mods.

## Version 2.0.4 · 29 December 2026

- **MyMemory**: no more "similar" sentences from its archive, with codes or words that do not belong. Invented codes are removed with every engine.
- **AI review**: a proposal that does not match its row is discarded and asked again on its own. Ollama works in small groups.
- **AI in every language**: the instructions no longer contain Italian examples when you translate into another language. The reason for each fix is in the language of the program.

## Version 2.0.3 · 29 December 2026

- **Lingo has a room of his own**, to the right of the table: he stays there until you take him out. Choose the background in **Options > General** (library, classroom, study at night, garden, simple) or add your own picture.
- **Add to the rules** and **Add to the glossary** with a right click on one or more rows: they work at once, with every engine.
- **The glossary is in charge**: if the engine ignores it, the program makes it try again with the right term.
- **Codes are safe**: `{0.String}`, `§` and `&` stay as in the original, in every language. No more ALL CAPS translations when the original is not.
- **To validate**: rows that already have a translation in the file are no longer shown as "Not translated".

## Version 2.0.2 · 29 December 2026

- **Ollama no longer looks frozen**: you see the rows arrive one by one, with the elapsed time, and you can stop at once and keep the rows already done.
- **Ollama is called Ollama** in the engine lists too, and **Use this model** lights up only if the model is really on your PC.
- **Default rules for every language of the game**: informal tone, correct capital letters, no invented hyphens. Your own rules are added and win.
- **Mistakes in the rules or in the glossary**: the program tells you the line. A button creates or opens your rules.
- **Complete interface in all 12 languages**. The new texts are translated with AI and not yet checked by native speakers: corrections are welcome.
- **Export**: next to each choice you see how many rows will go into the file, and the binary format in a single file no longer loses rows.

## Version 2.0.1 · 23 December 2026

- **New Help page**: guide, reports, updates and news in one place, with Lingo showing you around.
- **Import translation** and **Export translation** are always visible in the sidebar, below Batch translate.
- **Only the rows with problems**: after Check translations, one click on **Flagged** is enough. Corrected rows leave the list.
- **Different strings** tells you when there is nothing to show.

## Version 2.0.0 · 23 December 2026

- **Lingo has a new look**: bigger, 3D-style, and seen from the side while walking.
- **Startup screen** that checks your mods folder (can be turned off in Options).
- **Privacy notice** in the Help menu.
- **Fewer false alarms** from antivirus programs.

## Version 1.9.2 · 22 December 2026

- Starting Ollama from the program no longer opens extra command windows.

## Version 1.9.1 · 22 December 2026

- **Automatic update fixed**: in versions 1.8.0 and 1.9.0 it never finished. From those versions update by hand once: extract the new zip over the program folder.

## Version 1.9.0 · 22 December 2026

- **Import data** and **Export data** (File menu): bring dictionaries, rules, glossary and choices from another installation, also from the original program. Nothing is deleted, and a safety copy is made first.

## Version 1.8.0 · 22 December 2026

The first public version of Lingo.

- **New translation engines**: MyMemory, Claude, other AI services and Ollama, which works on your computer.
- **Translation memory, glossary and quality check**.
- **Protected game codes**: the program warns you if a translation loses one.
- **Scan of the mods folder** to see what needs translating.
- **Signed updates** and protection against damaged files.
