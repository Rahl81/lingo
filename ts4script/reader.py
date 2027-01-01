# -*- coding: utf-8 -*-
"""Quali testi di uno script vede il giocatore.

Lo si capisce da come il codice li usa: descrizioni e commenti non vengono mai caricati, i messaggi tecnici vanno al
registro o agli errori, le parole che servono al funzionamento vengono confrontate o usate come chiavi. Quello che
resta è "sicuro" se è chiaramente una frase in inglese, "da confermare" negli altri casi."""

import re
import zipfile
from typing import Dict, List, NamedTuple

from utils.functions import fnv32
from .bytecode import Code, Ts4Error, codes, load_pyc

MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024

SURE, DOUBT = 'sure', 'doubt'
WORD, UNCLEAR, PLURAL = 'word', 'unclear', 'plural'

# numeri delle istruzioni di Python 3.7
_LOAD_CONST, _EXTENDED = 100, 144
_COMPARE, _SUBSCR, _STORE_SUBSCR, _DELETE_SUBSCR, _KEY_MAP = 107, 25, 60, 61, 156
_NAME_LOADS = {101, 106, 116, 160}                     # LOAD_NAME, LOAD_ATTR, LOAD_GLOBAL, LOAD_METHOD
_STORE_NAME = 90
_MAKE_FUNCTION = 132
_BOUNDARY = {1, 83, 90, 95, 97, 110, 111, 112, 113, 114, 115, 125}      # fine di un'istruzione
_LOG = re.compile(r'(?i)^_*(log|logs|logger|logging|debug|warn|warning|exception|trace|print|meld)(_\w*)?$|_log$|(Error|Exception)$')
# testi per chi programma: descrizioni dei "tunable" del gioco, esiti dei controlli, comandi della console, registri
_DEVELOPER = re.compile(r'^(Optional)?Tunable|TestResult$|ExecutionResult$|CommandArgument$|^CommandType$|^Command$|^LIVE$'
                        r'|^_*[a-z]log$')
_LOOKUP = {'get', 'pop', 'setdefault', 'getattr', 'setattr', 'hasattr', 'startswith', 'endswith', 'split', 'replace',
           'find', 'index', 'strip', 'join', 'compile', 'search', 'match', 'sub', 'encode', 'decode', 'import_module'}

_EN = set('the you your i a an to and it is not of in for on me my with that this what have be are they them there no yes '
          'her his she he we us our do does did can will would if or so at from by up out off down all one two go get take '
          'let come want like just now here where when who how why more about than too very has was were been some any'.split())
_OTHER = set('de het een niet geen je jij ze zij zijn van met voor aan naar maar ook nog uit wordt kan moet deze dit wat '
             'er niets alles gewoon zonder ik mijn jouw que para com uma não der die das und nicht le la les des une est pas'.split())
# forme tipiche dei messaggi per chi programma
_TECHNICAL = re.compile(r'(?i)\w=[{%]| \| |:\.\df\}|\b(failed|unavailable|rejected|deferred|lookup|traceback)\b')
_CODES = re.compile(r'<[^>]*>|%(?:\.\d+)?[sdif]|\{[^{}]*\}')


class Entry(NamedTuple):
    sid: int
    text: str
    status: str
    reason: str
    module: str


class Script(NamedTuple):
    entries: List[Entry]
    internal: int                # testi lasciati fuori perché servono al funzionamento del mod
    modules: int


def read_pyc_files(path: str) -> Dict[str, bytes]:
    """I .pyc dentro lo script, in memoria. Solo lettura: niente viene estratto su disco."""
    try:
        with zipfile.ZipFile(path) as archive:
            infos = [i for i in archive.infolist() if i.filename.lower().endswith('.pyc')]
            if any(i.file_size > MAX_FILE for i in infos) or sum(i.file_size for i in infos) > MAX_TOTAL:
                raise Ts4Error('script troppo grande')
            return {i.filename: archive.read(i) for i in infos}
    except Ts4Error:
        raise
    except Exception as exc:
        raise Ts4Error(str(exc))


def _instructions(code: Code):
    raw, extended, result = code.code, 0, []
    for i in range(0, len(raw) - 1, 2):
        op, arg = raw[i], raw[i + 1] | extended
        if op == _EXTENDED:
            extended = arg << 8
            continue
        extended = 0
        result.append((op, arg))
    return result


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (tuple, frozenset)):
        for item in value:
            yield from _strings(item)


