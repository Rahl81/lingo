# -*- coding: utf-8 -*-
"""Chiudere il programma mentre lavora in sottofondo: prima di uscire si aspettano i lavori, altrimenti Qt va in errore."""

import time

import pytest
from PySide6.QtWidgets import QApplication

from utils import mod_scan as ms
from windows import scan_dialog, update_glue


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def test_uscita_durante_il_controllo_aggiornamenti(app, monkeypatch):
    monkeypatch.setattr(update_glue.updater, 'check', lambda: time.sleep(0.6))
    worker = update_glue.CheckWorker()
    update_glue._keep(worker)
    worker.start()
    update_glue.stop_threads()
    assert worker.isFinished()


def test_uscita_durante_lo_scaricamento(app, monkeypatch):
    def scarica(release, progress, stop):
        while not stop():
            time.sleep(0.02)
        return None, 'fermato'
    monkeypatch.setattr(update_glue.updater, 'download', scarica)
    worker = update_glue.DownloadWorker(None)
    update_glue._keep(worker)
    worker.start()
    prima = time.monotonic()
    update_glue.stop_threads()
    assert worker.isFinished() and time.monotonic() - prima < 5


def test_uscita_durante_la_scansione(app, monkeypatch):
    monkeypatch.setattr(scan_dialog.ms, 'scan_folder', lambda *a, cancelled=None, **k: (time.sleep(0.5), [])[1])
    d = scan_dialog.ScanDialog()
    worker = scan_dialog.ScanWorker('', '', '', False)
    d._ScanDialog__worker = worker
    worker.start()
    d.finish_scan()
    assert worker.isFinished()
    d._ScanDialog__worker = None


def test_la_scansione_si_ferma_anche_mentre_cerca_i_file(tmp_path, monkeypatch):
    for i in range(5):
        (tmp_path / f'c{i}').mkdir()
        (tmp_path / f'c{i}' / 'a_ITA_IT.package').write_bytes(b'')
    assert len(ms.find_packages(str(tmp_path))) == 5
    assert ms.find_packages(str(tmp_path), True, lambda: True) == []
    letti = []
    monkeypatch.setattr(ms, '_read_tables', lambda path, dest: letti.append(path) or {})
    ms.build_translation_index(['a', 'b'], 'ITA_IT', lambda: True)
    assert letti == []
