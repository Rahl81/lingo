# -*- coding: utf-8 -*-

import os
import shutil

import pytest

from packer.dbpf import DbpfPackage
from packer.resource import ResourceID
from packer.stbl import Stbl
from singletons.config import config
from utils.verify import verify_package
from test_open_languages import crea, CODICI


def istanza(codice, base=0xAABBCCDDEEFF11):
    return (codice << 56) | base


def test_pacchetto_corretto_non_da_problemi(tmp_path):
    p = crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello'}, 'ITA_IT': {1: 'Ciao', 2: 'Due'}})
    atteso = {(0x80000000, istanza(0x0B)): 2}
    assert verify_package(p, atteso, 'ITA_IT') == []


def test_file_mancante_vuoto_o_non_dbpf(tmp_path):
    assert 'non esiste' in verify_package(str(tmp_path / 'no.package'))[0]
    vuoto = tmp_path / 'v.package'
    vuoto.write_bytes(b'')
    assert 'vuoto' in verify_package(str(vuoto))[0]
    sporco = tmp_path / 's.package'
    sporco.write_bytes(b'x' * 500)
    assert 'DBPF' in verify_package(str(sporco))[0]


def test_pacchetto_troncato_non_blocca(tmp_path):
    p = crea(tmp_path / 'a.package', {'ITA_IT': {1: 'Ciao'}})
    dati = open(p, 'rb').read()
    (tmp_path / 't.package').write_bytes(dati[:len(dati) // 2])
    problemi = verify_package(str(tmp_path / 't.package'), None, 'ITA_IT')
    assert problemi and isinstance(problemi[0], str)


def test_lingua_di_destinazione_sbagliata(tmp_path):
    p = crea(tmp_path / 'a.package', {'ENG_US': {1: 'Hello'}})
    problemi = verify_package(p, None, 'ITA_IT')
    assert any('lingua di destinazione ITA_IT' in x for x in problemi)


def test_stringhe_perse_o_tabella_mancante(tmp_path):
    p = crea(tmp_path / 'a.package', {'ITA_IT': {1: 'Ciao'}})
    chiave = (0x80000000, istanza(0x0B))
    assert any('1 stringhe invece di 5' in x for x in verify_package(p, {chiave: 5}, 'ITA_IT'))
    assert any('manca la tabella' in x for x in verify_package(p, {(0x80000000, istanza(0x0B, 0x1)): 1}, 'ITA_IT'))


def test_tabella_doppia_con_gruppi_diversi(tmp_path):
    path = str(tmp_path / 'd.package')
    with DbpfPackage.write(path) as pkg:
        for gruppo in (0x80000000, 0x00000000):
            rid = ResourceID(group=gruppo, type=0x220557DA, instance=istanza(0x0B))
            s = Stbl(rid)
            s.add(1, 'Ciao')
            pkg.put(rid, s.binary)
    assert any('compare 2 volte' in x for x in verify_package(path, None, 'ITA_IT'))


# --- giro completo: apre un mod, salva, verifica (e finalizza)
@pytest.fixture
def storage(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from singletons.state import app_state
    from storages.packages import PackagesStorage

    class DizionariFinti:
        loaded = True

        def search(self, **k):
            return []
    monkeypatch.setattr(app_state, 'dictionaries_storage', DizionariFinti(), raising=False)
    st = PackagesStorage()
    monkeypatch.setattr(app_state, 'packages_storage', st, raising=False)
    return st


def messaggi_durante(funzione):
    from singletons.signals import window_signals
    visti = []
    window_signals.message.connect(visti.append)
    try:
        funzione()
    finally:
        window_signals.message.disconnect(visti.append)
    return visti


def test_salvataggio_vero_passa_la_verifica_e_tace(storage, tmp_path):
    mod = crea(tmp_path / 'mod.package', {'ENG_US': {1: 'Hello', 2: 'Bye'}})
    storage.load([mod])
    for i in storage.items():
        i.translate = 'IT ' + i.source
    uscita = str(tmp_path / 'out.package')
    assert messaggi_durante(lambda: storage.save(uscita)) == []
    # riletto davvero: lingua italiana e due stringhe
    with DbpfPackage.read(uscita) as pkg:
        ids = list(pkg.search_stbl())
        assert [r.language for r in ids] == ['ITA_IT']
        assert Stbl(rid=ids[0], value=pkg[ids[0]].content).strings == {1: 'IT Hello', 2: 'IT Bye'}


def test_finalizzazione_vera_passa_la_verifica(storage, tmp_path):
    mod = crea(tmp_path / 'mod.package', {'ENG_US': {1: 'Hello'}, 'ITA_IT': {1: 'Vecchio'}})
    storage.load([mod])
    storage.items()[0].translate = 'Nuovo'
    uscita = str(tmp_path / 'final.package')
    assert messaggi_durante(lambda: storage.finalize(mod, uscita)) == []
    with DbpfPackage.read(uscita) as pkg:
        langs = sorted(r.language for r in pkg.search_stbl())
        assert langs == ['ENG_US', 'ITA_IT']          # l'originale resta, la traduzione è aggiornata


def test_problema_dopo_il_salvataggio_avvisa_l_utente(storage, tmp_path, monkeypatch):
    mod = crea(tmp_path / 'mod.package', {'ENG_US': {1: 'Hello'}})
    storage.load([mod])
    config.set_value('interface', 'language', 'it_IT')
    from singletons.interface import interface
    interface.reload()
    import storages.packages as sp
    monkeypatch.setattr(sp, 'verify_package', lambda *a, **k: ['tabella persa'])
    visti = messaggi_durante(lambda: storage.save(str(tmp_path / 'out.package')))
    assert len(visti) == 1 and 'tabella persa' in visti[0] and 'README' in visti[0] and 'salvato' in visti[0]


def test_verifica_che_si_rompe_non_rovina_il_salvataggio(storage, tmp_path, monkeypatch):
    mod = crea(tmp_path / 'mod.package', {'ENG_US': {1: 'Hello'}})
    storage.load([mod])
    import storages.packages as sp
    monkeypatch.setattr(sp, 'verify_package', lambda *a, **k: 1 / 0)
    out = str(tmp_path / 'out.package')
    visti = messaggi_durante(lambda: storage.save(out))
    assert os.path.getsize(out) > 0 and len(visti) == 1
