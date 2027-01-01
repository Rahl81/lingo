# -*- coding: utf-8 -*-

"""«Metti nel gioco»: la traduzione si scrive dentro il mod, con una copia dell'originale, e alla fine Lingo dice
che cosa fare nel gioco."""

import os

from PySide6.QtWidgets import QMessageBox

from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from utils import mod_scan
from utils.constants import FLAG_PROGRESS, FLAG_UNVALIDATED
from utils.safe_write import keep_backup


def _t(text: str) -> str:
    return interface.text('PutInGame', text)


def package():
    """Il mod da riscrivere: quello scelto, o l'unico aperto. None se non è un .package o se sono più d'uno."""
    from windows import script_glue           # qui: script_glue usa inside_mods di questo modulo
    chosen = script_glue.main_package()
    return chosen if chosen is not None and chosen.is_package else None


def inside_mods(path: str) -> bool:
    """Il gioco legge solo i mod dentro la sua cartella Mods (o quella scelta nella scansione)."""
    folders = [f for f in (mod_scan.default_mods_folder(), config.value('scan', 'folder')) if f]
    if not folders:
        return True                                 # non si sa dov'è: meglio non allarmare
    path = os.path.normcase(os.path.abspath(path))
    return any(path.startswith(os.path.join(os.path.normcase(os.path.abspath(f)), '')) for f in folders)


def question(name: str, missing: int, doubtful: int) -> str:
    text = _t('I will write the translation into the mod "{}". First I keep a copy of the original next to it, '
              'in the file "{}".').format(name, name + '.backup')
    if missing or doubtful:
        text += '\n\n' + _t('Note: {} sentences are still not translated and {} are to be reviewed.').format(missing, doubtful)
    return text


def next_steps(path: str) -> str:
    text = _t('Done! The translation is in the mod. Now in the game:\n\n'
              '1. If The Sims 4 is open, close it and start it again.\n'
              '2. In Game Options > Other, turn on "Enable Custom Content and Mods" (and "Script Mods Allowed" if the mod '
              'also has a .ts4script file), then restart the game.\n'
              '3. Check that the game is set to the language you translated into, and try the mod.')
    if not inside_mods(path):
        folder = mod_scan.default_mods_folder() or config.value('scan', 'folder')
        text += '\n\n' + _t('Careful: this file is not in the game\'s Mods folder, so the game does not see it. '
                            'Move it here: {}').format(folder)
    return text


def ask(parent, text: str) -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, _t('Put it in the game'), text, parent=parent)
    yes = box.addButton(_t('Put it in the game'), QMessageBox.ButtonRole.AcceptRole)
    box.addButton(_t('Cancel'), QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


def tell(parent, text: str) -> None:
    QMessageBox.information(parent, _t('Put it in the game'), text)


def run(window) -> None:
    from windows import script_glue
    storage = app_state.packages_storage
    if storage.scripts and all(p.is_script for p in storage.packages):
        script_glue.save_all(window)
        return
    mod = package()
    if mod is None:
        tell(window, _t('Open one mod (a .package file) at a time to put it in the game.'))
        return
    rows = app_state.packages_storage.items(key=mod.key)
    missing = sum(1 for i in rows if i.flag == FLAG_UNVALIDATED)
    doubtful = sum(1 for i in rows if i.flag == FLAG_PROGRESS)
    path = os.path.join(mod.directory, mod.name + '.package')
    if not ask(window, question(mod.fullname, missing, doubtful)):
        return

    def write():
        if not config.value('save', 'backup'):       # qui la copia si fa sempre, anche se l'opzione è spenta
            keep_backup(path)
        mod.finalize()

    if window.guarded_write(path, write):
        tell(window, next_steps(path))
        if script_glue.worth_saving():
            script_glue.save(window, script_glue.worth_saving())
