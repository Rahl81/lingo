# -*- coding: utf-8 -*-
"""Aggiorna le mie traduzioni: per i mod cambiati dice, riga per riga, che cosa si riusa e che cosa e' davvero nuovo.

Qui si legge e si prepara il piano; l'unica funzione che scrive e' write_rows(), chiamata dopo la conferma dell'utente.
Un mod e' "mio" se c'e' il suo dizionario, o se un file di traduzione contiene le sue tabelle: gli altri non si toccano.
I mod non si modificano mai: si scrive solo nei file di traduzione.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from packer.dbpf import DbpfPackage
from packer.resource import ResourceID
from packer.stbl import Stbl
from utils import mod_scan as ms
from utils.app_log import log
from utils.functions import text_to_stbl
from utils.safe_write import keep_backup, replacing

KEEP = 'keep'            # gia' tradotta: non si tocca
COPY = 'copy'            # uguale all'originale: numeri, nomi, o righe che l'utente ha lasciato cosi'
KNOWN = 'known'          # presa dai dizionari
NEW = 'new'              # mai tradotta
CHANGED = 'changed'      # l'autore ha cambiato il testo: la traduzione di prima non vale piu'

MIN_NAME = 6             # sotto, un nome senza numeri non dice piu' di quale mod si tratta

Key = Tuple[int, int]                    # (istanza senza lingua, id della riga)
Tables = Dict[int, Dict[int, str]]       # istanza senza lingua -> {id: testo}


@dataclass
class RowPlan:
    kind: str
    source: str
    text: str
    old_source: str = ''         # l'originale di prima, se l'autore l'ha cambiato
    old_text: str = ''           # e la sua traduzione
    review: bool = False         # da controllare: piu' traduzioni note, o segnalata dal motore
    done: bool = True            # False finche' manca la traduzione


@dataclass
class ModPlan:
    path: str
    rows: Dict[Key, RowPlan] = field(default_factory=dict)
    resources: Dict[int, ResourceID] = field(default_factory=dict)
    holders: Dict[str, Tables] = field(default_factory=dict)      # file di traduzione che hanno gia' tabelle di questo mod

    def count(self, *kinds) -> int:
        return sum(1 for r in self.rows.values() if r.kind in kinds)

    @property
    def open_texts(self) -> List[str]:
        return list(dict.fromkeys(r.source for r in self.rows.values() if not r.done))

    def for_dictionary(self) -> Dict[int, Tuple[str, str]]:
        """{id: (originale, traduzione)}. Una riga cambiata e non ancora tradotta tiene l'originale di prima: cosi' la
        volta dopo si riconosce ancora come cambiata."""
        rows = {sid: (r.source, r.text) for (_b, sid), r in self.rows.items() if r.done}
        rows.update({sid: (r.old_source, r.old_text) for (_b, sid), r in self.rows.items() if not r.done and r.old_source})
        return rows

    @property
    def needed(self) -> bool:
        return self.count(KNOWN, NEW, CHANGED) > 0


def same(a: str, b: str) -> bool:
    return text_to_stbl(a) == text_to_stbl(b)


def same_words(a: str, b: str) -> bool:
    """Cambiano solo maiuscole, spazi o punteggiatura: la traduzione di prima va ancora bene.
    Il punto di domanda e i segni accanto ai numeri contano: "5" e "-5" non sono la stessa cosa."""
    core = lambda text: [part if part.startswith('{') else re.sub(r'(?<!\d)[^\w?]+(?!\d)', '', part.lower())
                         for part in re.split(r'(\{[^{}]*\})', text_to_stbl(text).replace('\\n', ' '))]
    return core(a) == core(b)


def loose_name(name: str) -> str:
    """Il nome senza numeri e simboli: 'Mod_1_39' e 'Mod v1.40b' sono due versioni dello stesso mod."""
    name = re.sub(r'v?\d+[a-z]?(?![a-z])', '', name.lower())
    return re.sub(r'[\W_]+', '', name)


def modified(path: str) -> float:
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def read_holders(files: Iterable[str], dest: str) -> Dict[str, Tables]:
    found = {}
    for path in files:
        try:
            tables = ms.read_tables(path, dest).get(dest)
        except Exception as e:
            log.warning('File di traduzione illeggibile, lo salto: %s (%s)', os.path.basename(path), e)
            continue
        if tables:
            found[path] = tables
    return found


class OwnDictionaries:
    """I dizionari dell'utente: quali mod ne hanno uno, e che cosa c'era scritto."""

    def __init__(self, storage, dest: str, patterns: Iterable[str] = ()):
        self.storage, self.dest, self.patterns = storage, dest, list(patterns)
        try:
            names = [os.path.splitext(n)[0] for n in os.listdir(storage.directory) if n.lower().endswith('.dct')]
        except OSError:
            names = []
        self.names = {n.lower() for n in names}
        self.loose = {k for k in map(loose_name, names) if len(k) >= MIN_NAME}

    def maybe(self, path: str) -> bool:
        name = os.path.splitext(os.path.basename(path))[0].lower()
        return name in self.names or loose_name(name) in self.loose

    def rows(self, path: str, holders: List[str], sids: Iterable[int]) -> Dict[int, Tuple[str, str]]:
        """{id: (originale di allora, traduzione)}: dal dizionario col nome del mod o del suo file di traduzione, o da
        quello della versione prima (altro nome, ma almeno meta' delle stesse righe)."""
        sids = set(sids)
        names = [os.path.splitext(os.path.basename(path))[0]]
        for h in holders:
            names += [ms.translation_key(h, self.dest, self.patterns), os.path.splitext(os.path.basename(h))[0]]
        for name in dict.fromkeys(n.lower() for n in names):
            if name in self.names:
                found = {v[0]: (v[1], v[2]) for v in self.storage.rows_of(name) if v[0] in sids and v[1]}
                if found:
                    return found
        counts: Dict[str, int] = {}
        for sid in sids:
            for name in {v[0] for v in self.storage.search(sid=sid)}:
                counts[name] = counts.get(name, 0) + 1
        best = max(counts, key=counts.get, default=None)
        if best is None or counts[best] * 2 < len(sids):
            return {}
        return {v[0]: (v[1], v[2]) for v in self.storage.rows_of(best) if v[0] in sids and v[1]}


def make_plan(path: str, source: str, dest: str, holders: Dict[str, Tables], own: OwnDictionaries,
              lookup: Callable[[List[str]], object]) -> Optional[ModPlan]:
    """`lookup(testi)` cerca le traduzioni note (memory.lookup)."""
    plan = ModPlan(path)
    tables: Dict[str, Tables] = {}
    with DbpfPackage.read(path) as package:
        for rid in package.search_stbl():
            if rid.language:
                strings = Stbl(rid=rid, value=package[rid].content).strings
                tables.setdefault(rid.language, {}).setdefault(rid.base_instance, {}).update(strings)
                plan.resources.setdefault(rid.base_instance, rid)
    originals = tables.get(source) or next((t for lang, t in tables.items() if lang != dest), None)
    if not originals:
        return None
    originals = {base: {sid: text_to_stbl(text) for sid, text in rows.items()} for base, rows in originals.items()}
    plan.holders = {f: t for f, t in holders.items() if f != path and any(base in t for base in originals)}
    keys = [(base, sid) for base, rows in originals.items() for sid, text in rows.items() if text]
    mine = own.rows(path, sorted(plan.holders, key=modified, reverse=True), {sid for _b, sid in keys})
    # voce con originale e traduzione uguali: quando il testo del mod e' un altro non si sa da quale originale veniva
    now: Dict[int, List[str]] = {}
    for base, sid in keys:
        now.setdefault(sid, []).append(originals[base][sid])
    mine = {sid: v for sid, v in mine.items() if not same(v[0], v[1]) or any(same(v[0], t) for t in now[sid])}
    if not mine and not plan.holders:
        return None

    present: Tables = {base: dict(rows) for base, rows in tables.get(dest, {}).items()}
    for f in sorted(plan.holders, key=modified):                   # il piu' recente vince
        for base, rows in plan.holders[f].items():
            if base in originals:
                present.setdefault(base, {}).update({sid: text for sid, text in rows.items() if text})

    common = [(b, sid) for b, sid in keys if sid in mine]
    altered = sum(1 for b, sid in common if not same(mine[sid][0], originals[b][sid]))
    # se risulta cambiato quasi tutto, il dizionario viene da un'altra lingua originale: non dice niente sui cambiamenti
    trust = len(common) < 10 or altered * 2 <= len(common)

    waiting: Dict[Key, Tuple[str, str]] = {}
    for base, sid in keys:
        text = originals[base][sid]
        here = present.get(base, {}).get(sid)
        old = mine.get(sid)
        translated = bool(here) and not same(here, text)
        if old and same(old[0], text):
            if translated:
                plan.rows[base, sid] = RowPlan(KEEP, text, here)
            elif same(old[1], text):
                plan.rows[base, sid] = RowPlan(COPY, text, text)
            else:
                plan.rows[base, sid] = RowPlan(KNOWN, text, old[1])
        elif translated and not (old and trust and same(here, old[1]) and not same_words(old[0], text)):
            plan.rows[base, sid] = RowPlan(KEEP, text, here)
        else:
            waiting[base, sid] = old if old and trust else ('', '')

    texts = list(dict.fromkeys(originals[b][s] for b, s in waiting))
    found = lookup(texts) if texts else None
    for (base, sid), (old_source, old_text) in waiting.items():
        text = originals[base][sid]
        hit = found.hits.get(text)
        if hit is not None and not same(hit, text):
            plan.rows[base, sid] = RowPlan(KNOWN, text, hit, old_source, old_text, review=text in found.ambiguous)
        elif hit is not None or not ms.has_letters(text) or ms.stays(text, path):
            plan.rows[base, sid] = RowPlan(COPY, text, text, old_source, old_text)
        else:
            plan.rows[base, sid] = RowPlan(CHANGED if old_source else NEW, text, text, old_source, old_text, done=False)
    return plan


def find_plans(results: List[ms.ScanResult], source: str, dest: str, own: OwnDictionaries, lookup,
               progress: Optional[Callable[[int, int, str], None]] = None,
               cancelled: Optional[Callable[[], bool]] = None, only: Iterable[str] = ()) -> Tuple[List[ModPlan], List[str]]:
    """(mod con una mia traduzione da aggiornare, file che non si leggono), dall'elenco della scansione."""
    if source == dest:
        source = 'ENG_US'
    holders = read_holders(ms.translation_paths(results, dest, own.patterns), dest)
    mods = [r.path for r in results if r.status in (ms.OUTDATED, ms.INCOMPLETE)
            or r.status in (ms.NOT_TRANSLATED, ms.COMPLETE) and (own.maybe(r.path) or 'altri file di traduzione' in r.note)]
    if only:                                             # scelti dall'utente: anche quelli segnati come tradotti
        only = set(only)
        mods = [r.path for r in results if r.path in only]
    plans, broken = [], []
    for i, path in enumerate(mods, 1):
        if cancelled and cancelled():
            break
        if progress:
            progress(i, len(mods), path)
        try:
            plan = make_plan(path, source, dest, holders, own, lookup)
        except Exception as e:
            log.warning('Aggiornamento traduzioni: %s non si legge (%s)', os.path.basename(path), e)
            broken.append(path)
            continue
        if plan and plan.needed:
            plans.append(plan)
    return plans, broken


def writes_for(plan: ModPlan, new_file: str) -> Dict[str, Tables]:
    """{file: righe da scrivere}. Il gioco legge una tabella intera da un file solo: dove la tabella c'e' gia' si
    aggiungono o cambiano le righe che servono, dove manca si scrive completa. Se nessun file di traduzione ha questo
    mod se ne fa uno nuovo. Le righe senza traduzione restano com'erano (o in originale, se la tabella e' nuova)."""
    tables: Dict[int, Dict[int, RowPlan]] = {}
    for (base, sid), row in plan.rows.items():
        tables.setdefault(base, {})[sid] = row
    main = max(plan.holders, key=lambda f: (sum(b in plan.holders[f] for b in tables), modified(f)), default=new_file)
    writes: Dict[str, Tables] = {}
    for base, rows in tables.items():
        having = [f for f in plan.holders if base in plan.holders[f]]
        for f in having:
            there = plan.holders[f][base]
            change = {sid: r.text for sid, r in rows.items() if r.done and (
                sid not in there or r.kind in (KNOWN, NEW, CHANGED) and not same(there[sid], r.text))}
            change.update({sid: r.text for sid, r in rows.items() if not r.done and sid not in there})
            if change:
                writes.setdefault(f, {})[base] = change
        if not having and any(r.kind in (KNOWN, NEW, CHANGED) and r.done for r in rows.values()):
            writes.setdefault(main, {})[base] = {sid: r.text for sid, r in rows.items()}
    return writes


def gather(plans: Iterable[ModPlan], new_file) -> Tuple[Dict[str, Tables], Dict[str, dict], Dict[str, set]]:
    """Tutto quello che c'e' da scrivere per questi mod: ({file: righe}, {file: risorse}, {mod: suoi file}).
    Mod diversi possono avere la stessa tabella (accade con gli oggetti di uno stesso autore): se per una tabella
    si sta gia' creando un file nuovo, si usa quello, invece di fare file di traduzione doppi."""
    targets: Dict[str, Tables] = {}
    resources: Dict[str, dict] = {}
    files: Dict[str, set] = {}
    fresh: Dict[int, str] = {}
    for plan in plans:
        files[plan.path] = set()
        for wanted, tables in writes_for(plan, new_file(plan.path)).items():
            for base, rows in tables.items():
                target = wanted
                if wanted not in plan.holders:
                    target = fresh.setdefault(base, wanted)
                there = targets.setdefault(target, {}).setdefault(base, {})
                for sid, text in rows.items():
                    if target != wanted:
                        there.setdefault(sid, text)
                    else:
                        there[sid] = text
                resources.setdefault(target, {}).setdefault(base, plan.resources[base])
                files[plan.path].add(target)
    return targets, resources, files


def write_rows(target: str, tables: Tables, resources: Dict[int, ResourceID], dest: str) -> Dict[tuple, int]:
    """Aggiunge o cambia righe in un file di traduzione, lasciando identico tutto il resto. Prima ne fa una copia.
    Restituisce {(gruppo, istanza): numero di righe} delle tabelle scritte, per la verifica."""
    expected = {}
    exists = os.path.isfile(target)
    if exists:
        keep_backup(target)
    left = dict(tables)

    def put(out, rid, strings):
        table = Stbl(rid)
        for sid, text in strings.items():
            table.add(sid, text)
        out.put(rid, table.binary)
        expected[rid.group, rid.instance] = table.count

    with replacing(target) as tmp:
        old = out = None
        try:
            out = DbpfPackage(tmp, mode='w')
            if exists:
                old = DbpfPackage(target, mode='r')
                for rid in old.search():
                    content = old[rid].content
                    if rid.language == dest and rid.base_instance in tables:
                        put(out, rid, {**Stbl(rid=rid, value=content).strings, **tables[rid.base_instance]})
                        left.pop(rid.base_instance, None)
                    elif content is None:
                        raise OSError(f'risorsa illeggibile in {os.path.basename(target)}: {rid}')
                    else:
                        out.put(rid, content)
            for base, strings in left.items():
                put(out, resources[base].convert_instance(dest), strings)
            out.commit()
            out = None
        finally:
            for package in (old, out):
                if package is not None:
                    package.close()
    return expected


class Pending:
    """Le traduzioni gia' ricevute (e pagate) ma non ancora salvate: se il programma si interrompe non si rifanno."""

    def __init__(self, folder: str, dest: str):
        self.path = os.path.join(folder, f'aggiornamento_{dest}.righe')
        self.found: Dict[str, Tuple[str, bool]] = {}
        try:
            with open(self.path, encoding='utf-8', errors='replace') as fp:
                for line in fp:
                    try:
                        source, text, review = json.loads(line)
                        self.found[str(source)] = (str(text), bool(review))
                    except (ValueError, TypeError):
                        continue
        except OSError:
            pass

    def add(self, rows: Dict[str, Tuple[str, bool]]) -> None:
        self.found.update(rows)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, 'a', encoding='utf-8', newline='\n') as fp:
                fp.write(''.join(json.dumps([s, t, r], ensure_ascii=False) + '\n' for s, (t, r) in rows.items()))
        except OSError as e:
            log.warning('Copia di recupero: %s', e)

    def forget(self, sources: Iterable[str]) -> None:
        """Salvate: non servono piu'."""
        for source in sources:
            self.found.pop(source, None)
        try:
            if self.found:
                with replacing(self.path) as tmp, open(tmp, 'w', encoding='utf-8', newline='\n') as fp:
                    fp.write(''.join(json.dumps([s, t, r], ensure_ascii=False) + '\n' for s, (t, r) in self.found.items()))
            elif os.path.isfile(self.path):
                os.remove(self.path)
        except OSError as e:
            log.warning('Copia di recupero: %s', e)
