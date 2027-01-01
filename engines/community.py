# -*- coding: utf-8 -*-

"""Glossari condivisi: un file per lingua nel progetto pubblico di Lingo su GitHub (cartella glossari).

Quello che si scarica è scritto da altri e finisce anche nelle istruzioni date all'IA: si legge solo JSON, di
dimensione limitata, da un indirizzo fisso, e passano solo termini brevi, senza indirizzi, codici o a capo.
Le note restano nella finestra. Nulla si invia da solo: per condividere, l'utente allega a mano il file su GitHub.
"""

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import List, Optional, Tuple
from urllib.parse import quote

import requests

from engines import glossary
from utils.constants import APP_VERSION, PROJECT_REPO

RAW_URL = f'https://raw.githubusercontent.com/{PROJECT_REPO}/main/glossari/{{}}.json'
SHARE_URL = f'https://github.com/{PROJECT_REPO}/issues/new?template=glossary.md&title='
TEST_FOLDER = 'LINGO_GLOSSARI'          # solo per le prove: si legge da questa cartella invece che da GitHub

MAX_BYTES = 512 * 1024
MAX_TERMS = 3000
MAX_TERM = 50
MAX_NOTE = 80
MAX_WORDS = 8

OK, NOTHING, ERROR = 'ok', 'nothing', 'error'
EMPTY, LONG, SYMBOLS, LINK = 'empty', 'long', 'symbols', 'link'

_CODE = re.compile(r'^[A-Z]{3}$')
_SYMBOLS = re.compile(r'[{}<>\[\]\\`|"]')
_LINK = re.compile(r'(?i)https?:|www\.|@|\w\.(com|net|org|info|io|ru|it|de|fr|es|gg|ly|me|xyz)\b')


@dataclass(frozen=True)
class Term:
    en: str
    it: str                     # la traduzione, in qualunque lingua (stesso nome del glossario)
    note: str = ''


def _bad_text(text: str, maximum: int) -> Optional[str]:
    if len(text) > maximum:
        return LONG
    # controllo, formato (anche quelli che invertono il verso della scrittura) e separatori di riga
    if _SYMBOLS.search(text) or any(unicodedata.category(c)[0] == 'C' or unicodedata.category(c) in ('Zl', 'Zp')
                                    for c in text):
        return SYMBOLS
    return LINK if _LINK.search(text) else None


def problem_of(en: str, it: str, note: str = '') -> Optional[str]:
    """Perché un termine non può entrare in un glossario condiviso (None = va bene)."""
    if not en or not it or it.upper() == glossary.TO_CONFIRM:
        return EMPTY
    for text in (en, it):
        found = _bad_text(text, MAX_TERM) or (LONG if len(text.split()) > MAX_WORDS else None)
        if found:
            return found
    return _bad_text(note, MAX_NOTE) if note else None


def parse(data: bytes, language: str) -> Tuple[List[Term], int]:
    """(termini buoni, quanti scartati). ValueError se il file non è un glossario di quella lingua."""
    if len(data) > MAX_BYTES:
        raise ValueError('file too big')
    try:
        content = json.loads(data.decode('utf-8-sig'))
    except RecursionError:
        raise ValueError('not a glossary')
    if not isinstance(content, dict) or content.get('language') != language or not isinstance(content.get('terms'), list):
        raise ValueError('not a glossary')
    terms, seen, rejected = [], set(), 0
    for raw in content['terms'][:MAX_TERMS]:
        values = [raw.get(k, '') for k in ('en', 'translation', 'note')] if isinstance(raw, dict) else [None]
        if not all(isinstance(v, str) for v in values):
            rejected += 1
            continue
        en, it, note = (unicodedata.normalize('NFC', v.strip()) for v in values)
        if problem_of(en, it, note):
            rejected += 1
        elif (en.lower(), it.lower()) not in seen:
            seen.add((en.lower(), it.lower()))
            terms.append(Term(en, it, note))
    return terms, rejected


def build(entries, language: str) -> str:
    """Il file da allegare su GitHub: solo termine, traduzione e nota."""
    terms = []
    for e in entries:
        item = {'en': e.en.strip(), 'translation': e.it.strip()}
        if e.note.strip():
            item['note'] = e.note.strip()
        terms.append(item)
    return json.dumps({'language': language, 'terms': terms}, ensure_ascii=False, indent=2) + '\n'


def file_name(language: str) -> str:
    return f'lingo-glossary-{language}.json'


def share_url(language: str) -> str:
    return SHARE_URL + quote(f'Glossary / Glossario {language}')


def _fetch(language: str, session=None) -> Optional[bytes]:
    """Il file di una lingua, None se non c'è ancora."""
    folder = os.environ.get(TEST_FOLDER)
    if folder:
        try:
            with open(os.path.join(folder, language + '.json'), 'rb') as fp:
                return fp.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return None
    if session is None:
        from engines.network import make_session          # rispetta il proxy scelto nelle Opzioni
        session = make_session()
    with session.get(RAW_URL.format(language), stream=True, timeout=(5, 10), allow_redirects=False,
                     headers={'User-Agent': f'Lingo-Sims4Translator/{APP_VERSION}'}) as r:
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise ValueError(f'error {r.status_code}')
        data = b''
        for chunk in r.iter_content(chunk_size=64 * 1024):
            data += chunk
            if len(data) > MAX_BYTES:
                raise ValueError('file too big')
        return data


def download(language: str, session=None) -> Tuple[str, List[Term], int]:
    """(stato, termini, scartati). Non solleva errori."""
    if not _CODE.match(language):
        return ERROR, [], 0
    from engines.network import ProxyConfigError
    try:
        data = _fetch(language, session)
        if data is None:
            return NOTHING, [], 0
        terms, rejected = parse(data, language)
    except (requests.RequestException, OSError, ValueError, ProxyConfigError):
        return ERROR, [], 0
    return (OK if terms else NOTHING), terms, rejected


# --- confronto con quello che si ha già -------------------------------------------------------------------------------

@dataclass
class Choice:
    en: str
    mine: Optional[str]          # la traduzione in vigore adesso (None = termine nuovo)
    options: List[Term]          # quelle della comunità


def compare(terms: List[Term], current: dict) -> Tuple[List[Choice], List[Choice], int]:
    """(nuovi, diversi, quanti uguali). `current` è quello che vale adesso (glossary.base)."""
    grouped: dict = {}
    for term in terms:
        grouped.setdefault(term.en.lower(), []).append(term)
    new, different, equal = [], [], 0
    for key, options in sorted(grouped.items()):
        mine = current.get(key)
        if mine is None or not mine.usable:
            new.append(Choice(options[0].en, None, options))
        elif any(o.it.casefold() == mine.it.casefold() for o in options):
            equal += 1
        else:
            different.append(Choice(options[0].en, mine.it, options))
    return new, different, equal


def adopt(chosen: List[Term], language: str, rules: dict, user, community):
    """La nuova lista dei termini scaricati dopo aver scelto `chosen` (i propri non si toccano)."""
    without = glossary.base(rules, user, [], language)
    result = {e.key: e for e in community}
    for term in chosen:
        own = without.get(term.en.lower())
        entry = glossary.Entry(term.en, term.it, note=term.note, origin=glossary.ORIGIN_COMMUNITY, lingua=language,
                               sostituisce=own.it if own is not None and own.usable else '')
        result[entry.key] = entry
    return list(result.values())
