# -*- coding: utf-8 -*-
"""Gli script dei mod nella finestra principale: proporli insieme al .package e salvarne la copia tradotta."""

import os

from PySide6.QtCore import QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox

from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from storages.recovery import recovery
from ts4script import Ts4Error
from utils.app_log import log
from utils.constants import FLAG_REPLACED, FLAG_TRANSLATED, FLAG_VALIDATED
from windows import put_in_game


READY = (FLAG_TRANSLATED, FLAG_VALIDATED, FLAG_REPLACED)


def _t(text: str) -> str:
    return interface.text('Script', text)


def main_package():
    """Il file di testi da salvare insieme agli script: quello scelto, o l'unico che non è uno script."""
    storage = app_state.packages_storage
    current = storage.current_package
    if current is not None and not current.is_script:
        return current
    others = [p for p in storage.packages if not p.is_script]
    return others[0] if len(others) == 1 else None


def translated(package) -> bool:
    """Lo script ha almeno una riga tradotta e confermata: solo così vale la pena scriverne la copia."""
    return any(i.flag in READY and i.translate != i.source
               for i in app_state.packages_storage.items(key=package.key))


def worth_saving() -> list:
    return [p for p in app_state.packages_storage.scripts if translated(p)]


def save_all(window) -> None:
    """Un solo Salva quando è aperto uno script: file di testi del mod, copie degli script e un riepilogo."""
    storage = app_state.packages_storage
    others = [p for p in storage.packages if not p.is_script]
    if not others:
        save(window, worth_saving() or storage.scripts)
    elif len(others) == 1:
        mod = others[0]
        path = os.path.join(mod.directory, mod.filename + '.package')
        if window.guarded_write(path, lambda: storage.save(path)):
            save(window, worth_saving(), path)
    else:                                   # più mod insieme: un file unico, di cui si chiede il nome
        window.save_as()


def sibling(path: str) -> str:
    """Lo script con lo stesso nome accanto al .package, o ''."""
    stem, extension = os.path.splitext(path)
    if extension.lower() != '.package':
        return ''
    script = stem + '.ts4script'
    return script if os.path.isfile(script) else ''


def ask(text: str) -> bool:
    return QMessageBox.question(QApplication.activeWindow(), _t('Mod scripts'), text,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.Yes) == QMessageBox.StandardButton.Yes


def tell(text: str) -> None:
    QMessageBox.information(QApplication.activeWindow(), _t('Mod scripts'), text)


def offer(files: list) -> None:
    """Dopo l'apertura: se accanto a un .package c'è il suo script, si propone di vederne i testi."""
    storage = app_state.packages_storage
    opened = {os.path.normcase(os.path.abspath(p.path)) for p in storage.packages}
    scripts = [s for f in files if os.path.normcase(os.path.abspath(f)) in opened for s in [sibling(f)]
               if s and os.path.normcase(os.path.abspath(s)) not in opened]
    if not scripts:
        return
    names = '\n'.join('• ' + os.path.basename(s) for s in scripts[:10])
    if ask(_t('This mod also has a script, which may contain more texts. Do you want to see them in the same table?')
           + '\n\n' + names):
        storage.load(scripts, True)


def ask_pending(text: str) -> str:
    """'yes' = crea adesso la copia, 'no' = chiudi senza, 'cancel' = resta."""
    button = QMessageBox.StandardButton
    answer = QMessageBox.question(QApplication.activeWindow(), _t('Mod scripts'), text,
                                  button.Yes | button.No | button.Cancel, button.Yes)
    return {button.Yes: 'yes', button.No: 'no'}.get(answer, 'cancel')


def confirm_pending(window) -> bool:
    """Prima di chiudere i file: avvisa se di uno script tradotto manca ancora la copia. False = non chiudere."""
    pending = [p for p in app_state.packages_storage.scripts if p.unwritten and translated(p)]
    if not pending:
        return True
    names = '\n'.join('• ' + p.fullname for p in pending[:10])
    answer = ask_pending(_t('The translated copy of these scripts has not been created yet: without it the game stays '
                            'in English. Create it now?') + '\n\n' + names)
    if answer == 'yes':
        return save(window, pending)
    return answer == 'no'


