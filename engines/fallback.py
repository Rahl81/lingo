# -*- coding: utf-8 -*-

"""Motore di riserva: traduce le stringhe che il motore IA ha rifiutato (contenuti espliciti)."""

from typing import Callable, Optional

import engines
from engines import ai_config, http
from engines.ai_base import BatchResult, refused_reason
from singletons.messages import msg


def usable_engine(primary_name: str = ''):
    """Il motore di riserva scelto nelle Opzioni, se puo' davvero servire; altrimenti None."""
    name = ai_config.fallback_engine()
    engine = engines.get_engine(name) if name else None
    if not engine or not engine.available or engine.name.lower() == (primary_name or '').lower():
        return None
    return engine


def translate_refused(result: BatchResult, primary_name: str = '',
                      should_stop: Optional[Callable[[], Optional[str]]] = None) -> Optional[str]:
    """Passa al motore di riserva le stringhe rifiutate. Restituisce un messaggio per il log (None = niente da dire).

    Le traduzioni ottenute restano 'da rivedere' (avviso), perché non vengono dal motore scelto.
    Se non c'è un motore di riserva utilizzabile le stringhe restano non tradotte, con il motivo.
    """
    refused = [t for t in result.failed if t in result.refused]   # nell'ordine d'arrivo
    if not refused:
        return None

    engine = usable_engine(primary_name)
    if engine is None:
        why = refused_reason() + '; ' + msg('no usable fallback engine (it is chosen in Options > AI engines)')
        for text in refused:
            result.failed[text] = why
        return msg('{} strings refused by the service and no fallback engine: not translated.', len(refused))

    done = 0
    for text in refused:
        if http.cancel_event.is_set() or (should_stop and should_stop()):
            break
        response = engines.translate(engine.name, text)
        if response.status_code == http.CODICE_ANNULLATO:
            break
        if response.status_code != 200:
            result.failed[text] = refused_reason() + '; ' + msg('the fallback engine {} failed too: {}', engine.label, response.text)
            if response.status_code in (401, 403, 429):
                break   # chiave o blocco: inutile insistere con le altre
            continue
        result.translations[text] = response.text
        result.warnings[text] = [msg('refused by the AI, translated with {}', engine.label)] + list(response.warnings)
        del result.failed[text]
        done += 1
    return msg('{} strings refused by the AI: {} translated with {} (to review).', len(refused), done, engine.label)
