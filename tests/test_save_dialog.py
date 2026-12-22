# -*- coding: utf-8 -*-

import os

import pytest

from singletons.config import config
from singletons.state import app_state
from utils import functions


class FinestraFinta:
    """Sostituisce QFileDialog: registra la cartella/nome proposti e 'accetta' senza aprire nulla."""
    ultima = None

    class AcceptMode:
        AcceptSave = 1

    class DialogCode:
        Accepted = 1

    def __init__(self, filter=None, directory=''):
        FinestraFinta.ultima = directory
        self._dir = directory

    def setDefaultSuffix(self, s): pass
    def setAcceptMode(self, m): pass
    def setNameFilters(self, f): pass
    def exec(self): return 1
    def selectedFiles(self): return [self._dir + '.package']


class Pacchetto:
    def __init__(self, directory):
        self.directory = directory


class Archivio:
    def __init__(self, corrente=None, tutti=()):
        self.current_package = corrente
        self.packages = list(tutti)


@pytest.fixture
def finta(monkeypatch):
    monkeypatch.setattr(functions, 'QFileDialog', FinestraFinta)
    yield FinestraFinta


def test_il_nome_senza_cartella_parte_dalla_cartella_del_file_aperto(finta, monkeypatch, tmp_path):
    cartella = tmp_path / 'WW_Mod v1'
    cartella.mkdir()
    monkeypatch.setattr(app_state, 'packages_storage', Archivio(Pacchetto(str(cartella))), raising=False)
    config.set_value('temporary', 'directory', str(tmp_path))      # l'ultima cartella usata era un'altra
    functions.save_package('1_mod_ITA_IT')
    assert finta.ultima == os.path.join(str(cartella), '1_mod_ITA_IT')


def test_piu_pacchetti_senza_selezione_usa_il_primo(finta, monkeypatch, tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir(), b.mkdir()
    monkeypatch.setattr(app_state, 'packages_storage',
                        Archivio(None, [Pacchetto(str(a)), Pacchetto(str(b))]), raising=False)
    functions.save_package('translate_merged_ITA_IT')
    assert finta.ultima == os.path.join(str(a), 'translate_merged_ITA_IT')


def test_nulla_aperto_usa_l_ultima_cartella(finta, monkeypatch, tmp_path):
    monkeypatch.setattr(app_state, 'packages_storage', Archivio(), raising=False)
    config.set_value('temporary', 'directory', str(tmp_path))
    functions.save_xml('qualcosa')
    assert finta.ultima == os.path.join(str(tmp_path), 'qualcosa')


def test_percorso_completo_non_viene_toccato(finta, monkeypatch, tmp_path):
    monkeypatch.setattr(app_state, 'packages_storage', Archivio(Pacchetto(str(tmp_path))), raising=False)
    percorso = os.path.join(str(tmp_path), 'altra', 'x')
    functions.save_json(percorso)
    assert finta.ultima == percorso


def test_cartella_inesistente_ricade_sull_ultima(finta, monkeypatch, tmp_path):
    monkeypatch.setattr(app_state, 'packages_storage', Archivio(Pacchetto(str(tmp_path / 'sparita'))), raising=False)
    config.set_value('temporary', 'directory', str(tmp_path))
    functions.save_package('x')
    assert finta.ultima == os.path.join(str(tmp_path), 'x')