def guide_text() -> str:
    return '\n\n'.join((
        _t('A script (.ts4script) is translated like a .package, with one difference in the saving.'),
        _t('1. Translate the rows. Those marked "to be confirmed" stay in English until you check them.'),
        _t('2. Press Save once: Lingo creates the translation file of the mod and the translated copy of the script.'),
        _t('3. The copy is in Documents, in the folder "Lingo - translated scripts". With the game closed, put it in '
           'Mods in place of the original script. Keep the original outside Mods: never both.'),
        _t('4. When the creator updates the mod, open the new script and save again: your translations are kept.')))


def show_guide() -> None:
    tell(guide_text())


def first_time() -> None:
    """La guida breve, solo al primo script aperto."""
    if app_state.packages_storage.scripts and not config.value('view', 'script_guide'):
        config.set_value('view', 'script_guide', True)
        show_guide()


def folder_for(package) -> str:
    """Dove va la copia tradotta: mai accanto all'originale, che nella cartella Mods caricherebbe due script."""
    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return os.path.join(documents, _t('Lingo - translated scripts'), os.path.splitext(package.fullname)[0])


def show_folder(path: str) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def save(window, scripts: list = None, translation: str = '') -> bool:
    """Scrive le copie tradotte e mostra un solo riepilogo. Senza `scripts`: quello scelto, o tutti.
    `translation` è il file di testi appena scritto, da ricordare nel riepilogo. False se una copia non è riuscita."""
    storage = app_state.packages_storage
    current = storage.current_package
    if scripts is None:
        scripts = [current] if current is not None and current.is_script else storage.scripts
    parts, ok, folder, written_any = [], True, '', False
    if translation:
        part = _t('Translation file of the mod:') + '\n' + translation
        if not put_in_game.inside_mods(translation):
            part += '\n' + _t('It is not in the Mods folder: move it there, or the game does not see it.')
        parts.append(part)
    for package in scripts:
        target = os.path.join(folder_for(package), package.fullname)
        try:
            written, refused, waiting = storage.save_script(package, target)
        except (Ts4Error, OSError) as exc:
            log.error('Script non salvato: %s (%s)', package.fullname, exc)
            parts.append(_t('The translated script could not be written. The original was not touched.') + f'\n\n{exc}')
            ok = False
            continue
        log.info('Script tradotto salvato: %s (%d testi, %d rifiutati, %d da rivedere)', package.fullname,
                 written, len(refused), waiting)
        recovery.forget(package.key)
        app_state.dictionaries_storage.save_standalone(package.name, storage.items(key=package.key))
        package.modify(False)
        package.unwritten = False
        written_any, folder = True, os.path.dirname(target)
        text = _t('Translated copy written: {} texts. The original was not touched.').format(written)
        if refused:
            text += '\n\n' + _t('{} texts were left in English because the translation has different codes '
                                '(%s, {0}, tags).').format(len(refused))
        if waiting:
            text += '\n\n' + _t('{} rows still to be reviewed were left in English.').format(waiting)
        if 'modguard' in package.fullname.lower():
            text += '\n\n' + _t('This script is part of a protection tool (it blocks dangerous mods): it is better to '
                                'keep the original, even if it stays in English.')
        parts.append(text + '\n\n' + target)
    left = [p.fullname for p in storage.scripts if p not in scripts]
    if translation and left:
        parts.append(_t('No translated texts yet for this script, so no copy was written:') + ' ' + ', '.join(left))
    if written_any:
        parts.append(_t('To use it: close the game, and in the Mods folder replace the script of the mod with this '
                        'copy. Keep the original somewhere outside Mods: never both. At every update of the mod, '
                        'do it again. Share it only with the author\'s permission.'))
    if parts:
        tell('\n\n'.join(parts))
    if folder:
        show_folder(folder)
    return ok
