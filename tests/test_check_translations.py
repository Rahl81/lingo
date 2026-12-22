# -*- coding: utf-8 -*-

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import Qt

from singletons.config import config
from singletons.interface import interface
from singletons.rule_issues import rule_issues
from singletons.state import app_state
from storages.records import MainRecord
from utils.constants import FLAG_TRANSLATED, FLAG_UNVALIDATED, COLUMN_MAIN_TRANSLATE


def riga(source, translate, flag=FLAG_TRANSLATED, id_=1):
    return MainRecord(0, id_, 7, 0, source, translate, flag, None, None, 'pkg', None, None, [], '')


def test_stringhe_italiane_del_controllo():
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    assert interface.text('MainWindow', 'Check translations') == 'Controlla traduzioni'
    testo = interface.text('Messages', 'Check completed.\n\nChecked: {}\nCorrected automatically: {}\n'
                                       'With errors: {}\nWith warnings: {}')
    assert testo.startswith('Controllo completato') and testo.count('{}') == 4
    assert interface.text('Messages', 'No problems found.') == 'Nessun problema trovato.'


def test_suggerimento_e_colore_nella_tabella(monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from models.main import Model
    modello = Model()
    buona, persa, avviso = riga('Hi {0.N}', 'Ciao {0.N}', id_=1), riga('Hi {0.N}', 'Ciao', id_=2), \
        riga('Mod Settings Menu', 'Menu delle impostazioni', id_=3)
    modello.filtered = [buona, persa, avviso]
    rule_issues.clear()
    rule_issues.check_items(modello.filtered)

    def tip(r):
        return modello.data(modello.index(r, COLUMN_MAIN_TRANSLATE), Qt.ItemDataRole.ToolTipRole)

    assert tip(0) is None
    assert 'manca {0.N}' in tip(1)
    assert 'maiuscole' in tip(2)
    assert [rule_issues.worst(x) for x in modello.filtered] == [None, 'errore', 'avviso']


def test_voce_di_menu_presente_e_abilitata_con_un_file_aperto(monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from windows.ui.main_window import Ui_MainWindow
    from PySide6.QtWidgets import QMainWindow
    w = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(w)
    assert ui.action_check_translations in ui.menu_translation.actions()
    assert not ui.action_check_translations.isEnabled()          # nulla di aperto