def _name(code: Code, op: int, arg: int) -> str:
    table = code.names
    return table[arg] if arg < len(table) else ''


def _usage(code: Code):
    """(testo, come è usato) per ogni testo caricato dal codice: 'internal', 'log', 'doc' o 'text'."""
    program = _instructions(code)
    for n, (op, arg) in enumerate(program):
        if op != _LOAD_CONST or arg >= len(code.consts):
            continue
        texts = list(_strings(code.consts[arg]))
        if not texts:
            continue
        after = program[n + 1:n + 3]
        following = after[0] if after else (0, 0)
        how = 'text'
        if following[0] == _STORE_NAME and _name(code, *following) == '__doc__':
            how = 'doc'
        elif following[0] == _MAKE_FUNCTION:
            how = 'doc'                                  # è il nome di una funzione
        elif following[0] in (_SUBSCR, _STORE_SUBSCR, _DELETE_SUBSCR, _COMPARE, _KEY_MAP) \
                or (len(after) > 1 and after[1][0] == _COMPARE and after[0][0] in (101, 116, 124, 106)):
            how = 'internal'
        else:
            callees = []
            for back_op, back_arg in reversed(program[max(0, n - 14):n]):
                if back_op in _BOUNDARY:
                    break
                if back_op in _NAME_LOADS:
                    callees.append(_name(code, back_op, back_arg))
            if any(_LOG.search(c) or _DEVELOPER.search(c) for c in callees):
                how = 'log'
            elif callees and callees[0] in _LOOKUP and isinstance(code.consts[arg], str):
                how = 'internal'
        for text in texts:
            yield text, how


def classify(text: str):
    """(stato, motivo) di un testo mostrato, oppure None se non è roba da tradurre."""
    plain = _CODES.sub(' ', text).strip()
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", plain.lower())
    if not any(len(w) > 1 for w in words):
        return None
    stripped = text.strip()
    if re.search(r'<(b|i|font)\b', text):                  # grassetto o colore: è scritto per essere letto
        return SURE, ''
    if ' ' not in plain and '\n' not in plain:
        if re.fullmatch(r"[A-Z][a-z'’-]+[.!?:]?", plain):
            return (SURE, '') if plain[-1] in '.!?' else (DOUBT, WORD)
        return None
    if re.match(r'^[a-z_]+: ', stripped):                   # "modulo: cosa è successo": registro
        return None
    first = stripped.split()[0]
    if re.search(r'[^\W\d_][._/\\][^\W\d_]', first):       # comandi e percorsi
        return None
    if re.search(r'[^\W\d_]%(?:\.\d+)?s', text):
        return DOUBT, PLURAL
    if _TECHNICAL.search(text):
        return DOUBT, UNCLEAR
    english = sum(w in _EN for w in words)
    other = sum(w in _OTHER for w in words)
    starts = bool(re.match(r'^(<[^>]+>|\s|["\'(])*([A-Z]|\{|%)', stripped))
    if starts and not (other and other >= english) and (english or re.search(r'[.?!](</[^>]+>)*$', stripped)):
        return SURE, ''
    return DOUBT, UNCLEAR


def read_script(path: str) -> Script:
    files = read_pyc_files(path)
    if not files:
        raise Ts4Error('nessun file .pyc nello script')
    trees = {name: load_pyc(raw) for name, raw in sorted(files.items())}

    identifiers, uses = set(), {}
    for name, root in trees.items():
        module = name.rsplit('/', 1)[-1][:-4]
        for code in codes(root):
            identifiers.update(s for field in (code.names, code.varnames, code.freevars, code.cellvars)
                               for s in _strings(field))
            identifiers.add(code.name)
            for text, how in _usage(code):
                uses.setdefault(text, []).append((how, module))

    entries, internal, used = [], 0, set()
    for text, found in uses.items():
        kinds = {how for how, _module in found}
        verdict = classify(text)
        if verdict is None or 'text' not in kinds:
            continue
        if 'internal' in kinds or text in identifiers:
            internal += 1
            continue
        sid = fnv32(text)
        while sid in used or sid == 0:
            sid = (sid + 1) & 0xFFFFFFFF
        used.add(sid)
        module = next(m for how, m in found if how == 'text')
        entries.append(Entry(sid, text, verdict[0], verdict[1], module))
    entries.sort(key=lambda e: (e.module, e.text))
    return Script(entries, internal, len(trees))
