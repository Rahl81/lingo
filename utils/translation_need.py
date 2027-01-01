# -*- coding: utf-8 -*-
"""«Quali file devo tradurre?»: confronta i testi dei file di un mod (package principale, file di testi separato,
script) e dice quali bastano. Legge soltanto.

Le copie della stessa tabella nelle altre lingue non contano: si guarda la lingua originale."""

import os
from typing import List, NamedTuple

from packer.dbpf import DbpfPackage
from packer.stbl import Stbl
from singletons.config import config
from ts4script import read_script
from utils.functions import text_to_stbl

MAX_FILES = 60
EXTENSIONS = ('.package', '.ts4script')


class Extra(NamedTuple):
    path: str
    count: int                    # testi che nessun file scelto prima di lui contiene


class Script(NamedTuple):
    path: str
    copies: int                   # già nelle tabelle di testo
    only: List[str]               # frasi che stanno solo nello script
    doubtful: List[str]           # solo nello script, forse tecniche


class Report(NamedTuple):
    needed: List[Extra]
    covered: List[str]
    scripts: List[Script]
    different: int                # stesso codice, testo diverso
    unreadable: List[str]
    total: int
    translations: List[str]       # file già nella lingua di destinazione


def _norm(text: str) -> str:
    return text_to_stbl(text).replace('\\n', ' ').strip()


def texts_of(path: str, source: str, dest: str = '') -> set:
    """{(id, testo)} nella lingua originale; se una tabella non ce l'ha, nella prima lingua che ha.
    None se il file è già una traduzione: ha solo tabelle nella lingua di destinazione."""
    tables = {}
    with DbpfPackage.read(path) as package:
        for rid in package.search_stbl():
            strings = Stbl(rid=rid, value=package[rid].content).strings
            tables.setdefault((rid.group & 0x0FFFFFFF, rid.base_instance), {})[rid.language or ''] = strings
    if tables and all(set(languages) == {dest} for languages in tables.values()):
        return None
    result = set()
    for languages in tables.values():
        strings = languages.get(source) or languages[sorted(languages)[0]]
        result.update((sid, _norm(text)) for sid, text in strings.items() if text.strip())
    return result


def _is_separate(path: str) -> bool:
    name = os.path.basename(path).lower()
    return 'template' in name or 'translation' in name


def analyze(files: List[str]) -> Report:
    source = config.value('translation', 'source')
    dest = config.value('translation', 'destination')
    packages, translations, unreadable, script_paths = {}, [], [], []
    for path in files:
        if path.lower().endswith('.ts4script'):
            script_paths.append(path)
        elif path.lower().endswith('.package'):
            try:
                with open(path, 'rb') as fp:
                    if fp.read(4) != b'DBPF':
                        raise ValueError('non è un package')
                texts = texts_of(path, source, dest)
            except Exception:                  # un file rovinato non ferma il controllo degli altri
                unreadable.append(path)
                continue
            if texts is None:
                translations.append(path)
            elif texts:
                packages[path] = texts

    # Pochi file che coprono tutto: a parità, quello fatto apposta per la traduzione
    left = set().union(*packages.values()) if packages else set()
    total, needed = len(left), []
    waiting = sorted(packages, key=lambda p: (not _is_separate(p), len(os.path.basename(p)), p))
    while left:
        best = max(waiting, key=lambda p: len(packages[p] & left))
        needed.append(Extra(best, len(packages[best] & left)))
        left -= packages[best]
        waiting.remove(best)

    everything = set().union(*packages.values()) if packages else set()
    sids = [sid for sid, _text in everything]
    different = len(sids) - len(set(sids))
    known = {text for _sid, text in everything}

    scripts = []
    for path in script_paths:
        try:
            entries = read_script(path).entries
        except Exception:
            unreadable.append(path)
            continue
        copies, only, doubtful = 0, [], []
        for entry in entries:
            if _norm(entry.text) in known:
                copies += 1
            else:
                (only if entry.status == 'sure' else doubtful).append(entry.text)
        scripts.append(Script(path, copies, only, doubtful))
    return Report(needed, [p for p in waiting], scripts, different, unreadable, total, translations)


def files_in(folder: str) -> List[str]:
    found = []
    for root, _dirs, names in os.walk(folder):
        found.extend(os.path.join(root, n) for n in sorted(names) if n.lower().endswith(EXTENSIONS))
        if len(found) > MAX_FILES:
            break
    return found[:MAX_FILES + 1]
