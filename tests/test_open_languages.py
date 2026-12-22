# -*- coding: utf-8 -*-

"""Apertura dei pacchetti con più lingue: traduzione già presente (#25) e lingua originale mancante."""

import os

import pytest

from packer.dbpf import DbpfPackage
from packer.resource import ResourceID
from packer.stbl import Stbl
from singletons.config import config
from storages.container import Container

CODICI = {'ENG_US': 0x00, 'ITA_IT': 0x0B, 'RUS_RU': 0x12, 'FRE_FR': 0x07}


def crea(path, lingue):
    """lingue: {'ENG_US': {id: testo}, ...} -> pacchetto con un STBL per lingua (stessa base di istanza)."""
    with DbpfPackage.write(str(path)) as pkg:
        for locale, strings in lingue.items():
            rid = ResourceID(group=0x80000000, type=0x220557DA, instance=(CODICI[locale] << 56) | 0xAABBCCDDEEFF11)
            stbl = Stbl(rid)
            for sid, text in strings.items():
                stbl.add(sid, text)
            pkg.put(rid, stbl.binary)
    return str(path)


def apri(path):
    c = Container(path)
    return c, {sid: (src, dest) for (_rid, sid, src, dest, *_r) in c.open()}


@pytest.fixture
def mod(tmp_path):
    return crea(tmp_path / 'mod.package', {'ENG_US': {1: 'Hello', 2: 'Goodbye'}, 'ITA_IT': {1: 'Ciao vecchio'}})


def test_traduzione_gia_presente_viene_caricata_di_default(mod):
    c, righe = apri(mod)
    assert righe[1] == ('Hello', 'Ciao vecchio') and righe[2] == ('Goodbye', 'Goodbye')
    assert c.source_note is None


def test_opzione_ignora_traduzione_esistente(mod):
    config.set_value('translation', 'ignore_existing', True)
    c, righe = apri(mod)
    assert righe[1] == ('Hello', 'Hello') and righe[2] == ('Goodbye', 'Goodbye')     # si riparte dall'originale
    assert c.source_note is None


def test_ignora_non_cambia_i_file_senza_traduzione(tmp_path):
    config.set_value('translation', 'ignore_existing', True)
    c, righe = apri(crea(tmp_path / 'solo_inglese.package', {'ENG_US': {1: 'Hello'}}))
    assert righe == {1: ('Hello', 'Hello')}


def test_manca_la_lingua_originale_si_usa_un_altra_e_si_dice(tmp_path):
    c, righe = apri(crea(tmp_path / 'russo.package', {'RUS_RU': {1: 'Привет'}}))
    assert righe[1][0] == 'Привет'
    assert c.source_note == ('ENG_US', 'RUS_RU')


def test_solo_la_lingua_di_destinazione_usa_quella_e_lo_dice(tmp_path):
    c, righe = apri(crea(tmp_path / 'solo_it.package', {'ITA_IT': {1: 'Ciao'}}))
    assert righe[1][0] == 'Ciao' and c.source_note == ('ENG_US', 'ITA_IT')


def test_opzione_ignora_con_solo_destinazione_non_perde_il_testo(tmp_path):
    config.set_value('translation', 'ignore_existing', True)
    c, righe = apri(crea(tmp_path / 'solo_it.package', {'ITA_IT': {1: 'Ciao'}}))
    assert righe[1] == ('Ciao', 'Ciao')


def test_apertura_segnala_il_file_senza_lingua_originale(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from singletons.signals import window_signals
    from singletons.state import app_state
    from storages.packages import PackagesStorage

    class DizionariFinti:
        loaded = True

        def search(self, **k):
            return []
    monkeypatch.setattr(app_state, 'dictionaries_storage', DizionariFinti(), raising=False)
    config.set_value('interface', 'language', 'it_IT')
    from singletons.interface import interface
    interface.reload()
    messaggi = []
    window_signals.message.connect(messaggi.append)
    try:
        PackagesStorage().load([crea(tmp_path / 'russo.package', {'RUS_RU': {1: 'Привет'}})])
    finally:
        window_signals.message.disconnect(messaggi.append)
    assert len(messaggi) == 1
    assert 'russo.package' in messaggi[0] and 'ENG_US' in messaggi[0] and 'RUS_RU' in messaggi[0] and 'Opzioni' in messaggi[0]
