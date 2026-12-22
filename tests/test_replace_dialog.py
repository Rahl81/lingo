# -*- coding: utf-8 -*-

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import windows.replace_dialog as rd
from singletons.state import app_state
from singletons.undo import undo
from utils.constants import FLAG_UNVALIDATED, FLAG_PROGRESS


class Riga:
    def __init__(self, testo, flag=FLAG_UNVALIDATED):
        self.translate = testo
        self.flag = flag


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dlg(app, monkeypatch):
    righe = [Riga('Deluso(a) dalla vita'), Riga('deluso(A) e Deluso'), Riga('Niente'), Riga('Tutto \\1 {M0.o}')]
    from types import SimpleNamespace
    monkeypatch.setattr(app_state, 'packages_storage', SimpleNamespace(items=lambda *a, **k: righe))
    monkeypatch.setattr(undo, 'wrap', lambda item: None)
    monkeypatch.setattr(undo, 'commit', lambda: None)
    messaggi = []
    monkeypatch.setattr(rd.QMessageBox, 'information', staticmethod(lambda *a, **k: messaggi.append(a[2])))
    d = rd.ReplaceDialog()
    d.righe, d.messaggi = righe, messaggi
    yield d
    d.deleteLater()


def esegui(d, cerca, sostituisci, maiuscole=False):
    d.cb_search.setEditText(cerca)
    d.cb_replace.setEditText(sostituisci)
    d.cb_case_sensitive.setChecked(maiuscole)
    d.replace_click()


def test_parentesi_e_graffe_si_sostituiscono_come_testo(dlg):
    esegui(dlg, 'Deluso(a)', 'Delus{M0.o}{F0.a}')
    assert dlg.righe[0].translate == 'Delus{M0.o}{F0.a} dalla vita' and dlg.righe[0].flag == FLAG_PROGRESS
    assert dlg.righe[1].translate == 'Delus{M0.o}{F0.a} e Deluso'          # maiuscole non contano: trova anche 'deluso(A)'; scrive come digitato
    assert dlg.righe[2].translate == 'Niente'
    assert any('2' in m for m in dlg.messaggi)                             # dice quante righe ha cambiato


def test_maiuscole_contano_e_barre_nella_sostituzione(dlg):
    esegui(dlg, 'Deluso(a)', 'X', maiuscole=True)
    assert dlg.righe[0].translate == 'X dalla vita' and dlg.righe[1].translate == 'deluso(A) e Deluso'
    esegui(dlg, 'Niente', 'a\\1b')                                            # la sostituzione non interpreta \1
    assert dlg.righe[2].translate == 'a\\1b'


def test_nessuna_corrispondenza_lo_dice(dlg):
    esegui(dlg, 'xyz', 'abc')
    assert len(dlg.messaggi) == 1 and 'Niente trovato' in dlg.messaggi[0] or 'Nothing found' in dlg.messaggi[0]
    assert dlg.righe[2].translate == 'Niente'
