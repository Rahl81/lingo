# -*- coding: utf-8 -*-

"""Fa rispettare ai motori quello che ha deciso l'utente (glossario e regole) e quello che non si traduce mai (& e §).

Un modello può ignorare le istruzioni, un traduttore automatico non le legge nemmeno: qui si controlla il risultato e, dove
la correzione è certa, la si fa. Vale per tutti i motori.
"""

import re
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Callable, List, Optional, Tuple

from engines import glossary, user_rules
from engines.casing import match_case, _split, _WORD
from engines.placeholders import _CODE, _GENDER_VARIANT
from singletons.config import config
from singletons.messages import msg

# "e" nelle lingue del gioco: è quello che i motori scrivono al posto di &
_AND = {'ITA': 'ed|e', 'FRE': 'et', 'SPA': 'y|e', 'POR': 'e', 'GER': 'und', 'DUT': 'en', 'DAN': 'og', 'NOR': 'og',
        'SWE': 'och', 'FIN': 'ja', 'POL': 'oraz|i', 'CZE': 'a|i', 'RUS': 'и', 'UKR': 'та|і|й', 'ENG': 'and'}
_AND_NO_SPACES = {'CHS': '和|与|及', 'CHT': '和|與|及', 'JPN': 'と', 'KOR': '및|와(?= )|과(?= )', 'THA': 'และ'}

_AMP = r'(?<!\S)(?:&amp;|&)(?!\S)'                 # la & da sola: 'Q&A' e simili restano al traduttore
_AMP_RE = re.compile(_AMP)
_SOURCE_AND = re.compile(_AMP + r'|(?<!\S)and(?!\S)', re.IGNORECASE)

# Dove si taglia una frase per tradurre solo le parole: codici, tag, a capo, entità, § e &
_CUT = re.compile('(' + _CODE + '|' + _GENDER_VARIANT + r'|<[^>]+>|\\n|\r?\n|&[a-zA-Z]+;|&#\d+;|§|' + _AMP + ')')
_CORE = re.compile(r'^([\W\d_]*)(.*?)([\W\d_]*)$', re.DOTALL)
MAX_PIECES = 12


def _language(destination: Optional[str]) -> str:
    return str(destination or config.value('translation', 'destination') or '')


def _rules(destination: Optional[str]) -> dict:
    from engines.prompt import rules_for
    return rules_for(_language(destination))


def left_as_is(source: str, translation: str) -> bool:
    """La 'traduzione' e' l'originale tale e quale e dentro ci sono almeno due parole: va guardata, non convalidata.
    Una parola sola (nomi propri, "OK", "Hotel") puo' restare uguale, e cosi' i nomi interni del gioco."""
    from utils.mod_scan import is_code
    if translation.strip() != source.strip() or is_code(source):
        return False
    plain = re.sub(r'<[^>]*>|\{[^}]*\}|\[[^\]]*\]|\\n', ' ', open_genders(source))
    return len(re.findall(r'[^\W\d_]{2,}', plain)) >= 2


# Tag di genere con dentro parole da tradurre: {M0.Get inside them}{F0.Take them inside you} non è un codice da lasciare com'è
GENDER_WORDS = re.compile(r'\{([MF]\d+)\.([^{}]*[^\W\d_]{2}[^{}]*)\}')


def open_genders(text: str) -> str:
    """Il testo con le parole dei tag di genere allo scoperto, per contarle."""
    return GENDER_WORDS.sub(r' \2 ', text or '')


def only_genders(text: str) -> bool:
    """Le parole stanno tutte dentro i tag di genere: fuori restano solo codici e simboli."""
    return bool(GENDER_WORDS.search(text or '')) and not has_words(GENDER_WORDS.sub(' ', text))


def has_words(text: str) -> bool:
    """C'è qualcosa da tradurre? '{0.String} (§ 200)' no: è fatto solo di codici, numeri e simboli."""
    return any(_WORD.search(part) for part in _CUT.split(open_genders(text))[::2])


# --- simboli ------------------------------------------------------------------------------------------------------------

def _amp_wanted(destination: Optional[str]) -> bool:
    """Se nel glossario la & ha una traduzione diversa, comanda il glossario."""
    return not any(e.usable and e.en in ('&', '&amp;') and e.it not in ('&', '&amp;') for e in glossary.merged(_rules(destination), destination=destination))


