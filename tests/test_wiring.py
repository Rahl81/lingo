# -*- coding: utf-8 -*-

import json
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

import engines
from engines import memory
from engines.ai_base import AiEngine, Completion
from singletons.state import app_state
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED, FLAG_PROGRESS, FLAG_TRANSLATED, FLAG_VALIDATED


def record(source, flag=FLAG_UNVALIDATED):
    return MainRecord(0, 1, 0, 0, source, '', flag, None, None, None, None, None, [], '')


class IaFinta(AiEngine):
    name = 'IaFinta'
    available = True

    def __init__(self):
        self.visti = []
        self.risposta = lambda k, v: 'IA:' + v

    def complete(self, system_prompt, user_message):
        inviati = json.loads(user_message)
        self.visti.extend(inviati.values())
        return Completion(200, json.dumps({k: self.risposta(k, v) for k, v in inviati.items()}), 5, 5, 'stop')


@pytest.fixture(scope='module')
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_apply_to_items_flag_e_righe_rimaste():
    righe = [record('Hello'), record('Kiss'), record('Nuovo')]
    trovate = memory.lookup(['Hello', 'Kiss', 'Nuovo'], lambda t: {'Hello': ['Ciao'], 'Kiss': ['Bacio', 'Bacetto']}.get(t, []),
                            lambda: True)
    toccate = []
    rimaste = memory.apply_to_items(righe, trovate, on_change=toccate.append)
    assert [r.source for r in rimaste] == ['Nuovo'] and len(toccate) == 2
    assert (righe[0].translate, righe[0].flag) == ('Ciao', FLAG_TRANSLATED)
    assert (righe[1].translate, righe[1].flag) == ('Bacio', FLAG_PROGRESS)     # più traduzioni note: da rivedere
    assert righe[2].translate == '' and righe[2].flag == FLAG_UNVALIDATED


def test_worker_ia_traduce_un_gruppo(qapp):
    import windows.translate_dialog as td
    ia = IaFinta()
    righe = [record('Hello {0.SimFirstName}'), record('World'), record('Dup'), record('Dup')]
    ia.risposta = lambda k, v: 'IA:' + v if v != 'World' else 'Mondo'
    w = td.AiBatchWorker(righe, ia)
    avvisi, errori = [], []
    w.signals.warning.connect(avvisi.append)
    w.signals.error.connect(errori.append)
    w.run()
    assert [r.translate for r in righe] == ['IA:Hello {0.SimFirstName}', 'Mondo', 'IA:Dup', 'IA:Dup']
    assert all(r.flag == FLAG_VALIDATED for r in righe)        # convalidate subito (opzione di serie)
    assert avvisi == [] and errori == [] and ia.visti.count('Dup') == 1


def test_worker_ia_segnaposto_persi_da_rivedere(qapp):
    import windows.translate_dialog as td
    ia = IaFinta()
    ia.risposta = lambda k, v: 'Ciao'      # perde sempre il segnaposto
    r = record('Hello {0.SimFirstName} my friend')
    w = td.AiBatchWorker([r], ia)
    avvisi = []
    w.signals.warning.connect(avvisi.append)
    w.run()
    assert r.flag == FLAG_PROGRESS and r.translate == 'Ciao {0.SimFirstName} Ciao' and 'Da rivedere' in avvisi[0]


def test_worker_ia_errore_del_servizio(qapp):
    import windows.translate_dialog as td

    class Giu(IaFinta):
        def complete(self, s, u):
            return Completion(401, 'Chiave non valida.')

    r = record('Hello')
    w = td.AiBatchWorker([r], Giu())
    errori = []
    w.signals.error.connect(errori.append)
    w.run()
    assert errori == ['Chiave non valida.'] and r.translate == '' and r.flag == FLAG_UNVALIDATED


