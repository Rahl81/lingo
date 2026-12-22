# -*- coding: utf-8 -*-

"""Rispetta le maiuscole dell'originale (regola 'maiuscole diverse dall'originale' di regole_it.yaml).

- Title Case ("Mod Settings Menu")  -> ogni parola con l'iniziale maiuscola, tranne articoli e preposizioni
- TUTTO MAIUSCOLO ("WARNING")        -> traduzione tutta maiuscola
- iniziale maiuscola ("Choose...")   -> la traduzione inizia con la maiuscola
Segnaposto {..}, tag <..>, entità &..; e \\n non si toccano mai.
"""

import re
from typing import List, Tuple

from singletons.config import config

_PROTECTED = re.compile(r'(\{[^{}]*\}|<[^>]*>|&[a-zA-Z]+;|&#\d+;|\\n)')
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*", re.UNICODE)

# Parole che in un titolo inglese restano minuscole
_EN_MINOR = {'a', 'an', 'the', 'of', 'to', 'in', 'on', 'at', 'for', 'and', 'or', 'but', 'with', 'by', 'from', 'as',
             'is', 'nor', 'vs', 'via', 'into', 'per'}

# Articoli, preposizioni e congiunzioni italiane, anche nelle forme elise (dell', all', un'...)
_IT_MINOR = {'il', 'lo', 'la', 'i', 'gli', 'le', 'l', 'un', 'uno', 'una', 'di', 'del', 'dello', 'della', 'dei', 'degli',
             'delle', 'dell', 'a', 'al', 'allo', 'alla', 'ai', 'agli', 'alle', 'all', 'da', 'dal', 'dallo', 'dalla',
             'dai', 'dagli', 'dalle', 'dall', 'in', 'nel', 'nello', 'nella', 'nei', 'negli', 'nelle', 'nell', 'su',
             'sul', 'sullo', 'sulla', 'sui', 'sugli', 'sulle', 'sull', 'con', 'per', 'tra', 'fra', 'e', 'ed', 'o', 'ma',
             'd', 'un\'', 'se', 'che'}


def _split(text: str) -> List[Tuple[bool, str]]:
    """[(protetto?, pezzo)]"""
    return [(i % 2 == 1, part) for i, part in enumerate(_PROTECTED.split(text)) if part != '']


def _words_outside(text: str) -> List[str]:
    return [w for protected, part in _split(text) if not protected for w in _WORD.findall(part)]


def is_title_case(source: str) -> bool:
    words = [w for w in _words_outside(source) if w.lower() not in _EN_MINOR]
    return len(words) >= 2 and all(w[0].isupper() for w in words)


def is_all_caps(source: str) -> bool:
    letters = ''.join(_words_outside(source))
    return len(letters) >= 4 and letters.isupper()


def _cap(word: str) -> str:
    return word[:1].upper() + word[1:]


def _title(text: str, italian: bool) -> str:
    out = []
    first = True
    previous_protected = False
    for protected, part in _split(text):
        if protected:
            out.append(part)
            previous_protected = part[0] in '{&'   # segnaposto o entità: una lettera attaccata ne è la continuazione
            continue

        def fix(m):
            nonlocal first
            word = m.group(0)
            continuation = previous_protected and m.start() == 0   # attaccata a un segnaposto: non è inizio di parola
            if continuation:
                first = False
                return word
            parts = word.split("'")
            fixed = []
            for p in parts:
                minor = p.lower() in (_IT_MINOR if italian else _EN_MINOR)
                fixed.append(_cap(p) if (first or not minor) else p)
                first = False
            return "'".join(fixed)

        out.append(_WORD.sub(fix, part))
        previous_protected = False
    return ''.join(out)


def _upper_outside(text: str) -> str:
    return ''.join(part if protected else part.upper() for protected, part in _split(text))


def _capitalize_start(source: str, text: str) -> str:
    """Se l'originale inizia con una lettera maiuscola, anche la traduzione (solo se inizia con una lettera)."""
    if source[:1].isalpha() and source[:1].isupper() and text[:1].isalpha() and text[:1].islower():
        return text[:1].upper() + text[1:]
    return text


_LINE_BREAK = re.compile(r'(\r\n|\n|\\n)')


def match_case(source: str, translation: str, italian: bool = None) -> str:
    if not source or not translation or not config.value('translation', 'keep_case'):
        return translation
    if italian is None:
        italian = str(config.value('translation', 'destination') or '').upper().startswith('ITA')

    # Testo su più righe ("Game Version: {1.String}" / "Mod Version: ..."): ogni riga ha le sue maiuscole.
    # Si fa solo se originale e traduzione hanno lo stesso numero di righe, così si abbinano una a una.
    src_lines, tra_lines = _LINE_BREAK.split(source), _LINE_BREAK.split(translation)
    if len(src_lines) > 1 and len(src_lines) == len(tra_lines):
        # i pezzi dispari sono gli a capo (restano com'erano), quelli pari sono le righe
        return ''.join(t if i % 2 else _match_case_line(src_lines[i], t, italian) for i, t in enumerate(tra_lines))
    return _match_case_line(source, translation, italian)


def _match_case_line(source: str, translation: str, italian: bool) -> str:
    if not source.strip() or not translation.strip():
        return translation

    if is_all_caps(source):
        return _upper_outside(translation)
    if is_title_case(source):
        return _title(translation, italian)
    return _capitalize_start(source, translation)
