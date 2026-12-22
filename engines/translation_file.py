# -*- coding: utf-8 -*-
"""File di traduzione dell'interfaccia (prefs/interface/*.xml): lettura, scrittura e controlli.

english.xml e' l'elenco di riferimento: contiene tutte le frasi del programma (il testo inglese e' anche la chiave).
Una traduzione e' lo stesso elenco con il testo tradotto accanto a ogni frase. Per aggiungere una lingua basta un nuovo
file in prefs/interface; l'editor del programma lo crea e lo tiene aggiornato.
"""

import glob
import os
import re
import unicodedata
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from utils.constants import APP_VERSION, PROJECT_REPO

INTERFACE_DIR = os.path.join('.', 'prefs', 'interface')
MASTER_FILE = 'english.xml'
CODE_RE = re.compile(r'^[a-z]{2,3}_[A-Z]{2}$')
_PLACEHOLDER = re.compile(r'\{[^{}]*\}')


@dataclass
class Meta:
    code: str = ''
    name: str = ''
    authors: str = ''


@dataclass
class Row:
    context: str
    source: str
    translation: str = ''


def interface_dir() -> str:
    return INTERFACE_DIR


def read_file(path: str) -> Tuple[Meta, List[Row]]:
    """Legge un file di traduzione. Solleva ValueError se non e' un file valido del programma."""
    try:
        root = ElementTree.parse(path).getroot()
    except (ElementTree.ParseError, OSError) as e:
        raise ValueError(str(e))
    if root.tag != 'ts' or not root.get('language') or not root.get('name'):
        raise ValueError('not a translation file')
    meta = Meta(root.get('language'), root.get('name'), root.get('authors') or '')
    rows = []
    for context in root.findall('context'):
        for s in context.findall('string'):
            source, translation = s.find('source'), s.find('translation')
            if source is not None and source.text is not None:
                rows.append(Row(context.get('name') or '', source.text,
                                (translation.text or '') if translation is not None else ''))
    return meta, rows


def master_rows() -> List[Row]:
    """Tutte le frasi del programma, senza traduzione."""
    _meta, rows = read_file(os.path.join(INTERFACE_DIR, MASTER_FILE))
    return [Row(r.context, r.source) for r in rows]


def fill_from(master: List[Row], existing: List[Row]) -> List[Row]:
    """Le frasi di riferimento con, accanto, le traduzioni che c'erano gia' (le frasi non piu' usate cadono)."""
    known: Dict[Tuple[str, str], str] = {(r.context, r.source): r.translation for r in existing}
    return [Row(r.context, r.source, known.get((r.context, r.source), '')) for r in master]


def load(path: str) -> Tuple[Meta, List[Row]]:
    """Una traduzione allineata all'elenco di riferimento: le frasi nuove restano da tradurre."""
    meta, rows = read_file(path)
    return meta, fill_from(master_rows(), rows)


def new_language(meta: Meta) -> Tuple[Meta, List[Row]]:
    return meta, master_rows()


def write_file(path: str, meta: Meta, rows: List[Row]) -> None:
    root = ElementTree.Element('ts', {'language': meta.code, 'name': meta.name, 'version': APP_VERSION,
                                      'authors': meta.authors or ''})
    contexts: Dict[str, ElementTree.Element] = {}
    for r in rows:
        ctx = contexts.get(r.context)
        if ctx is None:
            ctx = contexts[r.context] = ElementTree.SubElement(root, 'context', {'name': r.context})
        s = ElementTree.SubElement(ctx, 'string')
        ElementTree.SubElement(s, 'source').text = r.source
        t = ElementTree.SubElement(s, 'translation')
        if r.translation.strip():
            t.text = r.translation
    ElementTree.indent(root, space='  ')
    text = ElementTree.tostring(root, encoding='unicode').replace(' />', '/>')
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n' + text + '\n')
    os.replace(tmp, path)                      # mai un file a meta' se il salvataggio si interrompe


def count(rows: List[Row]) -> Tuple[int, int]:
    """(frasi tradotte, frasi totali)."""
    return sum(1 for r in rows if r.translation.strip()), len(rows)


def placeholders(text: str) -> List[str]:
    return sorted(_PLACEHOLDER.findall(text or ''))


def has_problem(row: Row) -> bool:
    """True se la traduzione c'e' ma ha segnaposto {} diversi dall'originale (si romperebbe il testo a video)."""
    return bool(row.translation.strip()) and placeholders(row.source) != placeholders(row.translation)


def valid_code(code: str) -> bool:
    return bool(CODE_RE.match(code or ''))


def file_name_for(name: str, code: str) -> str:
    """Nome del file per una lingua: la parte inglese tra parentesi ('Espanol (Spanish)' -> spanish.xml), altrimenti il nome."""
    inner = re.search(r'\(([^)]+)\)', name or '')
    base = inner.group(1) if inner else (name or code)
    base = unicodedata.normalize('NFKD', base).encode('ascii', 'ignore').decode()
    base = re.sub(r'[^a-z0-9]+', '_', base.lower()).strip('_')
    return (base or code.lower()) + '.xml'


def find_by_code(code: str) -> Optional[str]:
    for path in sorted(glob.glob(os.path.join(INTERFACE_DIR, '*.xml'))):
        try:
            meta, _ = read_file(path)
        except ValueError:
            continue
        if meta.code == code:
            return path
    return None


def path_for(meta: Meta) -> str:
    """Dove salvare la lingua: il suo file se esiste gia', altrimenti uno nuovo (senza coprire altre lingue)."""
    existing = find_by_code(meta.code)
    if existing:
        return existing
    path = os.path.join(INTERFACE_DIR, file_name_for(meta.name, meta.code))
    n = 2
    while os.path.exists(path):
        path = os.path.join(INTERFACE_DIR, file_name_for(meta.name, meta.code)[:-4] + f'_{n}.xml')
        n += 1
    return path


# --- invio al progetto ------------------------------------------------------------------------------------------------

def upload_url() -> str:
    """Pagina GitHub del progetto dove si carica il file: GitHub propone la modifica da solo (Pull Request)."""
    return f'https://github.com/{PROJECT_REPO}/upload/main/prefs/interface'


def suggested_title(meta: Meta) -> str:
    return f'Translation: {meta.name} ({meta.code})'


# --- manutenzione dell'elenco di riferimento ---------------------------------------------------------------------------

def missing_in_master() -> List[Row]:
    """Frasi presenti in qualche traduzione ma non in english.xml (che deve avere sempre tutte le frasi)."""
    master_path = os.path.join(INTERFACE_DIR, MASTER_FILE)
    _meta, master = read_file(master_path)
    have = {(r.context, r.source) for r in master}
    extra = []
    for path in sorted(glob.glob(os.path.join(INTERFACE_DIR, '*.xml'))):
        if os.path.basename(path) == MASTER_FILE:
            continue
        try:
            _m, rows = read_file(path)
        except ValueError:
            continue
        for r in rows:
            if (r.context, r.source) not in have:
                have.add((r.context, r.source))
                extra.append(Row(r.context, r.source))
    return extra


def sync_master() -> int:
    """Aggiunge a english.xml le frasi che mancano. Restituisce quante ne ha aggiunte."""
    extra = missing_in_master()
    if not extra:
        return 0
    master_path = os.path.join(INTERFACE_DIR, MASTER_FILE)
    meta, master = read_file(master_path)
    order: List[str] = []
    for r in master + extra:
        if r.context not in order:
            order.append(r.context)
    merged = sorted(master + extra, key=lambda r: order.index(r.context))        # ordine stabile dentro ogni contesto
    write_file(master_path, meta, merged)
    return len(extra)
