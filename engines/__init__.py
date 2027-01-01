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
from engines import obey
from singletons.messages import msg
from engines.placeholders import extract_placeholders, insert_placeholders, check_placeholders, repair_placeholders, repair_entities

# Ordine = ordine mostrato nell'interfaccia
ENGINES: Dict[str, TranslationEngine] = {
    e.name.lower(): e for e in (GoogleEngine(), MyMemoryEngine(), DeepLEngine(), OpenAICompatEngine(), ClaudeEngine())
}


def available_engines() -> List[str]:
    return [e.name for e in ENGINES.values() if e.available]


def engine_label(name: str) -> str:
    """Nome da mostrare per un motore (es. 'Ollama' per 'OpenAI-compatibile' quando il servizio scelto è Ollama)."""
    engine = get_engine(name)
    return engine.label if engine else name


def get_engine(name: str) -> Optional[TranslationEngine]:
    return ENGINES.get((name or '').lower())


def _obey_retry(text: str, response: Response, again) -> Response:
    """Se il motore ha perso un codice, un simbolo, un numero o un termine del glossario si riprova in altri modi.

    `again(testo)` richiama il motore. Resta la prima risposta (con gli avvisi) se nemmeno a pezzi si riesce.
    """
    def faults(value):
        return check_placeholders(text, value) + obey.problems(text, value, tags=False)

    if not faults(response.text) and not obey.lost_numbers(text, response.text):
        return response

    if not check_placeholders(text, response.text) and obey.missing_terms(text, response.text):
        second = again(obey.with_terms(text))           # con i termini del glossario già scritti nella frase
        if second.status_code != 200 or obey.echoed(text, second.text):
            return Response(200, response.text, tuple(faults(response.text)))
        value = polish(text, second.text)
        if not faults(value):
            return Response(200, value)

    def pieces(words):
        values = []
        for word in words:
            answer = again(word)
            if answer.status_code != 200:
                return None
            values.append(match_case(word, answer.text))
        return values

    whole = obey.translate_pieces(text, pieces)
    if whole is not None:
        whole = polish(text, whole)
        if len(faults(whole)) < len(faults(response.text)) or not faults(whole):
            note = [msg('translated in pieces to keep the codes: check the sentence')] if obey.many_pieces(text) else []
            return Response(200, whole, tuple(faults(whole) + note))
    return Response(200, response.text, tuple(faults(response.text)))


def _inside_genders(text: str, ask) -> Response:
    """Traduttori automatici: i tag di genere per loro sono codici, quindi si traduce una frase alla volta."""
    done = {}
    for match in obey.GENDER_WORDS.finditer(text):
        words = match.group(2)
        if words not in done:
            answer = ask(words)
            if answer.status_code != 200:
                return answer
            done[words] = answer.text
    value = obey.GENDER_WORDS.sub(lambda m: '{%s.%s}' % (m.group(1), done[m.group(2)]), text)
    return Response(200, value, tuple(check_placeholders(text, value)))


def polish(text: str, value: str) -> str:
    """Correzioni certe: tag di genere, simboli, maiuscole, poi i segnaposto."""
    from engines.rules import fix_text
    return repair_placeholders(text, repair_entities(text, match_case(text, fix_text(text, value))))


def translate(engine_name: str, text: str, enforce: bool = True) -> Response:
    """Sostituisce i segnaposto, chiama il motore e rimette i segnaposto. Motore sconosciuto = Google.

    `enforce` = False: solo per più righe unite in una richiesta (chi chiama controlla poi riga per riga).
    """
    engine = get_engine(engine_name) or ENGINES['google']
    decided = obey.without_engine(text) if enforce else None
    if decided is not None:
        return Response(200, decided)

    if not engine.protects_placeholders:
        # Motori IA: vedono il testo com'è; a farli obbedire ci pensa già translate_texts()
        response = engine.translate(text)
        if response.status_code != 200:
            return response
        value = polish(text, response.text)
        return Response(200, value, tuple(response.warnings) or tuple(check_placeholders(text, value) + obey.problems(text, value)))

    def ask(value: str) -> Response:
        modified_text, placeholders = extract_placeholders(value)
        answer = engine.translate(modified_text.replace('\\n', "\n"))
        if answer.status_code != 200:
            return answer
        return Response(200, insert_placeholders(answer.text.replace("\n", '\\n'), placeholders))

    if obey.only_genders(text):
        return _inside_genders(text, ask)
    response = ask(text)
    if response.status_code != 200:
        return response
    response = Response(200, polish(text, response.text))
    if enforce:
        checked = _obey_retry(text, response, ask)
        # per Google e simili i tag sono codici: riprovare non cambia niente, quindi si segnala soltanto
        return Response(200, checked.text, tuple(checked.warnings) + tuple(obey.english_in_tags(text, checked.text)))
    return Response(200, response.text, tuple(check_placeholders(text, response.text)))
