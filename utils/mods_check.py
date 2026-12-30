# -*- coding: utf-8 -*-
"""Controllo della cartella Mods: traduzioni doppie, rimaste da mod che non ci sono piu' o indietro rispetto al mod.

Legge soltanto. Le uniche funzioni che cambiano qualcosa sono move_away() e put_back(), chiamate su scelta dell'utente:
spostano i file in una cartella di copia fuori da Mods, non cancellano mai.
"""

import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

from packer.dbpf import DbpfPackage
from packer.stbl import Stbl
from utils import mod_scan as ms
from utils.app_log import log
from utils.functions import text_to_stbl
from utils.translation_update import Tables, modified, same

DOUBLE = 'double'          # tutte le sue righe sono anche in un file piu' recente
OVERLAP = 'overlap'        # una parte delle sue tabelle e' anche in un altro file
ORPHAN = 'orphan'          # nessun mod della cartella ha questi testi
BEHIND = 'behind'          # righe che mancano rispetto al mod, o ancora in originale

COPY_FOLDER = 'Lingo - traduzioni spostate'
LIST_NAME = 'elenco.json'
MIN_ENGLISH = 5
READERS = 8
GROUP = 100


@dataclass
class Finding:
    kind: str
    path: str
    others: Tuple[str, ...] = ()      # file con cui si sovrappone, o i mod rimasti piu' avanti
    rows: int = 0                     # righe in comune (doppioni) o righe del file (rimaste)
    different: int = 0                # righe in comune con un testo diverso
    missing: int = 0
    obsolete: int = 0
    english: int = 0
    movable: bool = True              # False: il file contiene anche il mod, non solo la traduzione


@dataclass
class TranslationFile:
    path: str
    tables: Tables = field(default_factory=dict)
    only_text: bool = True


def read_translation(path: str, dest: str) -> TranslationFile:
    found = TranslationFile(path)
    with DbpfPackage.read(path) as package:
        for rid in package.search():
            if rid.language == dest:
                rows = Stbl(rid=rid, value=package[rid].content).strings
                found.tables.setdefault(rid.base_instance, {}).update({sid: t for sid, t in rows.items() if t})
            else:
                found.only_text = False
    found.tables = {b: rows for b, rows in found.tables.items() if rows}
    return found


_seen: Dict[Tuple[str, str], tuple] = {}


def table_ids(path: str, dest: str) -> FrozenSet[int]:
    """Le tabelle di testo che un file contiene in una lingua diversa da quella di destinazione (si legge solo l'indice)."""
    info = os.stat(path)
    key, stamp = (path, dest), (info.st_mtime_ns, info.st_size)
    if _seen.get(key, (None,))[0] != stamp:                # un file non cambiato non si riapre: il controllo si rifa' spesso
        with DbpfPackage.read(path) as package:
            _seen[key] = stamp, frozenset(rid.base_instance for rid in package.search_stbl() if rid.language != dest)
    return _seen[key][1]


