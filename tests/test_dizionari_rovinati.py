# -*- coding: utf-8 -*-
"""Un dizionario .dct rovinato (per esempio tutto a zero dopo un arresto del PC) non deve bloccare gli altri."""

import pytest
from PySide6.QtWidgets import QApplication

from storages.dictionaries import DictionariesStorage


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def _prepara(tmp_path):
    st = DictionariesStorage()
    st.directory = str(tmp_path)
    return st


def test_file_a_zero_e_testo_casuale_sono_illeggibili(tmp_path, app):
    (tmp_path / 'zeri.dct').write_bytes(b'\0' * 180)
    (tmp_path / 'testo.dct').write_bytes(b'questo non e un dizionario')
    (tmp_path / 'vuoto.dct').write_bytes(b'')
    for nome in ('zeri', 'testo', 'vuoto'):
        with pytest.raises(Exception):
            DictionariesStorage.read_file(str(tmp_path / f'{nome}.dct'))


def test_il_caricamento_salta_i_rovinati_e_finisce(tmp_path, app):
    (tmp_path / 'a_zeri.dct').write_bytes(b'\0' * 180)
    (tmp_path / 'b_vuoto.dct').write_bytes(b'')
    st = _prepara(tmp_path)
    st.load()
    assert st.loaded is True
    assert sorted(st.damaged) == ['a_zeri.dct', 'b_vuoto.dct']


def test_un_dizionario_buono_si_carica_anche_con_uno_rotto(tmp_path, app):
    st = _prepara(tmp_path)
    st.directory = str(tmp_path)
    (tmp_path / 'z_rotto.dct').write_bytes(b'\0' * 50)
    st.load()                      # solo il file rotto: non solleva eccezioni
    assert st.damaged == ['z_rotto.dct']
