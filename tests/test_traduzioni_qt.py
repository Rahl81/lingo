# -*- coding: utf-8 -*-
"""Menu standard di Qt (caselle di testo) nella lingua dell'interfaccia."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication, QLineEdit


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_menu_della_casella_in_italiano(app):
    from utils import qt_translations
    translator = qt_translations.install(app, 'it_IT')
    try:
        assert translator is not None
        assert QCoreApplication.translate('QWidgetTextControl', 'Select All') == 'Seleziona tutto'
        edit = QLineEdit()
        menu = edit.createStandardContextMenu()
        testi = ' '.join(a.text() for a in menu.actions())
        assert 'Seleziona tutto' in testi and 'Select All' not in testi
    finally:
        app.removeTranslator(translator)


def test_inglese_non_carica_nulla(app):
    from utils import qt_translations
    assert qt_translations.install(app, 'en_US') is None


def test_titolo_dell_intestazione_senza_menu(app):
    from PySide6.QtCore import Qt
    from widgets.headerbar import QHeaderBar
    bar = QHeaderBar()
    assert bar.lbl_title.contextMenuPolicy() == Qt.ContextMenuPolicy.NoContextMenu