def check(results: List[ms.ScanResult], source: str, dest: str, patterns: Iterable[str] = (),
          progress: Optional[Callable[[int, int, str], None]] = None,
          cancelled: Optional[Callable[[], bool]] = None, own=None) -> Tuple[List[Finding], List[str]]:
    """(cose trovate, file vuoti o che non si leggono), dall'elenco della scansione. Con `own` (OwnDictionaries) non si
    contano le righe che l'utente ha scelto di lasciare uguali all'originale."""
    if source == dest:
        source = 'ENG_US'
    broken: List[str] = []
    files: List[TranslationFile] = []
    paths = ms.translation_paths(results, dest, patterns)
    for path in paths:
        try:
            found = read_translation(path, dest)
            if not found.tables:
                raise ValueError('nessuna riga nella lingua di destinazione')
            files.append(found)
        except Exception as e:
            log.warning('Controllo cartella: %s non si legge (%s)', os.path.basename(path), e)
            broken.append(path)
    wanted = {base for f in files for base in f.tables}
    if not wanted:
        return [], broken

    owners: Dict[int, List[str]] = {}
    known = set(paths)
    mods = [r.path for r in results if r.status != ms.NO_TEXT and r.path not in known]
    mods += [f.path for f in files if not f.only_text]

    def look(path: str):
        try:
            return table_ids(path, dest) & wanted, None
        except Exception as e:
            return set(), e

    # quasi tutto il tempo se ne va ad aprire i file: piu' insieme, a gruppi, cosi' Ferma risponde subito
    with ThreadPoolExecutor(READERS) as readers:
        for start in range(0, len(mods), GROUP):
            if cancelled and cancelled():
                return [], broken
            group = mods[start:start + GROUP]
            for path, (bases, error) in zip(group, readers.map(look, group)):
                for base in bases:
                    owners.setdefault(base, []).append(path)
                if error:
                    log.warning('Controllo cartella: %s non si legge (%s)', os.path.basename(path), error)
                    broken.append(path)
            if progress:
                progress(start + len(group), len(mods), group[-1])

    newest = lambda f: (modified(f.path), f.path)
    holders: Dict[int, List[TranslationFile]] = {}
    for f in sorted(files, key=newest, reverse=True):
        for base in f.tables:
            holders.setdefault(base, []).append(f)

    originals: Dict[str, Tables] = {}

    def original(path: str) -> Tables:
        if path not in originals:
            try:
                tables = ms.read_tables(path)
            except Exception:
                tables = {}
            originals[path] = tables.get(source) or next((t for lang, t in tables.items() if lang != dest), {})
        return originals[path]

    ignored = {r.path for r in results if r.note == ms.IGNORED}
    findings: List[Finding] = []
    for f in sorted(files, key=lambda x: x.path.lower()):
        findings += _doubles(f, holders, newest)
        if any(x.kind == DOUBLE for x in findings if x.path == f.path):
            continue                                   # e' di troppo: inutile dire anche che cosa gli manca
        if not any(base in owners for base in f.tables):
            findings.append(Finding(ORPHAN, f.path, rows=sum(map(len, f.tables.values())), movable=f.only_text))
            continue
        behind = _behind(f, owners, original, own, ignored)
        if behind:
            findings.append(behind)
    return findings, broken


def _doubles(f: TranslationFile, holders, newest) -> List[Finding]:
    shared: Dict[str, List[int]] = {}
    covered = True
    newer: List[str] = []
    for base, rows in f.tables.items():
        others = [o for o in holders[base] if o is not f]
        ahead = [o for o in others if newest(o) > newest(f)]
        if not any(set(rows) <= set(o.tables[base]) for o in ahead):
            covered = False
        newer += [o.path for o in ahead]
        for o in others:
            count = shared.setdefault(o.path, [0, 0])
            for sid, text in rows.items():
                there = o.tables[base].get(sid)
                if there is not None:
                    count[0] += 1
                    count[1] += text_to_stbl(there) != text_to_stbl(text)
    shared = {path: n for path, n in shared.items() if n[0]}
    if not shared:
        return []
    if covered:
        names = tuple(p for p in dict.fromkeys(newer) if p in shared)
        return [Finding(DOUBLE, f.path, names, sum(map(len, f.tables.values())), max(shared[p][1] for p in names),
                        movable=f.only_text)]
    # la coppia si dice una volta sola, sul file piu' vecchio; se l'altro e' gia' un doppione lo dice lui
    names = tuple(p for p in shared if p in newer)
    if not names:
        return []
    return [Finding(OVERLAP, f.path, names, sum(shared[p][0] for p in names), sum(shared[p][1] for p in names),
                    movable=f.only_text)]


def _behind(f: TranslationFile, owners: Dict[int, List[str]], original: Callable[[str], Tables],
            own=None, ignored=frozenset()) -> Optional[Finding]:
    missing = obsolete = english = 0
    mods: Dict[str, int] = {}                           # mod -> righe da fare
    for base, rows in f.tables.items():
        if base not in owners:
            obsolete += len(rows)
            continue
        path = max(owners[base], key=modified)
        if path in ignored:
            continue
        source = {sid: t for sid, t in original(path).get(base, {}).items() if t}
        if not source:
            continue
        lost = [sid for sid, text in source.items() if sid not in rows and ms.has_letters(text)
                and not ms.stays(text, path)]
        left = [sid for sid in rows if sid not in source]
        equal = [sid for sid, text in source.items() if sid in rows and text_to_stbl(rows[sid]) == text_to_stbl(text)
                 and ms.has_letters(text) and not ms.stays(text, path)]
        if own and (lost or equal):
            mine = own.rows(path, [f.path], source)
            chosen = {sid for sid, (old, text) in mine.items() if same(old, text) and same(old, source[sid])}
            lost, equal = [s for s in lost if s not in chosen], [s for s in equal if s not in chosen]
        missing, obsolete, english = missing + len(lost), obsolete + len(left), english + len(equal)
        if lost or equal:
            mods[path] = mods.get(path, 0) + len(lost) + len(equal)
    # poche righe uguali all'originale sono quasi sempre nomi, e le sole righe di troppo non fanno danni
    if not missing and (english < MIN_ENGLISH or english * 20 < sum(map(len, f.tables.values()))):
        return None
    return Finding(BEHIND, f.path, tuple(sorted(mods, key=lambda p: -mods[p])), sum(map(len, f.tables.values())),
                   missing=missing, obsolete=obsolete, english=english, movable=f.only_text)


