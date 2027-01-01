# -*- coding: utf-8 -*-

"""Il maschile/femminile del gioco e' solo per le persone: 'letto rumoros{M2.o}{F2.a}' e' sbagliato.

- right_person(): '{2.String} e' addormentat{M0.o}{F0.a}' -> M2: il numero e' quello di chi e' appena nominato.
- wrong():        aggettivi con il tag subito dopo una cosa ('il letto rumoros{...}'): si segnalano, non si toccano
                  (il genere giusto lo decide il nome, e per sbagliare basta poco).
"""

import re
from typing import List

from singletons.messages import msg

_PAIR = r'\{M(\d+)\.[^{}]*\}\{F\%d\.[^{}]*\}'
_L = r'[^\W\d_]'

# '{2.String} non e' molto stanc{M0.o}{F0.a}': soggetto, verbo 'essere' o simile, eventuale avverbio, aggettivo
_SUBJECT = re.compile(
    rf'(\{{(\d+)\.[^{{}}]+\}}\s+(?:non\s+)?(?:è|sta|sembra|era|appare|resta|rimane|si sente)\s+'
    rf'(?:(?:più|molto|così|troppo|davvero|già|ancora|ormai|proprio|abbastanza)\s+)*)'
    rf'((?:{_L}+\{{M\d+\.[^{{}}]*\}}\{{F\d+\.[^{{}}]*\}}\s*)+)')
# 'il regalo di {1.String} è ...': il soggetto non e' la persona
_NOT_SUBJECT = re.compile(r"(?:\b(?:di|a|ad|da|in|con|su|per|tra|fra|del|della|che per)|')\s*$", re.IGNORECASE)

_THING = re.compile(
    r"(?<![^\W\d_])(?:il|lo|la|l'|un|uno|una|un'|questo|questa|quel|quello|quella|nel|nella|sul|sulla|del|della|al|alla|dal|dalla)"
    r"(?:\s+|(?<='))(?:(?:suo|sua|tuo|tua|mio|mia|nostro|nostra)\s+)?"
    rf"(?:([a-zàèéìòù]+)\s+)??([a-zàèéìòù]+)(?:\s+(?:più|molto|così|poco|troppo|davvero|abbastanza|meno))*"
    rf"\s+({_L}+)\{{M(\d+)\.[^{{}}]*\}}\{{F\4\.[^{{}}]*\}}", re.IGNORECASE)
# 'la cucina buia è perfett{...}', 'la vecchia doccia è rumoros{...}': fino a due parole, poi 'essere' e l'aggettivo
_THING_IS = re.compile(
    r"(?<![^\W\d_])(?:il|lo|la|l'|un|uno|una|un'|questo|questa|quel|quello|quella)(?:\s+|(?<='))"
    r"(?:(?:suo|sua|tuo|tua|mio|mia|nostro|nostra)\s+)?([a-zàèéìòù]+)(?:\s+([a-zàèéìòù]+))?"
    r"\s+(?:non\s+)?(?:è|sembra|era)\s+(?:(?:più|molto|così|troppo|davvero|abbastanza|proprio)\s+)*"
    rf"({_L}+)\{{M(\d+)\.[^{{}}]*\}}\{{F\4\.[^{{}}]*\}}", re.IGNORECASE)
# 'La cucin{M1.o}{F1.a}': l'articolo è fisso, quindi la parola dopo non può cambiare con la persona
_AFTER_ARTICLE = re.compile(
    r"(?<![^\W\d_'}])(?:il|la|una|della|nella|sulla|alla|dalla)\s+"
    rf"({_L}+)\{{M(\d+)\.o\}}\{{F\2\.a\}}", re.IGNORECASE)
_PERSON_ENDING = re.compile(r'(?:tore|trice|ista|iere|essa)$')

# persone (il tag ci sta) e parole che non sono il nome di una cosa
_NOT_A_THING = frozenset('''
sim persona partner tipo ragazzo ragazza uomo donna bambino bambina bebè gente ospite cliente amico amica amante collega
genitore padre madre fratello sorella nonno nonna zio zia cugino cugina nipote dottore professore figlio figlia coniuge
marito moglie fidanzato fidanzata vicino vicina coinquilino coinquilina capo
tutto primo prima ultimo ultima unico unica solo sola stesso stessa quale po
fa fai rende rendi trova trovi vede vedi lascia lasci sente senti crede ha hai hanno è sei era sta stai sembra resta
'''.split())
# momenti: 'dopo il lavoro stanc{...}' parla di chi ha lavorato, ma 'la doccia è rumoros{...}' parla della doccia
_MOMENTS = frozenset('''
giorno giornata notte sera serata momento mattina mattino mattinata fine pomeriggio settimana frattempo lavoro doccia
bagno allenamento festa cena pranzo colazione volta modo punto caso effetti fondo
'''.split())


def right_person(text: str) -> str:
    def fix(m):
        if _NOT_SUBJECT.search(m.string[:m.start()]):
            return m.group(0)
        n = m.group(2)
        return m.group(1) + re.sub(r'\{([MF])\d+\.', lambda t: f'{{{t.group(1)}{n}.', m.group(3))

    return _SUBJECT.sub(fix, text) if text and '{M' in text else text


def wrong(translation: str) -> List[str]:
    """Le coppie 'nome aggettivo' in cui l'aggettivo di una cosa porta il tag di genere."""
    if not translation or '{M' not in translation:
        return []
    found = []
    for m in _THING.finditer(translation):        # anche 'della nuova auto costos{...}'
        nouns = [w for w in (m.group(1), m.group(2)) if w]
        if all(_is_thing(w) and w not in _MOMENTS for w in nouns):
            found.append(f'{" ".join(nouns)} {m.group(3)}…')
    for m in _THING_IS.finditer(translation):
        nouns = [w for w in (m.group(1), m.group(2)) if w]
        if all(_is_thing(w) for w in nouns):
            found.append(f'{" ".join(nouns)} {m.group(3)}…')
    found += [f'{m.group(1)}…' for m in _AFTER_ARTICLE.finditer(translation)]
    return list(dict.fromkeys(found))


def _is_thing(word: str) -> bool:
    return word.islower() and word not in _NOT_A_THING and not _PERSON_ENDING.search(word)


def message(found) -> str:
    return msg('gender tags on a thing: {} (they are only for people)', ', '.join(found))
