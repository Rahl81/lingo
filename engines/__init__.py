# -*- coding: utf-8 -*-

"""Motori di traduzione. Per aggiungerne uno: nuova classe in engines/ e voce in ENGINES."""

from typing import Dict, List, Optional

from engines.base import TranslationEngine, Response
from engines.google import GoogleEngine
from engines.mymemory import MyMemoryEngine
from engines.deepl import DeepLEngine
from engines.openai_compat import OpenAICompatEngine
from engines.claude import ClaudeEngine
from engines.casing import match_case
from engines.placeholders import extract_placeholders, insert_placeholders, check_placeholders, repair_placeholders, repair_entities

# Ordine = ordine mostrato nell'interfaccia
ENGINES: Dict[str, TranslationEngine] = {
    e.name.lower(): e for e in (GoogleEngine(), MyMemoryEngine(), DeepLEngine(), OpenAICompatEngine(), ClaudeEngine())
}


def available_engines() -> List[str]:
    return [e.name for e in ENGINES.values() if e.available]


def get_engine(name: str) -> Optional[TranslationEngine]:
    return ENGINES.get((name or '').lower())


def translate(engine_name: str, text: str) -> Response:
    """Sostituisce i segnaposto, chiama il motore e rimette i segnaposto. Motore sconosciuto = Google."""
    engine = get_engine(engine_name) or ENGINES['google']

    if not engine.protects_placeholders:
        # Motori IA: vedono il testo com'è; si controlla soltanto che i segnaposto tornino identici
        response = engine.translate(text)
        if response.status_code != 200:
            return response
        from engines.rules import fix_text
        # Come nel percorso a gruppi: prima i tag di genere e le maiuscole, poi il ripristino dei segnaposto
        value = repair_entities(text, match_case(text, fix_text(text, response.text)))    # &amp; & simili: in silenzio
        repaired = repair_placeholders(text, value)
        notes = ['il modello aveva modificato un segnaposto: ripristinato, controlla la frase'] if repaired != value else []
        return Response(200, repaired, tuple(response.warnings) or tuple(check_placeholders(text, repaired)) + tuple(notes))

    modified_text, placeholders = extract_placeholders(text)
    modified_text = modified_text.replace('\\n', "\n")

    response = engine.translate(modified_text)
    if response.status_code != 200:
        return response

    translated_text = response.text.replace("\n", '\\n')
    from engines.rules import fix_text
    translated_text = match_case(text, fix_text(text, insert_placeholders(translated_text, placeholders)))
    translated_text = repair_placeholders(text, translated_text)    # &amp; decodificato da Google & simili

    return Response(response.status_code, translated_text, tuple(check_placeholders(text, translated_text)))