# --- spostare, mai cancellare ---------------------------------------------------------------------------------------

def copies_folder(folder: str) -> str:
    """Dove vanno i file spostati: accanto a Mods, mai dentro (il gioco legge anche le sottocartelle)."""
    folder = os.path.abspath(folder)
    top = folder
    part = folder
    while os.path.dirname(part) != part:
        if os.path.basename(part).lower() == 'mods':
            top = part
        part = os.path.dirname(part)
    return os.path.join(os.path.dirname(top), COPY_FOLDER)


def _write_list(where: str, moved: List[List[str]]) -> None:
    with open(os.path.join(where, LIST_NAME), 'w', encoding='utf-8') as fp:
        json.dump(moved, fp, ensure_ascii=False, indent=1)


def move_away(paths: Iterable[str], folder: str) -> Tuple[str, List[str], List[Tuple[str, str]]]:
    """Sposta i file in una cartella con la data. Restituisce (cartella, spostati, [(file, perche' no)])."""
    root = copies_folder(folder)
    where = os.path.join(root, f'{datetime.now():%Y-%m-%d_%H%M%S}')
    number = 1
    while os.path.exists(where + (f'_{number}' if number > 1 else '')):
        number += 1
    where += f'_{number}' if number > 1 else ''
    os.makedirs(where)
    moved, failed = [], []
    for path in paths:
        try:
            relative = os.path.relpath(path, folder)
            if relative.startswith('..') or os.path.isabs(relative):
                relative = os.path.basename(path)
            target = os.path.join(where, relative)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            _write_list(where, moved + [[relative, os.path.abspath(path)]])       # prima l'elenco: si sa sempre da dove viene
            shutil.move(path, target)
            moved.append([relative, os.path.abspath(path)])
        except OSError as e:
            failed.append((path, str(e)))
    _write_list(where, moved)
    return where, [m[1] for m in moved], failed


def last_move(folder: str) -> str:
    """L'ultima cartella di file spostati che si puo' ancora rimettere a posto; '' se non ce n'e'."""
    root = copies_folder(folder)
    try:
        names = sorted(os.listdir(root), reverse=True)
    except OSError:
        return ''
    return next((os.path.join(root, n) for n in names if _moved(os.path.join(root, n))), '')


def _moved(where: str) -> List[Tuple[str, str]]:
    try:
        with open(os.path.join(where, LIST_NAME), encoding='utf-8') as fp:
            rows = [(str(a), str(b)) for a, b in json.load(fp)]
    except (OSError, ValueError, TypeError):
        return []
    return [(a, b) for a, b in rows if os.path.isfile(os.path.join(where, a))]


def put_back(where: str, folder: str) -> Tuple[List[str], List[Tuple[str, str]]]:
    """Rimette i file dov'erano. Se al loro posto ora c'e' un altro file non lo tocca. (rimessi, [(file, perche' no)])"""
    back, failed = [], []
    inside = os.path.normcase(os.path.abspath(where))
    for relative, target in _moved(where):
        source = os.path.abspath(os.path.join(where, relative))
        # l'elenco e' un file qualsiasi: si accettano solo percorsi dentro le due cartelle
        if not os.path.normcase(source).startswith(inside + os.sep) or \
                not os.path.normcase(target).startswith(os.path.normcase(os.path.abspath(folder)) + os.sep):
            failed.append((target, ''))
            continue
        if os.path.exists(target):
            failed.append((target, 'exists'))
            continue
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.move(source, target)
            back.append(target)
        except OSError as e:
            failed.append((target, str(e)))
    return back, failed
