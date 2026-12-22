# -*- coding: utf-8 -*-

"""Regole di traduzione italiane (regole_it.yaml): correzioni automatiche e controlli.

- fix_text():   applica le correzioni certe (tag di genere, epiceni). Non cambia mai il senso del testo.
- check_text(): elenca i problemi da rivedere a mano (non corregge nulla).
Il file si modifica a mano; qui non c'è nessuna regola scritta nel codice oltre alle quattro verifiche note
(segnaposto, maiuscole, non tradotto, glossario), che il file elenca per nome.
"""

import re
from dataclasses import dataclass
from typing import List, Optional

from engines import glossary
from engines.casing import match_case, _split, _WORD
from engines.placeholders import check_placeholders
from engines.prompt import rules_for

ERROR = 'errore'
WARNING = 'avviso'


@dataclass(frozen=True)
class Issue:
    code: str          # sintassi_genere | segnaposto | maiuscole | non_tradotta | glossario
    message: str
    severity: str = ERROR


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _destination(destination: Optional[str]) -> str:
    if destination is None:
        from singletons.config import config
        destination = config.value('translation', 'destination')
    return str(destination or '')


def _is_italian(destination: Optional[str]) -> bool:
    return _destination(destination).upper().startswith('ITA')


def _regex_corrections(rules: dict) -> list:
    """[(regex compilata, sostituzione)] dalle regole 'correzioni' con 'cerca'; le regex rotte si saltano."""
    out = []
    for rule in _list(rules.get('correzioni')):
        if isinstance(rule, dict) and rule.get('cerca') and 'sostituisci' in rule:
            try:
                out.append((re.compile(str(rule['cerca'])), str(rule['sostituisci'])))
            except re.error:
                continue
    return out


def _epicene_corrections(rules: dict) -> list:
    """Per ogni nome epiceno (Pianista...), 'Pianist{M0.a}{F0.e}' -> 'Pianista'."""
    out = []
    for rule in _list(rules.get('correzioni')):
        if not isinstance(rule, dict):
            continue
        for word in _list(rule.get('parole')):
            word = str(word)
            if len(word) < 3:
                continue
            stem = re.escape(word[:-1])
            out.append((re.compile(rf'(?<![^\W\d_])({stem})\{{M(\d+)\.[^{{}}]*\}}\{{F\2\.[^{{}}]*\}}', re.IGNORECASE),
                        word))
    return out


# Forme "con la barra" o "con la parentesi" che i modelli scrivono al posto dei tag di genere del gioco:
# 'Sopraffatto/a', 'sopraffatto(a)', 'stanc(o/a)', 'stanchi/e'  ->  'Sopraffatt{M0.o}{F0.a}'
_GENDER_FORMS = [
    (re.compile(r'(?<![^\W\d_])([^\W\d_]+?)o\s?/\s?a(?![^\W\d_])', re.IGNORECASE), 'o', 'a'),
    (re.compile(r'(?<![^\W\d_])([^\W\d_]+?)o\s?\(\s?a\s?\)', re.IGNORECASE), 'o', 'a'),
    (re.compile(r'(?<![^\W\d_])([^\W\d_]+?)\(\s?o\s?/\s?a\s?\)', re.IGNORECASE), 'o', 'a'),
    (re.compile(r'(?<![^\W\d_])([^\W\d_]+?)i\s?/\s?e(?![^\W\d_])', re.IGNORECASE), 'i', 'e'),
    (re.compile(r'(?<![^\W\d_])([^\W\d_]+?)i\s?\(\s?e\s?\)', re.IGNORECASE), 'i', 'e'),
]
_SIM_INDEX = re.compile(r'\{[MF]?(\d+)\.')


