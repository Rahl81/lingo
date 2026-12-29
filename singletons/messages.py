# -*- coding: utf-8 -*-

"""Messaggi dei motori nella lingua dell'interfaccia.

I testi si scrivono in inglese (è la chiave) e le traduzioni stanno in prefs/interface/*.xml, contesto 'Engines'.
"""

from singletons.interface import interface

CONTEXT = 'Engines'


def msg(text: str, *args, **kwargs) -> str:
    """Il testo tradotto, con {} o {nome} riempiti. Una traduzione con i segnaposto sbagliati non ferma il programma."""
    translated = interface.text(CONTEXT, text)
    if not args and not kwargs:
        return translated
    try:
        return translated.format(*args, **kwargs)
    except (IndexError, KeyError, ValueError):
        return text.format(*args, **kwargs)
