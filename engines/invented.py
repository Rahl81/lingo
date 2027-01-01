# -*- coding: utf-8 -*-

"""Parole che nell'originale non ci sono e che i modelli aggiungono attorno ai segnaposto.

'{0.String} waves.' tradotto 'Il/La {0.String} simName saluta.': il modello non sa che al posto del codice comparira' un nome,
allora ci mette un articolo doppio, oppure ricopia fuori dalle graffe il nome di un codice.
"""

import re
from typing import List

from engines.placeholders import _CODE, _GENDER_VARIANT
from singletons.messages import msg

_CODES = re.compile(_CODE + '|' + _GENDER_VARIANT + r'|<[^>]+>|\\n')
_NAMES = re.compile(r'(?<![^\W\d_])(?:sim_?(?:first|last|full)?_?names?|(?:first|last|full)name)(?![^\W\d_])', re.IGNORECASE)
_STRING = re.compile(r'(?<![^\W\d_])string(?![^\W\d_])', re.IGNORECASE)
_STRING_CODE = re.compile(r'\{[A-Za-z]?\d+\.String\}')

# 'Il/La {0.String}', 'Der/Die {0.SimName}': articolo doppio subito prima di un nome. Solo articoli: 'questo/questa', 'un/una' o
# 'andato/a' davanti a un codice sono scelte di chi traduce
# "Sim" e' invariabile: 'un{M0.Sim}{F0.Sima}', 'una Sima' e simili non esistono
_SIM_TAG = r'\{M(\d)\.Sim[aei]?\}\{F\%d\.Sim[aei]?\}'
_FAKE_SIM = re.compile(r'\bSim[aei]\b')
# il plurale inglese: in italiano 'i Sim'. Restano 'The Sims', 'Sims 4' e i nomi nei codici
_SIM_PLURAL = re.compile(r'(?<![\w.{_])(?<![Tt]he )Sims(?![\w}]| ?\d)')
# simboli che i modelli aggiungono di loro ('**Latte**'): se l'originale non li ha, si segnalano
_MARKS = '*$~_#'

_DOUBLE = re.compile(r"(?:(?<=\\n)|(?<![\w/{}.\\]))([^\W\d_]{1,6}'?)/([^\W\d_]{1,6}'?)\s+(?=(\{\d+\.(?:String|Sim(?:First|Last|Full)?Name)\}))")
_ARTICLES = {'il', 'lo', 'la', "l'"}
_ALL_ARTICLES = _ARTICLES | {'del', 'dello', 'della', 'al', 'allo', 'alla', 'dal', 'dallo', 'dalla', 'sul', 'sullo', 'sulla', 'nel', 'nello',
                             'nella', 'le', 'el', 'der', 'die', 'das', 'den', 'dem', 'o', 'a', 'do', 'da', 'ao', 'au'}


def _doubles(source: str, translation: str) -> list:
    return [m for m in _DOUBLE.finditer(translation or '')
            if {m.group(1).lower(), m.group(2).lower()} <= _ALL_ARTICLES and not _has_article(source, m.group(3))]


def _outside(text: str) -> str:
    return _CODES.sub(' ', text or '')


def _has_article(source: str, code: str) -> bool:
    """Nell'originale c'e' gia' un articolo (o una barra) davanti a questo codice: allora la traduzione puo' averlo."""
    return re.search(r'(?:\b(?:the|an?)|/\s*[^\W\d_]+)\s+' + re.escape(code), source or '', re.IGNORECASE) is not None


def clean(source: str, translation: str) -> str:
    """Toglie l'articolo doppio italiano davanti a un nome: 'Il/La {0.String} saluta' -> '{0.String} saluta'."""
    def fix(m):
        if {m.group(1).lower(), m.group(2).lower()} <= _ARTICLES and not _has_article(source, m.group(3)):
            return ''
        return m.group(0)
    text = _DOUBLE.sub(fix, translation or '') if '/' in (translation or '') else translation
    if text:
        text = _SIM_PLURAL.sub('Sim', text)
    if text and '.Sim' in text and not _FAKE_SIM.search(source or ''):
        text = re.sub(r'\b([Uu]n)' + _SIM_TAG % 2, r'\1 Sim', text)
        text = re.sub(r'(?<=\w)' + _SIM_TAG % 1, ' Sim', text)
        text = re.sub(_SIM_TAG % 1, 'Sim', text)
    return text


def fake_sim(source: str, translation: str) -> bool:
    return bool(_FAKE_SIM.search(translation or '')) and not _FAKE_SIM.search(source or '')


def problems(source: str, translation: str) -> List[str]:
    found = []
    before, after = _outside(source), _outside(translation)
    known = {w.lower() for w in _NAMES.findall(before)}
    words = [w for w in _NAMES.findall(after) if w.lower() not in known]
    if _STRING_CODE.search(source or '') and not _STRING.search(before):
        words += _STRING.findall(after)
    for word in dict.fromkeys(words):
        found.append(msg('"{}" is not in the original', word))
    found += [msg('"{}" is not in the original', f'{m.group(1)}/{m.group(2)}') for m in _doubles(source, translation)]
    s, t = (source or '').strip(), (translation or '').strip()
    wrapped = s.startswith('(') and s.endswith(')')
    t = re.sub(r'\([\uac00-\ud7a3]{1,2}\)', '', t)          # le particelle coreane '(가)' non sono parentesi aggiunte
    if (wrapped and not (t.startswith('(') and t.endswith(')'))) or (('(' in t or ')' in t) and '(' not in s and ')' not in s):
        found.append(msg('brackets different from the original'))
    if fake_sim(source, translation):
        found += [msg('"{}" is not in the original', w) for w in _FAKE_SIM.findall(translation)]
    found += [msg('"{}" is not in the original', m) for m in _MARKS if m in after and m not in (source or '')]
    return list(dict.fromkeys(found))
