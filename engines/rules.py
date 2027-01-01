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

from engines import default_rules, genders, invented, obey, leftover, things
from engines.casing import match_case, unshout, _split, _WORD
from engines.placeholders import check_placeholders, remove_invented_codes, remove_invented_wrapping
from engines.prompt import defaults_active, rules_for
from singletons.messages import msg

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
    """Applica le correzioni automatiche: quelle predefinite della lingua e poi quelle del file."""
    if not translation:
        return translation
    imposed = obey.imposed(source, destination)       # testo intero deciso dall'utente (regola aggiunta o glossario)
    if imposed is not None:
        return imposed
    translation = remove_invented_wrapping(source, remove_invented_codes(source, translation))
    italian = _is_italian(destination)
    rules = rules_for(_destination(destination), rules_path)
    if italian:
        translation = invented.clean(source, translation)
    text = genders.pair(source, fix_gender_forms(source, translation), destination) if italian else translation
    if italian:
        text = things.right_person(text)
    if defaults_active(rules_path):
        text = default_rules.fix(source, text, _destination(destination))
    for pattern, repl in _regex_corrections(rules):
        text = pattern.sub(repl, text)
    for pattern, word in _epicene_corrections(rules):
        # mantiene la maiuscola/minuscola iniziale di come era scritto
        text = pattern.sub(lambda m, w=word: (w[0].upper() if m.group(1)[:1].isupper() else w[0].lower()) + w[1:], text)
    return unshout(source, obey.keep_symbols(source, text, destination), destination)


def _glossary_issues(source: str, translation: str, rules: dict) -> List[Issue]:
    return [Issue('glossario', obey.term_message(e), WARNING) for e in obey.missing_terms(source, translation, rules=rules)]


def _untranslated(source: str, translation: str) -> bool:
    if source.strip().casefold() != translation.strip().casefold():      # anche cambiando solo una maiuscola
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

    if translation == obey.imposed(source, destination):
        return []                                     # l'ha deciso l'utente: niente da segnalare

    rules = rules_for(_destination(destination), rules_path)
    issues: List[Issue] = []

    for rule in _list(rules.get('errori')):
        if isinstance(rule, dict) and rule.get('cerca'):
            try:
                if re.search(str(rule['cerca']), translation):
                    issues.append(Issue('sintassi_genere', str(rule.get('nome') or msg('invalid syntax'))))
            except re.error:
                continue

    issues += [Issue('segnaposto', p) for p in check_placeholders(source, translation)]
    issues += [Issue('inventata', p) for p in invented.problems(source, translation)]
    issues += [Issue('segnaposto', p) for p in obey.lost_symbols(source, translation, destination)]

    # Tag di genere: {M0.o} vuole {F0.a} (stesso numero di Sim) e viceversa
    issues += [Issue('sintassi_genere', p) for p in genders.problems(translation, _destination(destination))]

    if _is_italian(destination) and things.wrong(translation):
        issues.append(Issue('sintassi_genere', things.message(things.wrong(translation)), WARNING))

    if match_case(source, translation, destination=_destination(destination)) != translation:
        issues.append(Issue('maiuscole', msg('capital letters different from the original'), WARNING))

    if _untranslated(source, translation):
        issues.append(Issue('non_tradotta', msg('same as the original: perhaps not translated'), WARNING))

    issues += _glossary_issues(source, translation, rules)
    english = leftover.left(source, translation, destination=_destination(destination))
    if english and not _untranslated(source, translation):
        issues.append(Issue('non_tradotta', leftover.message(english), WARNING))
    issues += [Issue('non_tradotta', p, WARNING) for p in obey.english_in_tags(source, translation, destination)]
    return issues