def keep_symbols(source: str, translation: str, destination: Optional[str] = None) -> str:
    """Rimette la & dove il motore ha scritto 'e', 'und', 'et'... senza toccare le 'and' vere."""
    wanted = _SOURCE_AND.findall(source or '')
    amps = [w for w in wanted if w.startswith('&')]
    if not amps or not translation or not _amp_wanted(destination):
        return translation
    need = len(amps) - len(_AMP_RE.findall(translation))
    if need <= 0:
        return translation

    key = _language(destination)[:3].upper()
    if key in _AND_NO_SPACES:                       # senza spazi la stessa lettera può stare in un'altra parola: solo se è certo
        pattern = re.compile(r'\s*(?:' + _AND_NO_SPACES[key] + r')\s*')
        if len(pattern.findall(translation)) == need == len(wanted):
            values = iter(amps)
            return pattern.sub(lambda m: f' {next(values)} ', translation)
        return translation
    if key not in _AND:
        return translation

    found = list(re.finditer(_AMP + r'|(?<!\S)(?:' + _AND[key] + r')(?!\S)', translation, re.IGNORECASE))
    places = {}
    if len(found) == len(wanted):                   # una per una, nell'ordine
        places = {f.span(): w for f, w in zip(found, wanted) if w.startswith('&')}
    else:                                           # la congiunzione più vicina alla posizione che la & aveva
        free = [f for f in found if not f.group(0).startswith('&')]
        for m in list(_AMP_RE.finditer(source))[-need:]:
            if not free:
                break
            where = m.start() / max(1, len(source))
            best = min(free, key=lambda f: abs(f.start() / max(1, len(translation)) - where))
            free.remove(best)
            places[best.span()] = m.group(0)
    for (start, end), value in sorted(places.items(), reverse=True):
        translation = translation[:start] + value + translation[end:]
    return translation


def lost_symbols(source: str, translation: str, destination: Optional[str] = None) -> List[str]:
    problems = []
    if (source or '').count('§') > (translation or '').count('§'):
        problems.append(msg('missing {}', '§'))
    if len(_AMP_RE.findall(source or '')) > len(_AMP_RE.findall(translation or '')) and _amp_wanted(destination):
        problems.append(msg('missing {}', '&'))
    return problems


# --- glossario ----------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=4096)
def _term(en: str):
    return re.compile(rf'(?<![^\W\d_]){re.escape(en)}(?![^\W\d_])', re.IGNORECASE)


_SIM_NUMBER = re.compile(r'\{([MF])\d+\.')


def _plain(text: str) -> str:
    return _SIM_NUMBER.sub(r'{\1.', text)           # 'delus{M1.o}' va bene quanto 'delus{M0.o}': il numero è quello del Sim


def terms_in(source: str, destination: Optional[str] = None, rules: Optional[dict] = None) -> List[Tuple[tuple, glossary.Entry]]:
    """[(posizione, voce)] del glossario presenti nel testo. Vince la voce più lunga: 'baby shower' copre 'baby'."""
    taken, result = [], []
    entries = [e for e in glossary.merged(_rules(destination) if rules is None else rules, destination=destination) if e.usable]
    for entry in sorted(entries, key=lambda e: -len(e.en)):
        for m in _term(entry.en).finditer(source or ''):
            # Nei file di regole 'Lot' o 'Wants' (maiuscole: esatte) sono termini del gioco: 'a lot of' e 'she wants' no
            if entry.origin == glossary.ORIGIN_RULES and entry.maiuscole == glossary.ESATTE \
                    and entry.en[:1].isupper() and m.group(0)[:1].islower():
                continue
            if not any(m.start() < end and start < m.end() for start, end in taken):
                taken.append(m.span())
                result.append((m.span(), entry))
    return sorted(result, key=lambda r: r[0])


def missing_terms(source: str, translation: str, destination: Optional[str] = None, rules: Optional[dict] = None) -> List[glossary.Entry]:
    plain = _plain(translation or '')
    missing = []
    for _span, entry in terms_in(source, destination, rules):
        it = _plain(entry.it)
        found = it in plain if entry.maiuscole == glossary.ESATTE else it.lower() in plain.lower()
        if not found and entry not in missing:
            missing.append(entry)
    return missing


def term_message(entry: glossary.Entry) -> str:
    return msg('glossary: "{}" should be "{}"', entry.en, entry.it)


def _adapted(entry: glossary.Entry, found: str) -> str:
    """La traduzione della voce con le maiuscole che il termine ha nel testo."""
    if entry.maiuscole == glossary.ESATTE:
        return entry.it
    if found[:1].islower() and entry.en[:1].isupper() and entry.it[:1].isupper():
        return entry.it[:1].lower() + entry.it[1:]
    return match_case(found, entry.it)


def with_terms(source: str, destination: Optional[str] = None) -> str:
    """Il testo con i termini del glossario già tradotti dentro: è il modo più sicuro di farli usare a un modello."""
    for (start, end), entry in reversed(terms_in(source, destination)):
        source = source[:start] + _adapted(entry, source[start:end]) + source[end:]
    return source


def echoed(source: str, answer: str, destination: Optional[str] = None) -> bool:
    """Il motore ha ripetuto l'inglese con i termini del glossario dentro (with_terms) invece di tradurlo?

    Capita quando si riprova: la frase mista torna quasi identica, e senza questo controllo prenderebbe il posto
    della traduzione buona del primo giro (l'originale non è uguale, quindi nessuno la segnala)."""
    sent = with_terms(source, destination)
    if sent == source or len(_WORD.findall(source)) < 4:
        return False
    return SequenceMatcher(None, sent.casefold(), (answer or '').casefold(), autojunk=False).ratio() >= 0.9


