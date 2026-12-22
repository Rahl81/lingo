# -*- coding: utf-8 -*-

"""Motore di riserva: traduce le stringhe che il motore IA ha rifiutato (contenuti espliciti)."""

from typing import Callable, Optional

import engines
from engines import ai_config, http
from engines.ai_base import BatchResult, REFUSED


def translate_refused(result: BatchResult, primary_name: str = '',
                      should_stop: Optional[Callable[[], Optional[str]]] = None) -> Optional[str]:
    """Passa al motore di riserva le stringhe rifiutate. Restituisce un messaggio per il log (None = niente da dire).

    Le traduzioni ottenute restano 'da rivedere' (avviso), perché non vengono dal motore scelto.
    Se non c'è un motore di riserva utilizzabile le stringhe restano non tradotte, con il motivo.
    """
    refused = [t for t in result.failed if t in result.refused]   # nell'ordine d'arrivo
    if not refused:
        return None

    name = ai_config.fallback_engine()
    engine = engines.get_engine(name) if name else None
    if not engine or not engine.available or engine.name.lower() == (primary_name or '').lower():
        why = f'{REFUSED}; nessun motore di riserva utilizzabile (si sceglie nelle Opzioni, scheda Motori IA)'
        for text in refused:
            result.failed[text] = why
        return f'{len(refused)} stringhe rifiutate dal servizio e senza motore di riserva: non tradotte.'

    done = 0
    for text in refused:
        if http.cancel_event.is_set() or (should_stop and should_stop()):
            break
        response = engines.translate(engine.name, text)
        if response.status_code == http.CODICE_ANNULLATO:
            break
        if response.status_code != 200:
            result.failed[text] = f'{REFUSED}; anche il motore di riserva {engine.name} ha fallito: {response.text}'
            if response.status_code in (401, 403, 429):
                break   # chiave o blocco: inutile insistere con le altre
            continue
        result.translations[text] = response.text
        result.warnings[text] = [f'rifiutata dalla IA, tradotta con {engine.name}'] + list(response.warnings)
        del result.failed[text]
        done += 1
    return f'{len(refused)} stringhe rifiutate dalla IA: {done} tradotte con {engine.name} (da rivedere).'