def test_worker_ia_stop_dell_utente_nessun_errore(qapp):
    import windows.translate_dialog as td
    from engines.http import cancel_event
    ia = IaFinta()
    r = record('Hello')
    errori = []
    w = td.AiBatchWorker([r], ia)
    w.signals.error.connect(errori.append)
    cancel_event.set()
    try:
        w.run()
    finally:
        cancel_event.clear()
    assert errori == [] and ia.visti == [] and r.translate == ''


class FakeTable:
    def __init__(self):
        self.rinfrescata = 0

    def refresh(self):
        self.rinfrescata += 1

    def selected_items(self):
        return []


class FakeStorage:
    def __init__(self, righe):
        self.righe = righe

    def items(self, **k):
        return self.righe

    def find(self, key):
        class Pacchetto:
            modified = False

            def modify(self, *a):
                self.modified = True
        return self.__dict__.setdefault('_pacchetto', Pacchetto())


def test_finestra_usa_memoria_poi_il_motore_ia(qapp, monkeypatch):
    import windows.translate_dialog as td
    ia = IaFinta()
    monkeypatch.setitem(engines.ENGINES, 'iafinta', ia)
    monkeypatch.setattr(td.translator.__class__, 'engines', property(lambda self: ['IaFinta']))
    righe = [record('Hello'), record('Nuovo uno'), record('Nuovo due'), record('Gia validata', FLAG_VALIDATED)]
    monkeypatch.setattr(app_state, 'packages_storage', FakeStorage(righe), raising=False)
    monkeypatch.setattr(app_state, 'tableview', FakeTable(), raising=False)
    monkeypatch.setattr(memory, '_default_ready', lambda: True)
    monkeypatch.setattr(memory, '_default_search', lambda t: ['Ciao'] if t == 'Hello' else [])

    d = td.TranslateDialog()
    d.cb_api.addItems(['IaFinta'])
    d.cb_api.setCurrentText('IaFinta')
    d.rb_validated.setChecked(True)             # tutto tranne le già convalidate
    d.translate()
    d._TranslateDialog__pool.waitForDone()
    qapp.processEvents()

    assert righe[0].translate == 'Ciao' and righe[0].flag == FLAG_TRANSLATED      # dalla memoria
    assert [r.translate for r in righe[1:3]] == ['IA:Nuovo uno', 'IA:Nuovo due']  # dal motore
    assert all(r.flag == FLAG_VALIDATED for r in righe[1:3])    # dal motore: convalidate; quella dalla memoria resta "tradotta"
    assert righe[3].flag == FLAG_VALIDATED and righe[3].translate == ''             # esclusa dalla scelta
    assert ia.visti == ['Nuovo uno', 'Nuovo due']                                  # 'Hello' non è partita
    assert 'Memoria di traduzione: 1 trovate' in d.edt_log.toPlainText()


def test_finestra_tutto_in_memoria_non_chiama_il_motore(qapp, monkeypatch):
    import windows.translate_dialog as td
    ia = IaFinta()
    monkeypatch.setitem(engines.ENGINES, 'iafinta', ia)
    monkeypatch.setattr(td.translator.__class__, 'engines', property(lambda self: ['IaFinta']))
    righe = [record('Hello')]
    monkeypatch.setattr(app_state, 'packages_storage', FakeStorage(righe), raising=False)
    monkeypatch.setattr(app_state, 'tableview', FakeTable(), raising=False)
    monkeypatch.setattr(memory, '_default_ready', lambda: True)
    monkeypatch.setattr(memory, '_default_search', lambda t: ['Ciao'])

    d = td.TranslateDialog()
    d.cb_api.addItems(['IaFinta'])
    d.cb_api.setCurrentText('IaFinta')
    d.translate()
    d._TranslateDialog__pool.waitForDone()
    assert righe[0].translate == 'Ciao' and righe[0].flag == FLAG_TRANSLATED and ia.visti == []
    assert d.btn_translate.text() != 'Stop translate'      # nessun lavoro rimasto in sospeso
