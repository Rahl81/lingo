# -*- coding: utf-8 -*-

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from singletons.config import ConfigManager, config
from test_scan_dialog import aspetta, cartella, ultimo_elenco_di_prova      # noqa: F401 (fixture)
from windows import scan_dialog as sd
from windows.splash_dialog import SplashDialog


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


class FintaScansione(QObject):
    scan_progress = Signal(int, int, str)
    scan_finished = Signal(bool)
    fermata = False

    def stop_scan(self):
        self.fermata = True


def segnali(splash):
    arrivati = []
    splash.ready.connect(lambda: arrivati.append('apri'))
    splash.closed.connect(lambda: arrivati.append('chiudi'))
    return arrivati


def test_attiva_di_serie():
    assert ConfigManager.DEFAULTS['scan']['on_start'] is True


def test_avanzamento_e_apertura_a_fine_scansione(app):
    scan = FintaScansione()
    splash = SplashDialog(scan, min_seconds=0)
    arrivati = segnali(splash)
    scan.scan_progress.emit(3, 10, 'x/mod.package')
    assert splash.progress.value() == 3 and splash.progress.maximum() == 10
    assert '(30%)' in splash.lbl_status.text() and 'Rahl81' in splash.lbl_author.text()
    scan.scan_finished.emit(False)
    app.processEvents()
    assert arrivati == ['apri']


def test_salta_apre_senza_fermare_la_scansione(app):
    scan = FintaScansione()
    splash = SplashDialog(scan, min_seconds=0)
    arrivati = segnali(splash)
    splash.btn_skip.click()
    scan.scan_finished.emit(False)
    app.processEvents()
    assert arrivati == ['apri'] and not scan.fermata      # una volta sola, e la scansione va avanti


def test_la_x_ferma_tutto_e_non_apre(app):
    scan = FintaScansione()
    splash = SplashDialog(scan, min_seconds=0)
    arrivati = segnali(splash)
    splash.cancel()
    assert arrivati == ['chiudi'] and scan.fermata


def test_scansione_vera_senza_aprire_la_finestra(app, cartella, monkeypatch):    # noqa: F811
    monkeypatch.setattr(sd, 'CACHE_FILE', str(cartella / 'cache.json'))
    monkeypatch.setattr(sd, 'MARKS_FILE', str(cartella / 'marks.json'))
    monkeypatch.setattr(config, 'save', lambda: None)
    config.set_value('scan', 'folder', str(cartella))
    dialog = sd.ScanDialog()
    finite = []
    dialog.scan_finished.connect(finite.append)
    assert dialog.start_background_scan()
    aspetta(app, dialog)
    assert finite == [False] and not dialog.isVisible()


def test_senza_cartella_non_parte(app, tmp_path, monkeypatch):
    monkeypatch.setattr(sd, 'MARKS_FILE', str(tmp_path / 'marks.json'))
    config.set_value('scan', 'folder', str(tmp_path / 'non_esiste'))
    assert not sd.ScanDialog().start_background_scan()
