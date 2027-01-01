# -*- coding: utf-8 -*-
"""Copia tradotta di uno script: si cambiano solo i testi, byte per byte, senza ricompilare. L'originale non si tocca."""

import copy
import os
import re
import struct
import zipfile
from typing import Dict, List, Tuple

from engines.placeholders import check_placeholders
from utils.safe_write import replacing
from .bytecode import HEADER, Code, Ts4Error, load_pyc

_FORMAT = re.compile(r'%(?:\.\d+)?[sdif]|%%')
_GENDER_PAIR = re.compile(r'\{M(\d+)\.([^{}]*)\}\{F\1\.([^{}]*)\}')


def plain_gender(text: str) -> str:
    """Nei testi degli script il gioco non risolve {M0.o}{F0.a}: diventa o/a."""
    return _GENDER_PAIR.sub(lambda m: f'{m.group(2)}/{m.group(3)}', text)


def prepare(source: str, translation: str) -> str:
    """La traduzione come va scritta nello script."""
    text = plain_gender(translation)
    if '\n' in source:
        text = text.replace('\\n', '\n')
    return text


def problems(source: str, translation: str) -> List[str]:
    """Perché questa traduzione romperebbe il testo a video (vuoto = si può scrivere)."""
    found = list(check_placeholders(source, translation))
    codes = lambda t: ['%s' if c == '%.0s' else c for c in _FORMAT.findall(t)]
    if codes(source) != codes(translation):
        found.append('%s / %d')
    if (source.count('{'), source.count('}')) != (translation.count('{'), translation.count('}')):
        found.append('{ }')
    return found


def _patch(raw: bytes, changes: Dict[str, str]) -> Tuple[bytes, set]:
    hits = []
    load_pyc(raw, lambda a, b, kind, flag, text: hits.append((a, b, kind, flag, text)) if text in changes else None)
    if not hits:
        return raw, set()
    body, out, last, done = raw[HEADER:], bytearray(raw[:HEADER]), 0, set()
    for start, end, kind, flag, text in sorted(hits):
        new = changes[text].encode('utf-8', 'surrogatepass')
        out += body[last:start]
        out.append(ord('u' if kind in 'uaz' else 't') | flag)
        out += struct.pack('<i', len(new)) + new
        last = end
        done.add(text)
    out += body[last:]
    return bytes(out), done


def _same(old, new, changes, inside_consts=False) -> bool:
    """Vero se `new` è `old` con i soli testi richiesti cambiati, e solo tra le costanti."""
    if isinstance(old, Code):
        return isinstance(new, Code) and all(
            _same(getattr(old, f), getattr(new, f), changes, f == 'consts') for f in Code.__slots__)
    if isinstance(old, tuple):
        return isinstance(new, tuple) and len(old) == len(new) and \
            all(_same(a, b, changes, inside_consts) for a, b in zip(old, new))
    if isinstance(old, str) and inside_consts:
        return new == changes.get(old, old)
    return type(old) is type(new) and (old == new or old != old)


def write_script(source_path: str, target_path: str, translations: Dict[str, str]) -> Tuple[int, List[str]]:
    """Scrive in `target_path` la copia tradotta. `translations` {testo originale: traduzione}.

    Restituisce (testi scritti, originali lasciati in inglese perché la traduzione li avrebbe rotti)."""
    same_file = os.path.normcase(os.path.realpath(source_path)) == os.path.normcase(os.path.realpath(target_path))
    if same_file or (os.path.exists(target_path) and os.path.samefile(source_path, target_path)):
        raise Ts4Error('la copia non si scrive sopra l\'originale')

    changes, refused = {}, []
    for original, translation in translations.items():
        new = prepare(original, translation)
        if not new.strip() or new == original:
            continue
        if problems(original, new):
            refused.append(original)
        else:
            changes[original] = new

    os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
    written = set()
    try:
        with replacing(target_path) as tmp:
            with zipfile.ZipFile(source_path) as old, zipfile.ZipFile(tmp, 'w') as new:
                for info in old.infolist():
                    raw = old.read(info)
                    if info.filename.lower().endswith('.pyc'):
                        patched, done = _patch(raw, changes)
                        if done and not _same(load_pyc(raw), load_pyc(patched), changes):
                            raise Ts4Error('controllo non superato su ' + info.filename)
                        raw, written = patched, written | done
                    new.writestr(copy.copy(info), raw)
            with zipfile.ZipFile(tmp) as check:
                if check.testzip() is not None:
                    raise Ts4Error('la copia scritta è rovinata')
    except Ts4Error:
        raise
    except (zipfile.BadZipFile, ValueError) as exc:
        raise Ts4Error(str(exc))
    return len(written), refused
