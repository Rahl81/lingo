# -*- coding: utf-8 -*-

"""Memoria di traduzione: prima si cerca nei dizionari (.dct), l'API riceve solo il testo davvero nuovo."""

from engines import invented
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set

from engines import genders, obey
from engines.ai_base import AiEngine, BatchResult
from engines.placeholders import check_placeholders, remove_invented_codes
from singletons.messages import msg
from singletons.state import app_state
from utils.mod_scan import is_code


@dataclass
class MemoryLookup:
    hits: Dict[str, str] = field(default_factory=dict)             # testo -> traduzione già nota, utilizzabile
    ambiguous: Set[str] = field(default_factory=set)               # testi con più traduzioni diverse nei dizionari
    rejected: Dict[str, List[str]] = field(default_factory=dict)   # testo -> problemi dei segnaposto: non usata
    to_translate: List[str] = field(default_factory=list)
    warning: Optional[str] = None
    codes: int = 0                                                 # codici interni del mod, lasciati come sono

    def summary(self) -> str:
        text = msg('Translation memory: {} found, {} to translate with the engine.', len(self.hits), len(self.to_translate))
        if self.ambiguous:
            text += ' ' + msg('{} have more than one translation: check them.', len(self.ambiguous))
        if self.rejected:
            text += ' ' + msg('{} discarded because the placeholders do not match the original.', len(self.rejected))
        if self.codes:
            text += ' ' + msg('{} internal codes of the mod left as they are.', self.codes)
        if self.warning:
            text += ' ' + self.warning
        return text


def _default_search(text: str) -> list:
    storage = app_state.dictionaries_storage
    return storage.search(source=text) if storage else []


def _default_ready() -> bool:
    storage = app_state.dictionaries_storage
    return bool(storage and storage.loaded)


def _leave(result: MemoryLookup, text: str) -> None:
    result.hits[text] = text
    result.codes += 1


def lookup(texts: List[str], search: Optional[Callable[[str], list]] = None,
           ready: Optional[Callable[[], bool]] = None) -> MemoryLookup:
    """Cerca ogni testo (identico) nei dizionari. `search(testo)` restituisce le traduzioni note."""
    search = search or _default_search
    ready = ready or _default_ready
    result = MemoryLookup()
    unique = list(dict.fromkeys(texts))

    if not ready():
        for text in unique:
            if is_code(text):
                _leave(result, text)
            else:
                result.to_translate.append(text)
        result.warning = msg('The dictionaries are not loaded yet: the translation memory was not used.')
        return result

    for text in unique:
        decided = obey.without_engine(text)          # deciso dall'utente, o niente da tradurre: vince anche sui dizionari
        if decided is not None:
            result.hits[text] = decided
            continue
        known = [genders.pair(text, remove_invented_codes(text, t)) for t in (search(text) or []) if isinstance(t, str) and t.strip()] if text.strip() else []
        if not known and is_code(text):             # una traduzione gia' scelta dall'utente vale piu' di questa regola
            _leave(result, text)
            continue
        if not known:
            result.to_translate.append(text)
            continue

        # una frase di genere salvata ancora in inglese non è una traduzione: si rifà
        known = [t for t in known if not (t == text and obey.only_genders(text)) and not obey.english_in_tags(text, t)]
        if not known:
            result.to_translate.append(text)
            continue

        usable = [t for t in known if not check_placeholders(text, t)]
        if not usable:
            result.rejected[text] = check_placeholders(text, known[0])
            result.to_translate.append(text)
            continue

        # un dizionario vecchio non deve scavalcare il glossario: se non lo rispetta, il testo si traduce di nuovo
        usable = [t for t in (obey.keep_symbols(text, t) for t in usable) if not obey.problems(text, t)]
        if not usable:
            result.to_translate.append(text)
            continue

        result.hits[text] = usable[0]   # come fa già il programma: la prima traduzione nota
        if len(set(known)) > 1:
            result.ambiguous.add(text)
    return result


def from_scratch(texts: List[str]) -> MemoryLookup:
    """Traduzione da zero: i dizionari non si guardano, ma i codici interni del mod restano comunque come sono."""
    result = MemoryLookup()
    for text in dict.fromkeys(texts):
        if not is_code(text):
            result.to_translate.append(text)
            continue
        decided = obey.without_engine(text)          # una regola dell'utente vale anche per un codice
        if decided is None or decided == text:
            _leave(result, text)
        else:
            result.hits[text] = decided
    return result


def translate_batch(engine: AiEngine, texts: List[str], use_memory: bool = True,
                    search: Optional[Callable[[str], list]] = None, ready: Optional[Callable[[], bool]] = None,
                    on_progress: Optional[Callable[[int, int], None]] = None, **kwargs) -> BatchResult:
    """Traduce `texts` con `engine`, chiamando l'API solo per ciò che i dizionari non conoscono.

    Il risultato contiene anche le traduzioni dalla memoria (`from_memory`, `ambiguous`) e un riepilogo.
    Gli altri argomenti (prompt, dimensioni dei gruppi, should_stop...) vanno a engine.translate_texts().
    """
    unique = list(dict.fromkeys(texts))
    total = len(unique)

    if use_memory:
        found = lookup(unique, search, ready)
    else:
        found = from_scratch(unique)

    base = len(found.hits)
    if on_progress and base:
        on_progress(base, total)

    def progress(done: int, _engine_total: int):
        if on_progress:
            on_progress(base + done, total)

    if found.to_translate:
        result = engine.translate_texts(found.to_translate, on_progress=progress, **kwargs)
    else:
        result = BatchResult()

    result.translations.update(found.hits)
    result.from_memory = set(found.hits)
    result.ambiguous = set(found.ambiguous)
    result.memory_summary = found.summary() if use_memory else ''
    return result


def apply_to_items(items: list, found: MemoryLookup, on_change: Optional[Callable] = None, keep_codes: bool = True) -> list:
    """Scrive nelle righe le traduzioni trovate in memoria. Restituisce le righe ancora da tradurre.

    Righe con una sola traduzione nota -> 'tradotta'; con più traduzioni diverse -> 'da rivedere'.
    `on_change(riga)` viene chiamata prima di modificare (serve per l'annulla/ripeti).
    `keep_codes`: un codice interno che nella riga ha già una sua traduzione non torna all'originale.
    """
    from utils.constants import FLAG_PROGRESS, FLAG_TRANSLATED

    remaining = []
    for item in items:
        translation = found.hits.get(item.source)
        if translation is None:
            remaining.append(item)
            continue
        if keep_codes and translation == item.source and (item.translate or item.source) != item.source and is_code(item.source):
            continue
        if on_change:
            on_change(item)
        item.translate = translation
        item.flag = FLAG_PROGRESS if item.source in found.ambiguous or invented.fake_sim(item.source, translation) \
            else FLAG_TRANSLATED
    return remaining
