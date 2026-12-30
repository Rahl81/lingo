# -*- coding: utf-8 -*-
"""Scritture che non rovinano mai il file di prima: si scrive accanto, e solo a lavoro finito si sostituisce."""

import os
import shutil
import time
from contextlib import contextmanager


@contextmanager
def replacing(path: str):
    """`with replacing(path) as tmp:` si scrive in `tmp`; se qualcosa va storto `path` resta com'era."""
    path = os.path.realpath(path)
    tmp = path + '.tmp'
    try:
        yield tmp
        fd = os.open(tmp, os.O_RDWR | getattr(os, 'O_BINARY', 0))
        try:
            os.fsync(fd)                        # sul disco davvero, prima di togliere il file di prima
        finally:
            os.close(fd)
        _replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _replace(tmp: str, path: str) -> None:
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:                 # l'antivirus puo' tenere aperto un file appena scritto per qualche istante
            if attempt == 4:
                raise
            time.sleep(0.1)


def keep_backup(path: str) -> str:
    """Copia di sicurezza prima di riscrivere `path`. La prima (.backup) e' l'originale e non si tocca piu';
    le volte dopo si aggiorna .previous.backup, cioe' il file com'era subito prima."""
    first = path + '.backup'
    target = path + '.previous.backup' if os.path.exists(first) else first
    with replacing(target) as tmp:
        shutil.copy2(path, tmp)
    return target
