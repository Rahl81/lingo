# -*- coding: utf-8 -*-

"""Parole inglesi rimaste dentro una frase tradotta in italiano ('Chiedi sul Soulmate').

Un nome proprio deve restare com'è, e non si riconosce da una riga sola: si segnala una parola soltanto se da qualche
parte, negli originali, è scritta in minuscolo (quindi è una parola comune) e non è di quelle che l'italiano usa così.
"""

import re
from typing import Iterable, List, Optional, Set

from engines.casing import _split
from singletons.config import config
from singletons.messages import msg

_WORD = re.compile(r"[^\W\d_]+")
MIN_LENGTH = 5

# parole inglesi che in italiano si scrivono uguali
_SAME = frozenset('''
album android avatar badge banana barbecue baseball basket beauty bikini bitcoin blackjack blender blogger boomerang
bonus bowling boyfriend brand break brownie budget bunker business buffet camping chips chat check cheerleader
choco cocktail coach college comfort computer container cookie cosplay cowboy crackers creator cupcake dancer
design designer detective dinner display drink driver editor fashion feedback festival fitness flirt football
forum freelance gamer gangster garage gadget geek girlfriend gloss glamour gothic hacker hamburger hardware hipster
hobby horror hostess hotdog hotel idol influencer internet jeans jogging jolly joystick karaoke ketchup kimono
killer laptop leader lifestyle limousine link live lobby lunch make makeup manager marketing mascara master match
meeting micro mobile model monitor muffin museum music newsletter online opera outfit panda party partner password
pattern performance pizza player playlist podcast poker popcorn pullover punch quiz racket radio rally record
reality relax remake resort robot rocker sandwich selfie server sexy shampoo shake shopping shorts show single
skate skateboard skater skipper slang slogan smartphone smoking smoothie snack social software spoiler sport
sprint staff stalker standard status steward sticker stock streaming stress studio style surf sushi tablet teenager
tennis test thriller ticket toast tofu tournament trainer trend tutorial upgrade vampire video villa vintage
virus voucher waffle wedding weekend welfare western whisky wifi wireless workout wrestling yacht yogurt zombie
sims simoleon simoleons woohoo
agenda alibi alias aroma audio cactus cinema extra focus karma media panorama patio radio sauna sofa tango visa volume
yoga ukulele banjo salsa pasta trauma mango papaya avocado
'''.split())


def _words(text: str) -> List[str]:
    from engines.obey import open_genders
    return [w for protected, part in _split(open_genders(text or '')) if not protected for w in _WORD.findall(part)]


def _forms(word: str):
    yield word
    if word.endswith('s'):
        yield word[:-1]


def common_words(sources: Iterable[str]) -> Set[str]:
    """Le parole che negli originali compaiono scritte in minuscolo."""
    return {w for text in sources for w in _words(text) if len(w) >= MIN_LENGTH and w.islower()}


def message(words) -> str:
    return msg('words left in English: {} (add them to the Glossary to translate them always the same way)',
               ', '.join(words))


def left(source: str, translation: str, common: Optional[Set[str]] = None,
         destination: Optional[str] = None) -> List[str]:
    """Le parole comuni dell'originale rimaste tali e quali nella traduzione italiana."""
    destination = destination or config.value('translation', 'destination') or ''
    if not destination.upper().startswith('ITA'):       # altrove troppe parole si scrivono davvero come in inglese
        return []
    known = common_words([source]) | (common or set())
    kept = {w.lower() for w in _words(translation)}
    whole = [w.lower() for w in _words(source) if len(w) >= 3]
    if len(whole) >= 2 and sum(w in kept for w in whole) * 2 > len(whole):
        return []                    # è rimasta quasi tutta la frase: non è 'qualche parola', la vede il controllo sopra
    if len(whole) == 1 and source.strip().casefold() != translation.strip().casefold():
        return []                    # una parola sola si segnala solo se è tornata tale e quale
    found = {}
    for word in _words(source):
        low = word.lower()
        if len(low) >= MIN_LENGTH and low in kept and not any(f in _SAME for f in _forms(low)) \
                and any(f in known for f in _forms(low)):
            found.setdefault(low, word)
    if not found:
        return []
    from engines import glossary, prompt                  # un termine che il glossario lascia in inglese va bene
    wanted = {w.lower() for e in glossary.merged(prompt.rules_for(destination), destination=destination)
              if e.usable for w in _words(e.it)}
    return [word for low, word in found.items() if low not in wanted]
