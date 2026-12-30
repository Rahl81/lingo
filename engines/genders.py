# -*- coding: utf-8 -*-
"""Tag di genere spaiati: 'gelos{M0.o}' senza '{F0.a}'. Nel gioco una Sim femmina leggerebbe 'gelos'.

- pair():     in italiano rimette la meta' che manca, solo quando la desinenza non lascia dubbi (o/a, i/e, lui/lei...).
- problems(): quello che resta spaiato, da rifare o da guardare.
"""

import re
from collections import Counter
from typing import List, Optional

from singletons.messages import msg

_TAG = re.compile(r'\{([MF])(\d+)\.([^{}]*)\}')
_PAIR = re.compile(r'\{M(\d+)\.[^{}]*\}\{F\1\.[^{}]*\}|\{F(\d+)\.[^{}]*\}\{M\2\.[^{}]*\}')
_LETTER_O = re.compile(r'\{([MF])[oO]\.')                             # {Mo.o}: una o al posto dello zero
_ZERO = re.compile(r'\{M(\d+)\.0\}(?=\{F\1\.a\})')                        # {M0.0}{F0.a}: uno zero al posto della o
_SIM = re.compile(r'\{[MF]?(\d+)\.')
_LETTER = re.compile(r'[^\W\d_]')
_WORD_BEFORE = re.compile(r'[^\W\d_]+$')

_ENDINGS = {'o': 'a', 'i': 'e', 'tore': 'trice', 'tori': 'trici'}      # attaccate a una parola: gelos{M0.o}
_WORDS = {'un': 'una', 'uno': 'una', 'lui': 'lei'}                     # da sole: {M0.un} Sim
# parole gia' complete al maschile, a cui il femminile aggiunge solo un pezzo: un{F0.a}, poeta{F0.ssa}
_WHOLE = {'un', 'buon', 'nessun', 'alcun', 'ciascun', 'qualcun', 'signor'}


def _italian(destination: Optional[str]) -> bool:
    if destination is None:
        from singletons.config import config
        destination = config.value('translation', 'destination')
    return str(destination or '').upper().startswith('ITA')


def _before(text: str, start: int) -> str:
    found = _WORD_BEFORE.search(text, 0, start)
    return found.group(0) if found else ''


def _adds_a_piece(text: str, tag, italian: bool) -> bool:
    """Un tag femminile da solo e' giusto se allunga una parola gia' completa: un{F0.a}, Student{F0.in} in tedesco."""
    word = _before(text, tag.start()).lower()
    if tag.group(1) != 'F' or not word:
        return False
    if not italian:
        return True
    return word in _WHOLE or tag.group(3).lower() not in ('a', 'e')        # del{F0.la}, Re{F0.gina}: cosi' fa anche il gioco


def _uneven(text: str, italian: bool) -> List[str]:
    """I numeri dei Sim con un numero diverso di tag maschili e femminili."""
    text, before = text or '', None
    while text != before:                                # anche una dentro l'altra, per due Sim: {M0.i}{F0.{M1.i}{F1.e}}
        before, text = text, _PAIR.sub('\0', text)
    count = Counter()
    for tag in _TAG.finditer(text):
        if not _adds_a_piece(text, tag, italian):
            count[tag.group(2)] += 1 if tag.group(1) == 'M' else -1
    return sorted(n for n, difference in count.items() if difference)


def problems(translation: str, destination: Optional[str] = None, source: str = '') -> List[str]:
    """Con `source` non si segnala un Sim gia' spaiato nell'originale: e' una svista dell'autore, rifare non serve."""
    italian = _italian(destination)
    excused = set(_uneven(source, italian)) if source else set()
    return [msg('gender tags not in pairs for Sim {0} (it needs {{M{0}.x}}{{F{0}.y}})', n)
            for n in _uneven(translation, italian) if n not in excused]


def _like(model: str, text: str) -> str:
    """`text` con le maiuscole di `model`."""
    return text.upper() if model.isupper() else text.capitalize() if model[:1].isupper() else text