def fix_gender_forms(source: str, translation: str) -> str:
    """Trasforma 'Deluso/a', 'deluso(a)' nei tag del gioco, usando lo stesso Sim dei segnaposto del testo (0 se non ce ne sono)."""
    if not translation or not re.search(r'[/(]', translation):
        return translation
    found = _SIM_INDEX.search(source or '') or _SIM_INDEX.search(translation)
    n = found.group(1) if found else '0'
    for pattern, male, female in _GENDER_FORMS:
        translation = pattern.sub(lambda m, a=male, b=female: f'{m.group(1)}{{M{n}.{a}}}{{F{n}.{b}}}', translation)
    return translation


def fix_text(source: str, translation: str, rules_path: Optional[str] = None, destination: Optional[str] = None) -> str:
    """Applica le correzioni automatiche del file. Solo per l'italiano; negli altri casi il testo resta com'è."""
    if not translation:
        return translation
    italian = _is_italian(destination)
    rules = rules_for(_destination(destination), rules_path)
    text = fix_gender_forms(source, translation) if italian else translation
    for pattern, repl in _regex_corrections(rules):
        text = pattern.sub(repl, text)
    for pattern, word in _epicene_corrections(rules):
        # mantiene la maiuscola/minuscola iniziale di come era scritto
        text = pattern.sub(lambda m, w=word: (w[0].upper() if m.group(1)[:1].isupper() else w[0].lower()) + w[1:], text)
    return text


def _glossary_issues(source: str, translation: str, rules: dict) -> List[Issue]:
    issues = []
    for entry in glossary.merged(rules):      # regole_it.yaml + glossario dell'utente
        if not entry.usable:
            continue
        en, it = entry.en, entry.it
        if not re.search(rf'(?<![^\W\d_]){re.escape(en)}(?![^\W\d_])', source, re.IGNORECASE):
            continue
        exact = entry.maiuscole == glossary.ESATTE
        found = it in translation if exact else it.lower() in translation.lower()
        if not found:
            issues.append(Issue('glossario', f'glossario: "{en}" dovrebbe essere "{it}"', WARNING))
    return issues


def _untranslated(source: str, translation: str) -> bool:
    if source.strip() != translation.strip():
        return False
    words = [w for w in _words(source) if len(w) >= 3]
    return len(words) >= 2 and any(w != w.upper() for w in words)   # niente sigle, numeri, nomi singoli


def _words(text: str) -> List[str]:
    return [w for protected, part in _split(text) if not protected for w in _WORD.findall(part)]


def check_text(source: str, translation: str, rules_path: Optional[str] = None,
               destination: Optional[str] = None) -> List[Issue]:
    """Problemi della traduzione rispetto all'originale. Lista vuota = a posto. Le righe vuote non si controllano."""
    if not translation or not translation.strip():
        return []

    rules = rules_for(_destination(destination), rules_path)
    issues: List[Issue] = []

    for rule in _list(rules.get('errori')):
        if isinstance(rule, dict) and rule.get('cerca'):
            try:
                if re.search(str(rule['cerca']), translation):
                    issues.append(Issue('sintassi_genere', str(rule.get('nome') or 'sintassi non valida')))
            except re.error:
                continue

    issues += [Issue('segnaposto', p) for p in check_placeholders(source, translation)]

    # Tag di genere: {M0.o} vuole {F0.a} (stesso numero di Sim) e viceversa
    genders = re.findall(r'\{([MF])(\d+)\.[^{}]*\}', translation)
    for n in sorted({n for _, n in genders}):
        if sum(1 for g, i in genders if g == 'M' and i == n) != sum(1 for g, i in genders if g == 'F' and i == n):
            issues.append(Issue('sintassi_genere', f'tag di genere non in coppia per il Sim {n} (serve {{M{n}.x}}{{F{n}.y}})'))

    if match_case(source, translation, italian=_is_italian(destination)) != translation:
        issues.append(Issue('maiuscole', 'maiuscole diverse dall\'originale', WARNING))

    if _untranslated(source, translation):
        issues.append(Issue('non_tradotta', 'uguale all\'originale: forse non tradotta', WARNING))

    issues += _glossary_issues(source, translation, rules)
    return issues
