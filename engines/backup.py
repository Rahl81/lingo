# -*- coding: utf-8 -*-

"""Copia di sicurezza automatica di dizionari, glossario, regole e impostazioni in una cartella scelta dall'utente.

E' lo stesso .zip di "Esporta dati": si ripristina con "Importa dati". Restano le ultime KEEP copie; non si cancella
nient'altro di quello che c'e' nella cartella.
"""

import glob
import os
from datetime import datetime

from engines import data_transfer as dt
from singletons.config import config
from utils.app_log import log

PREFIX = 'Lingo_backup_'
KEEP = 5
NOTE = './prefs/backup_dir.txt'          # la legge il disinstallatore, per proporre cosa fare delle copie
REQUEST = './backup_folder.txt'          # la scrive l'installatore con la cartella scelta


def folder() -> str:
    return str(config.value('save', 'backup_dir') or '')


def inside_program(path: str) -> bool:
    """Una copia dentro la cartella del programma si perderebbe insieme al programma."""
    base, path = os.path.normcase(os.path.abspath('.')), os.path.normcase(os.path.abspath(path))
    return path == base or path.startswith(base + os.sep)


def set_folder(path: str) -> bool:
    if path and inside_program(path):
        return False
    config.set_value('save', 'backup_dir', os.path.normpath(path) if path else '')
    config.save()
    try:
        if path:
            with open(NOTE, 'w', encoding='utf-8-sig') as f:
                f.write(os.path.normpath(path))
        elif os.path.exists(NOTE):
            os.remove(NOTE)
    except OSError as e:
        log.warning('Copia di sicurezza: nota non scritta (%s)', type(e).__name__)
    return True


def take_installer_choice() -> None:
    """Al primo avvio dopo l'installazione: la cartella scelta li' diventa l'impostazione."""
    try:
        with open(REQUEST, encoding='utf-8-sig') as f:
            path = f.read().strip()
        os.remove(REQUEST)
    except (OSError, ValueError):
        return
    if path and os.path.isabs(path):
        set_folder(path)


def copies(path: str) -> list:
    return sorted(glob.glob(os.path.join(glob.escape(path), PREFIX + '*.zip')))


def needed(targets: dt.Targets, path: str) -> bool:
    """Serve una copia nuova: non ce n'e' nessuna, oppure un dato e' cambiato dopo l'ultima."""
    done = copies(path)
    if not done:
        return True
    last = os.path.getmtime(done[-1])
    keys = dt._own_files(targets, dt.DATA_CATEGORIES)
    return any(os.path.getmtime(targets.path(k)) > last for k in keys)


def run(targets: dt.Targets = None) -> str:
    """Fa la copia se serve. Restituisce il file scritto, '' se non c'era niente da fare o non e' riuscita."""
    path = folder()
    if not path or inside_program(path):
        return ''
    try:
        targets = targets or dt.current_targets()
        os.makedirs(path, exist_ok=True)
        if not needed(targets, path):
            return ''
        target = os.path.join(path, f'{PREFIX}{datetime.now():%Y%m%d_%H%M%S}.zip')
        dt.export_data(targets, target, dt.CATEGORIES)
        for old in copies(path)[:-KEEP]:
            os.remove(old)
        return target
    except (OSError, ValueError) as e:                 # disco staccato, pieno...: il programma si chiude lo stesso
        log.warning('Copia di sicurezza non riuscita: %s', type(e).__name__)
        return ''