def _completed(text: str, tag) -> Optional[tuple]:
    """(inizio, fine, testo nuovo) se si sa con certezza che cosa manca a questo tag, altrimenti None."""
    kind, n, inside = tag.groups()
    word, low = _before(text, tag.start()), inside.lower()
    start = tag.start()
    if _LETTER.match(text[tag.end():tag.end() + 1]):
        return None                                      # il tag e' in mezzo a una parola
    if text.rfind('{', 0, tag.start()) > text.rfind('}', 0, tag.start()):
        return None                                      # prima c'e' un codice rotto: ci deve pensare una persona
    if kind == 'M':
        if not word:
            other = _WORDS.get(low)
        elif low == 'i' and word[-1].lower() in 'cg':
            other = None                                 # amic{M0.i} -> amiche, ma non e' sempre cosi'
        else:
            other = _ENDINGS.get(low)
            if other and word[-1].lower() == low and low == 'o':
                start -= 1                               # geloso{M0.o}: la o c'e' gia'
        return (start, tag.end(), f'{{M{n}.{inside}}}{{F{n}.{_like(inside, other)}}}') if other else None
    if low == 'a' and len(word) > 2 and word.lower() not in _WHOLE:
        last = word[-1].lower()
        if last == 'o':                                  # geloso{F0.a}
            return start - 1, tag.end(), f'{{M{n}.{word[-1]}}}{{F{n}.{inside}}}'
        if last not in 'aeiounlr':                       # gelos{F0.a}: non e' una parola finita
            return start, tag.end(), f'{{M{n}.{_like(inside, "o")}}}{{F{n}.{inside}}}'
    return None


def _one_sim(source: str, text: str, uneven: set) -> str:
    """'Innamorat{M0.o}{F1.a}': due meta' della stessa desinenza con numeri diversi. Vale il Sim nominato nell'originale."""
    named = set(_SIM.findall(source or ''))

    def same(m):
        a, male, b, female = m.groups()
        if a == b or not {a, b} <= uneven or _ENDINGS.get(male.lower()) != female.lower():
            return m.group(0)
        known = [n for n in (a, b) if n in named]
        if len(known) == 2:
            return m.group(0)
        n = known[0] if known else min(a, b, key=int)
        return f'{{M{n}.{male}}}{{F{n}.{female}}}'

    return re.sub(r'\{M(\d+)\.([^{}]*)\}\{F(\d+)\.([^{}]*)\}', same, text)


def pair(source: str, translation: str, destination: Optional[str] = None) -> str:
    """Rimette la meta' mancante dove e' sicura. Il resto del testo non cambia mai."""
    if not translation or '{' not in translation or not _italian(destination):
        return translation
    translation = _LETTER_O.sub(r'{\g<1>0.', translation)
    # un{M0.0}{F0.a} resta com'e': 'uno' sarebbe sbagliato
    translation = _ZERO.sub(lambda m: m.group(0) if _before(m.string, m.start()).lower() in _WHOLE else f'{{M{m.group(1)}.o}}',
                            translation)
    uneven = set(_uneven(translation, True))
    if not uneven:
        return translation
    text = _one_sim(source, translation, uneven)
    uneven = set(_uneven(text, True))
    tags = list(_TAG.finditer(text))
    changes = []
    for i, tag in enumerate(tags):
        if tag.group(2) not in uneven or _adds_a_piece(text, tag, True):
            continue
        near = [tags[j] for j in (i - 1, i + 1) if 0 <= j < len(tags)]
        if any(t.group(2) == tag.group(2) and t.group(1) != tag.group(1) and (t.end() == tag.start() or t.start() == tag.end())
               for t in near) or text.startswith('{F' if tag.group(1) == 'M' else '{M', tag.end()):
            continue                                     # la sua meta' e' accanto
        change = _completed(text, tag)
        if change:
            changes.append(change)
    for start, end, new in reversed(changes):
        text = text[:start] + new + text[end:]
    return text if len(_uneven(text, True)) < len(uneven) or not uneven else translation
