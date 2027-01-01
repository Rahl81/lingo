# -*- coding: utf-8 -*-

"""Rispetta le maiuscole dell'originale (regola 'maiuscole diverse dall'originale' di regole_it.yaml).

- Title Case ("Mod Settings Menu")  -> ogni parola con l'iniziale maiuscola, tranne articoli e preposizioni
- TUTTO MAIUSCOLO ("WARNING")        -> traduzione tutta maiuscola
- iniziale maiuscola ("Choose...")   -> la traduzione inizia con la maiuscola
Segnaposto {..}, tag <..>, entità &..; e \\n non si toccano mai.
"""

import re
from typing import List, Tuple

from engines import default_rules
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


def unshout(source: str, translation: str, destination: str = None) -> str:
    """Toglie il TUTTO MAIUSCOLO che l'originale non ha: 'Dental Care' -> 'IGIENE DENTALE' diventa 'igiene dentale'
    (l'iniziale la rimette match_case). Restano le sigle che ci sono anche nell'originale."""
    if not source or not translation or not config.value('translation', 'keep_case'):
        return translation
    source_words = _words_outside(source)
    if not source_words or ''.join(source_words).isupper():
        return translation
    acronyms = {w for w in source_words if len(w) >= 2 and w.isupper()}
    whole = is_all_caps(translation)
    loud = {w for w in _words_outside(translation) if len(w) >= (2 if whole else 4) and w.isupper()} - acronyms
    if not loud or (acronyms and not whole):
        return translation
    if not whole:
        from engines import glossary                  # le voci 'esatte' del glossario restano come sono scritte
        loud -= {w for e in glossary.load_user() if e.applies(glossary.language_key(destination)) and e.maiuscole == glossary.ESATTE for w in _WORD.findall(e.it)}
    nouns = default_rules.title_style(destination or config.value('translation', 'destination')) == default_rules.NOUNS

    def lower(m):
        word = m.group(0)
        if word not in loud and not (whole and len(word) == 1 and word.isupper()):
            return word
        return word[0] + word[1:].lower() if nouns and len(word) > 3 else word.lower()

    text = ''.join(part if protected else _WORD.sub(lower, part) for protected, part in _split(translation))
    return re.sub(r'([.!?]\s+)([^\W\d_])', lambda m: m.group(1) + m.group(2).upper(), text) if whole else text


def _capitalize_start(source: str, text: str) -> str:
    """Se l'originale inizia con una lettera maiuscola, anche la traduzione (solo se inizia con una lettera)."""
    if source[:1].isalpha() and source[:1].isupper() and text[:1].isalpha() and text[:1].islower():
        return text[:1].upper() + text[1:]
    return text


_LINE_BREAK = re.compile(r'(\r\n|\n|\\n)')


def match_case(source: str, translation: str, italian: bool = None, destination: str = None) -> str:
    """Adatta le maiuscole. I Titoli Con Tutte le Iniziali Maiuscole si ricopiano solo nelle lingue che li usano:
    in tedesco, francese, spagnolo... 'Sex with Sim' resta 'Sex mit Sim' (vedi default_rules.title_style)."""
    if not source or not translation or not config.value('translation', 'keep_case'):
        return translation
    if italian is None:
        destination = destination or str(config.value('translation', 'destination') or '')
        italian = destination.upper().startswith('ITA')
        style = default_rules.title_style(destination)
    else:
        style = default_rules.TITLE
    if style == default_rules.NO_CAPITALS:
        return translation

    # Testo su più righe ("Game Version: {1.String}" / "Mod Version: ..."): ogni riga ha le sue maiuscole.
    # Si fa solo se originale e traduzione hanno lo stesso numero di righe, così si abbinano una a una.
    src_lines, tra_lines = _LINE_BREAK.split(source), _LINE_BREAK.split(translation)
    if len(src_lines) > 1 and len(src_lines) == len(tra_lines):
        # i pezzi dispari sono gli a capo (restano com'erano), quelli pari sono le righe
        return ''.join(t if i % 2 else _match_case_line(src_lines[i], t, italian, style) for i, t in enumerate(tra_lines))
    return _match_case_line(source, translation, italian, style)


def _match_case_line(source: str, translation: str, italian: bool, style: str = default_rules.TITLE) -> str:
    if not source.strip() or not translation.strip():
        return translation

    if is_all_caps(source):
        return _upper_outside(translation)
    translation = unshout(source, translation)
    if style == default_rules.TITLE and is_title_case(source):
        return _title(translation, italian)
    return _capitalize_start(source, translation)
