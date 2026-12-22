# -*- coding: utf-8 -*-

"""Controlli prima di scrivere un file: il gioco è aperto? il file è bloccato da qualcuno?"""

import os
import subprocess
import sys
from typing import Callable, Optional
from utils import winpaths

GAME_PROCESSES = ('ts4_x64.exe', 'ts4_dx9_x64.exe', 'ts4.exe')


def _tasklist() -> str:
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    out = subprocess.run([winpaths.system32('tasklist'), '/FO', 'CSV', '/NH'], capture_output=True, text=True, timeout=10,
                         creationflags=flags)
    return out.stdout or ''


def game_running(lister: Optional[Callable[[], str]] = None) -> bool:
    """The Sims 4 è in esecuzione? Solo su Windows; se non si riesce a controllare, risponde di no."""
    if sys.platform != 'win32' and lister is None:
        return False
    try:
        listing = (lister or _tasklist)().lower()
    except Exception:
        return False
    return any(f'"{name}"' in listing for name in GAME_PROCESSES)


def file_locked(path: str) -> bool:
    """Il file esiste ma non si può aprire in scrittura (di solito perché lo tiene aperto il gioco)."""
    if not path or not os.path.isfile(path):
        return False
    try:
        with open(path, 'r+b'):
            return False
    except PermissionError:
        return True
    except OSError:
        return False
