# -*- coding: utf-8 -*-

"""Aiuto per i test: apre davvero la finestra della traduzione con righe e motore finti e aspetta che finisca."""

import time
from types import SimpleNamespace

from packer.resource import ResourceID
from singletons.state import app_state
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED


def nuova_riga(n, source, flag=FLAG_UNVALIDATED):
    rid = ResourceID(group=0x80000000, type=0x220557DA, instance=1)
    return MainRecord(n, n, rid.instance, rid.group, source, source, flag, rid, rid, 'pkg', None, None, (n,) * 4, '')


class Pacchetti:
    def __init__(self, righe):
        self.righe = righe

    def items(self, **k):
        return self.righe

    def find(self, key):
        return SimpleNamespace(modified=False, modify=lambda *a: None)


def aspetta(finestra, secondi=10.0):
    from PySide6.QtWidgets import QApplication
    fine = time.monotonic() + secondi
    while time.monotonic() < fine:
        QApplication.processEvents()
        if not finestra._TranslateDialog__translating:
            return
        time.sleep(0.005)
    raise AssertionError('la traduzione non è finita')


def apri_finestra(monkeypatch, righe, selezione=None):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import windows.translate_dialog as td
    monkeypatch.setattr(app_state, 'packages_storage', Pacchetti(righe), raising=False)
    monkeypatch.setattr(app_state, 'tableview', SimpleNamespace(
        selected_items=lambda: righe if selezione is None else selezione, refresh=lambda: None), raising=False)
    return td, td.TranslateDialog()


def traduci_dal_tasto_destro(monkeypatch, testi, risposte):
    """(righe, registro come testo, registro come html) dopo 'Traduci' dal tasto destro su tutte le righe."""
    import windows.main_window as mw
    righe = [nuova_riga(i, s) for i, s in enumerate(testi, 1)]
    td, finestra = apri_finestra(monkeypatch, righe)
    monkeypatch.setattr(td.translator, 'translate', lambda motore, testo: risposte[testo], raising=False)

    def exec_():
        finestra.showEvent(None)
        finestra.translate(from_scratch=True)
        aspetta(finestra)
    finestra.exec = exec_
    monkeypatch.setattr(td.QTimer, 'singleShot', lambda *a: None)       # la fa partire exec_ qui sopra
    mw.MainWindow.translate(SimpleNamespace(tableview=app_state.tableview, translate_dialog=finestra))
    return righe, finestra.edt_log.toPlainText(), finestra.edt_log.toHtml()
