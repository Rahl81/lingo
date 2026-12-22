# -*- coding: utf-8 -*-

"""Testi standard di Qt (menu Annulla/Taglia/Copia/Incolla delle caselle, ecc.) nella lingua dell'interfaccia.

Qt ha le traduzioni pronte (file qtbase_xx.qm dentro PySide6): basta caricare quella giusta.
"""

import os

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

import PySide6

from singletons.interface import interface


def translation_folders():
    folders = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
               os.path.join(os.path.dirname(PySide6.__file__), 'translations')]
    return [f for f in folders if f and os.path.isdir(f)]


def install(app=None, code=None):
    """Carica la traduzione di Qt per la lingua dell'interfaccia. Restituisce il traduttore (o None se non c'e')."""
    app = app or QApplication.instance()
    code = code or interface.code or ''
    if not code or code.lower().startswith('en'):
        return None
    locale = QLocale(code)
    for folder in translation_folders():
        translator = QTranslator(app)
        if translator.load(locale, 'qtbase', '_', folder):
            app.installTranslator(translator)
            return translator
    return None
