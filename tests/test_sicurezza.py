# -*- coding: utf-8 -*-
"""File e dati costruiti apposta per fare danni: non devono bloccare il programma, riempire la memoria, far uscire
credenziali o password."""

import struct
import zlib

import pytest
from PySide6.QtWidgets import QApplication

import packer
from engines import credentials, network, proxy_secret
from packer import BadFile, safe_decompress
from packer.dbpf import DbpfPackage, decode_ref_pack
from packer.stbl import Stbl
from singletons.config import config
from storages.packages import foreign_network_path
from utils import winpaths


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_tabella_che_dichiara_miliardi_di_voci_viene_rifiutata_subito():
    data = b'STBL' + struct.pack('<HBQ', 5, 0, 2 ** 63) + b'\0\0' + struct.pack('<I', 0)
    with pytest.raises(BadFile):
        Stbl(None, data).strings


def test_tabella_normale_si_legge_ancora():
    voce = struct.pack('<IBH', 7, 0, 4) + b'ciao'
    data = b'STBL' + struct.pack('<HBQ', 5, 0, 1) + b'\0\0' + struct.pack('<I', 5) + voce
    assert Stbl(None, data).strings == {7: 'ciao'}


def test_bomba_di_compressione_fermata(monkeypatch):
    bomba = zlib.compress(b'\0' * (3 * 1024 * 1024))
    monkeypatch.setattr(packer, 'MAX_UNPACKED', 1024 * 1024)
    with pytest.raises(BadFile):
        safe_decompress(bomba)
    assert safe_decompress(zlib.compress(b'ciao')) == b'ciao'
    with pytest.raises(zlib.error):
        safe_decompress(zlib.compress(b'ciao' * 100)[:10])


def test_refpack_che_chiede_gigabyte_viene_rifiutato():
    with pytest.raises(BadFile):
        decode_ref_pack(bytes([0x80, 0xFB]) + (3 * 1024 ** 3).to_bytes(4, 'big'))


def test_indice_piu_grande_del_file_viene_rifiutato(tmp_path):
    header = bytearray(96)
    header[0:4] = b'DBPF'
    header[4:12] = struct.pack('<II', 2, 1)
    header[36:40] = struct.pack('<I', 0xFFFFFFF0)          # numero di voci
    header[64:68] = struct.pack('<I', 96)                  # posizione dell'indice
    p = tmp_path / 'finto.package'
    p.write_bytes(bytes(header) + struct.pack('<I', 0))
    with pytest.raises(BadFile):
        DbpfPackage(str(p)).search_stbl()


def test_percorsi_di_rete_estranei_rifiutati():
    qui = r'C:\mod\elenco.xml'
    assert foreign_network_path(r'\\cattivo\share\a.package', qui)
    assert foreign_network_path('//cattivo/share/a.package', qui)
    assert not foreign_network_path(r'C:\mod\a.package', qui)
    assert not foreign_network_path(r'sub\a.package', qui)
    assert not foreign_network_path(r'\\casa\mod\a.package', r'\\casa\mod\elenco.xml')   # stessa condivisione dell'elenco


@pytest.fixture
def proxy_config():
    vecchi = {k: config.value('proxy', k) for k in ('mode', 'url')}
    yield
    for k, v in vecchi.items():
        config.set_value('proxy', k, v)
    credentials.delete_key(credentials.KEY_PROXY)


def test_password_del_proxy_fuori_dalla_configurazione(proxy_config):
    assert proxy_secret.store('http://mario:segreta@proxy:8080')
    assert config.value('proxy', 'url') == 'http://mario@proxy:8080'
    assert credentials.get_key(credentials.KEY_PROXY) == 'segreta'
    s = network.make_session(network.PROXY_MANUAL, config.value('proxy', 'url'))
    assert s.proxies['https'] == 'http://mario:segreta@proxy:8080'
    assert proxy_secret.url_for_display() == 'http://mario:••••@proxy:8080'
    assert proxy_secret.store(proxy_secret.url_for_display())          # salvare i puntini non cambia la password
    assert credentials.get_key(credentials.KEY_PROXY) == 'segreta'
    assert proxy_secret.store('http://proxy:8080')                      # tolta dall'indirizzo: si cancella
    assert not credentials.has_key(credentials.KEY_PROXY)


def test_password_vecchia_in_chiaro_viene_spostata(proxy_config, monkeypatch):
    monkeypatch.setattr(config, 'save', lambda: None)
    config.set_value('proxy', 'url', 'mario:p@ss@proxy:8080')
    assert proxy_secret.migrate_plaintext_password()
    assert 'p@ss' not in config.value('proxy', 'url')
    assert credentials.get_key(credentials.KEY_PROXY) == 'p@ss'
    assert not proxy_secret.migrate_plaintext_password()


def test_errore_del_proxy_non_mostra_la_password():
    assert 'segreta' not in proxy_secret.hide('http://mario:segreta@proxy:8080')


def test_programmi_di_windows_con_percorso_completo():
    import os
    if os.name != 'nt':
        pytest.skip('solo Windows')
    for p in (winpaths.system32('tasklist'), winpaths.system32('cmd'), winpaths.powershell(), winpaths.explorer()):
        assert os.path.isabs(p) and os.path.isfile(p)