def reminder(destination: Optional[str] = None) -> str:
    """Le regole scritte a parole, ripetute accanto ai testi: un modello piccolo dimentica quelle lette molto prima."""
    lines = [r.instruction.strip() for r in user_rules.for_language(destination) if r.instruction.strip()]
    if not lines:
        return ''
    return '\n\nMANDATORY RULES FROM THE USER for the texts above:\n' + '\n'.join(f'- {line}' for line in lines)


# --- pronomi nei tag di genere ------------------------------------------------------------------------------------------

_PRONOUNS = frozenset(('he', 'she', 'him', 'her', 'his', 'hers', 'himself', 'herself'))


def english_in_tags(source: str, translation: str, destination: Optional[str] = None) -> List[str]:
    """'{M1.He}{F1.She} non è ancora lì': la frase è tradotta ma i pronomi dentro i tag sono rimasti in inglese."""
    if _language(destination).upper().startswith('ENG'):
        return []
    original = {m.group(2).strip().lower() for m in GENDER_WORDS.finditer(source or '')} & _PRONOUNS
    left = [m.group(2).strip() for m in GENDER_WORDS.finditer(translation or '') if m.group(2).strip().lower() in original]
    return [msg('English words left inside the gender tags: {}', ', '.join(dict.fromkeys(left)))] if left else []


# --- testi che non hanno bisogno di un motore ---------------------------------------------------------------------------

def imposed(source: str, destination: Optional[str] = None) -> Optional[str]:
    """La traduzione già decisa dall'utente per questo testo intero: una sua regola o una voce del glossario."""
    text = (source or '').strip()
    if not text:
        return None
    value = user_rules.exact(text, destination)
    if value is None:
        for span, entry in terms_in(text, destination):
            if span == (0, len(text)):
                value = _adapted(entry, text)
    if value is None:
        return None
    start = source.index(text)
    return source[:start] + value + source[start + len(text):]


def without_engine(source: str, destination: Optional[str] = None) -> Optional[str]:
    """Traduzione certa senza chiedere a nessuno: decisa dall'utente, oppure nessuna parola da tradurre."""
    value = imposed(source, destination)
    if value is None and (source or '').strip() and not has_words(source):
        return source
    return value


# --- traduzione a pezzi -------------------------------------------------------------------------------------------------

def pieces(source: str, destination: Optional[str] = None) -> Optional[List[Tuple[bool, str]]]:
    """[(da tradurre?, pezzo)]: codici, simboli e termini del glossario restano fuori dal motore. None = troppi pezzi."""
    result: List[Tuple[bool, str]] = []
    for i, part in enumerate(_CUT.split(source)):
        if not part:
            continue
        if i % 2:
            result.append((False, part))
            continue
        position = 0
        bits = []
        for (start, end), entry in terms_in(part, destination):
            bits += [(True, part[position:start]), (False, _adapted(entry, part[start:end]))]
            position = end
        bits.append((True, part[position:]))
        for translate, bit in bits:
            if not translate:
                result.append((False, bit))
                continue
            before, core, after = _CORE.match(bit).groups()
            result += [(False, before), (True, core), (False, after)] if core else [(False, bit)]
    result = [r for r in result if r[1]]
    return result if sum(1 for translate, _ in result if translate) <= MAX_PIECES else None


def translate_pieces(source: str, translate: Callable[[List[str]], Optional[List[str]]],
                     destination: Optional[str] = None) -> Optional[str]:
    """Traduce solo le parole fra un codice e l'altro. `translate` riceve i pezzi e li restituisce tradotti (None = non riesce)."""
    parts = pieces(source, destination)
    if parts is None:
        return None
    words = [text for wanted, text in parts if wanted]
    translated = translate(words) if words else []
    if translated is None or len(translated) != len(words):
        return None
    values = iter(translated)
    return ''.join(next(values).strip() if wanted else text for wanted, text in parts)


def many_pieces(source: str, destination: Optional[str] = None) -> bool:
    """Una frase tradotta in più parti può suonare male: conviene farla rileggere."""
    return sum(1 for wanted, _ in pieces(source, destination) or [] if wanted) > 1


# --- controllo unico ----------------------------------------------------------------------------------------------------

def problems(source: str, translation: str, destination: Optional[str] = None, tags: bool = True) -> List[str]:
    """Che cosa non è stato rispettato: parole inventate, simboli e termini del glossario (i codici li controlla check_placeholders)."""
    from engines import invented
    return (invented.problems(source, translation) + lost_symbols(source, translation, destination)
            + [term_message(e) for e in missing_terms(source, translation, destination)]
            + (english_in_tags(source, translation, destination) if tags else []))


_DIGITS = re.compile(r'\d+')


def lost_numbers(source: str, translation: str) -> bool:
    """Un numero dell'originale è sparito: succede quando un traduttore risponde con una frase 'simile' del suo archivio."""
    from collections import Counter
    count = lambda text: Counter(n for part in _CUT.split(text or '')[::2] for n in _DIGITS.findall(part))
    return bool(count(source) - count(translation))
