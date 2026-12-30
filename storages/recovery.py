# -*- coding: utf-8 -*-
"""Copia di recupero: ogni riga cambiata si scrive subito in un file, che si cancella quando il programma si chiude bene.

Se il programma si interrompe, all'avvio dopo si puo' riprendere da li'. Il file cresce una riga alla volta (JSON), quindi
non rallenta nemmeno con i mod enormi; se si spezza a meta' si perde solo l'ultima riga.
"""

import glob
import json
import os
import threading
import time
from collections import namedtuple
from datetime import datetime
from typing import Dict, List

from PySide6.QtCore import QLockFile

from singletons.state import app_state
from utils.app_log import log

FOLDER = './recupero'
KEEP_DAYS = 14               # una copia rifiutata si tiene da parte per questi giorni

Row = namedtuple('Row', 'instance group id source translate translate_old flag comment')


def _row(item) -> list:
    rid = item.resource_original
    return [rid.instance, rid.group, item.id, item.source, item.translate, item.translate_old, item.flag, item.comment]


def row_key(item) -> tuple:
    rid = item.resource_original
    return rid.instance, rid.group, item.id, item.source


class Recovery:

    def __init__(self):
        self.__lock = threading.RLock()
        self.__file = None
        self.__guard = None          # finche' e' preso, il file e' di un programma aperto
        self.__path = ''
        self.__known = {}            # chiave del mod -> percorso, gia' scritti in questo file
        self.__off = False

    def __open(self) -> None:
        os.makedirs(FOLDER, exist_ok=True)
        self.__path = os.path.join(FOLDER, f'{datetime.now():%Y%m%d_%H%M%S}_{os.getpid()}_{time.monotonic_ns()}.jsonl')
        self.__guard = QLockFile(self.__path + '.lock')
        self.__guard.setStaleLockTime(0)
        self.__guard.tryLock(0)
        self.__file = open(self.__path, 'a', encoding='utf-8', newline='\n')

    def __write(self, lines: list) -> None:
        self.__file.write(''.join(json.dumps(line, ensure_ascii=False) + '\n' for line in lines))
        self.__file.flush()

    def record(self, items: list) -> None:
        """Le righe come sono adesso. Un problema qui non deve mai fermare il lavoro."""
        with self.__lock:
            if self.__off:
                return
            try:
                lines = []
                for item in items:
                    package = app_state.packages_storage.find(item.package)
                    path = getattr(package, 'path', None)
                    if not path:
                        continue
                    if item.package not in self.__known:
                        self.__known[item.package] = path
                        lines.append({'file': os.path.abspath(path), 'key': item.package})
                    lines.append({'key': item.package, 'row': _row(item)})
                if lines:
                    if self.__file is None:
                        self.__open()
                    self.__write(lines)
            except Exception as e:
                self.__off = True
                log.warning('Copia di recupero non disponibile: %s', e)

    def forget(self, key: str) -> None:
        """Il mod e' stato salvato, o chiuso dall'utente: le sue righe non servono piu'."""
        with self.__lock:
            if self.__known.pop(key, None) and self.__file is not None and not self.__off:
                try:
                    self.__write([{'forget': key}])
                except OSError as e:
                    log.warning('Copia di recupero: %s', e)

    def finish(self) -> None:
        """Chiusura normale: l'utente ha salvato o ha scelto di non farlo."""
        with self.__lock:
            self.__off = True
            self.__drop()

    def __drop(self) -> None:
        if self.__file is not None:
            self.__file.close()
            _remove(self.__path)
            self.__guard.unlock()
        self.__file = self.__guard = None
        self.__known = {}

    def restart(self) -> None:
        """Solo per i test: come un programma appena aperto."""
        with self.__lock:
            self.__drop()
            self.__off = False


class Orphan:
    """La copia lasciata da un programma che non si e' chiuso bene."""

    def __init__(self, path: str, guard: QLockFile, files: Dict[str, List[Row]]):
        self.path, self.guard, self.files = path, guard, files

    def set_aside(self) -> None:
        """Non si cancella: resta da parte per KEEP_DAYS giorni."""
        try:
            os.replace(self.path, self.path + '.old')
            os.utime(self.path + '.old')
        except OSError as e:
            log.warning('Copia di recupero: %s', e)
        self.guard.unlock()

    def delete(self) -> None:
        _remove(self.path)
        self.guard.unlock()


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def read(path: str) -> Dict[str, List[Row]]:
    """{percorso del mod: righe}: di ogni riga conta l'ultima versione. Le righe spezzate si saltano."""
    names, rows = {}, {}
    with open(path, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            try:
                data = json.loads(line)
                if 'forget' in data:
                    rows.pop(data['forget'], None)
                elif 'file' in data:
                    names[data['key']] = str(data['file'])
                else:
                    row = Row(*data['row'])
                    if isinstance(row.translate, str) and isinstance(row.flag, int):
                        rows.setdefault(data['key'], {})[tuple(row[:4])] = row
            except (ValueError, KeyError, TypeError):
                continue
    return {names[key]: list(found.values()) for key, found in rows.items() if key in names and found}


def orphans() -> List[Orphan]:
    """Le copie da proporre all'avvio. Quelle di un altro Lingo ancora aperto non si toccano."""
    found = []
    for path in glob.glob(os.path.join(FOLDER, '*.jsonl.old')):
        try:
            if time.time() - os.path.getmtime(path) > KEEP_DAYS * 86400:
                os.remove(path)
        except OSError:
            pass
    for path in sorted(glob.glob(os.path.join(FOLDER, '*.jsonl'))):
        guard = QLockFile(path + '.lock')
        guard.setStaleLockTime(0)
        if not guard.tryLock(0):
            continue
        try:
            files = read(path)
        except OSError as e:
            log.warning('Copia di recupero illeggibile: %s', e)
            guard.unlock()
            continue
        orphan = Orphan(path, guard, files)
        if files:
            found.append(orphan)
        else:
            orphan.delete()
    return found


recovery = Recovery()
