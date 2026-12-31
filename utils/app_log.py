# -*- coding: utf-8 -*-

"""Registro (log) del programma: cosa è stato fatto e cosa è andato storto, in un file che l'utente può esportare.

Cosa NON finisce mai nel registro: chiavi API, testi delle stringhe, nome utente di Windows (i percorsi sotto la
cartella personale diventano "~"). Si scrivono nomi di file, numeri e messaggi di errore.
"""

import logging
import os
import platform
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import List

from utils.constants import APP_NAME

LOG_DIR = './logs'
LOG_FILE = 'sims4translator.log'

log = logging.getLogger('s4t')
log.addHandler(logging.NullHandler())      # senza setup() (per esempio nei test) non scrive e non stampa nulla
log.setLevel(logging.INFO)

_setup_done = False


class _Anonymize(logging.Filter):
    """Toglie dal messaggio il percorso della cartella personale e il nome utente."""

    def __init__(self) -> None:
        super().__init__()
        home = str(Path.home())
        self._names = sorted({home, home.replace('\\', '/'), home.replace('/', '\\')}, key=len, reverse=True)
        self._user = os.path.basename(home)

    def clean(self, text: str) -> str:
        for name in self._names:
            if name:
                text = text.replace(name, '~')
        if len(self._user) >= 3:
            text = text.replace(self._user, '<utente>')
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self.clean(record.getMessage())
        record.args = ()
        if record.exc_info:                      # anche il testo dell'errore
            record.exc_text = self.clean(logging.Formatter().formatException(record.exc_info))
            record.exc_info = None
        return True


def row_problem(item, what: str, reason) -> None:
    """Scrive quale riga ha avuto un problema, in modo da poterla ritrovare: mai il testo del mod."""
    log.warning('%s: file %s, riga %s, ID %s, tabella %s: %s', what, item.package, item.idx, item.id_hex,
                item.instance_hex, reason)


def log_path() -> str:
    return os.path.join(LOG_DIR, LOG_FILE)


def setup(version: str = '') -> None:
    """Attiva il registro su file (una volta sola) e registra l'avvio."""
    global _setup_done
    if _setup_done:
        return
    _setup_done = True
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        handler = RotatingFileHandler(log_path(), maxBytes=1_000_000, backupCount=3, encoding='utf-8')
    except OSError:
        return              # cartella non scrivibile: il programma funziona lo stesso, senza registro
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)-7s %(message)s', '%Y-%m-%d %H:%M:%S'))
    handler.addFilter(_Anonymize())
    log.addHandler(handler)

    def _hook(exc_type, exc, tb):
        log.error('Errore non gestito', exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook
    if hasattr(threading, 'excepthook'):
        threading.excepthook = lambda a: log.error('Errore non gestito in un thread', exc_info=(a.exc_type, a.exc_value, a.exc_traceback))

    log.info('=== Avvio %s %s ===', APP_NAME, version)
    log.info('Sistema: %s, Python %s%s', platform.platform(), platform.python_version(),
             ' (exe)' if getattr(sys, 'frozen', False) else '')


def files() -> List[str]:
    """File del registro, dal più vecchio al più nuovo."""
    base = log_path()
    found = [f'{base}.{i}' for i in range(3, 0, -1) if os.path.isfile(f'{base}.{i}')]
    if os.path.isfile(base):
        found.append(base)
    return found


def export(destination: str) -> int:
    """Scrive in `destination` tutto il registro (con una breve intestazione). Restituisce le righe scritte."""
    lines = 0
    with open(destination, 'w', encoding='utf-8') as out:
        out.write(f'# Registro di {APP_NAME}\n'
                  '# Nessuna chiave API, nessun testo di mod, percorsi personali anonimizzati.\n\n')
        for name in files():
            with open(name, encoding='utf-8', errors='replace') as src:
                for line in src:
                    out.write(line)
                    lines += 1
    return lines
