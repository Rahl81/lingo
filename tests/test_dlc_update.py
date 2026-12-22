# -*- coding: utf-8 -*-

import os

import pytest

from utils import dlc_update as d

XML = """<?xml version='1.0' encoding='utf-8'?>
<DiPManifest version="4.0"><gameTitles>
<gameTitle locale="en_US">The Sims™ 4 Test Kit</gameTitle>
<gameTitle locale="it_IT">The Sims™ 4 Kit Prova</gameTitle>
<gameTitle locale="xx">scartato</gameTitle>
</gameTitles></DiPManifest>"""

INI = '[EP01]\r\nCode = SIMS4.OFF.SOLP.0x1\r\nName_en_US = Uno\r\n\r\n'


@pytest.fixture
def gioco(tmp_path):
    g = tmp_path / 'gioco'
    for code in ('EP01', 'SP50', 'SP51', 'Data', 'Game'):
        (g / code).mkdir(parents=True)
    for code in ('EP01', 'SP50'):
        cartella = g / '__Installer' / 'DLC' / code / '__Installer'
        cartella.mkdir(parents=True)
        (cartella / 'installerdata.xml').write_text(XML, encoding='utf-8')
    ini = tmp_path / 'dlc.ini'
    ini.write_bytes(INI.encode('utf-8'))
    return str(g), str(ini)


def test_trova_i_pacchetti_installati_e_mancanti(gioco):
    g, ini = gioco
    assert d.installed_packs(g) == ['EP01', 'SP50', 'SP51']       # Data e Game non sono pacchetti
    assert d.missing_packs(g, ini) == ['SP50', 'SP51']


def test_aggiunge_solo_quelli_con_nome_e_non_tocca_il_resto(gioco):
    g, ini = gioco
    r = d.update_dlc_ini(g, ini)
    assert r.added == ['SP50'] and r.skipped[0][0] == 'SP51'        # SP51 non ha dati dell'installer
    nuovo = open(ini, 'rb').read().decode('utf-8')
    assert nuovo.startswith(INI)                                    # parte vecchia identica, byte per byte
    assert '[SP50]\r\nName_en_US = The Sims™ 4 Test Kit\r\nName_it_IT = The Sims™ 4 Kit Prova\r\n' in nuovo
    assert 'scartato' not in nuovo and '\n' not in nuovo.replace('\r\n', '')   # a capo sempre CRLF


def test_seconda_esecuzione_non_cambia_nulla(gioco):
    g, ini = gioco
    d.update_dlc_ini(g, ini)
    prima = open(ini, 'rb').read()
    r = d.update_dlc_ini(g, ini)
    assert r.added == [] and open(ini, 'rb').read() == prima


def test_cartella_gioco_inesistente_o_vuota(tmp_path):
    assert d.installed_packs('') == [] and d.installed_packs(str(tmp_path / 'no')) == []
    assert d.update_dlc_ini(str(tmp_path / 'no'), str(tmp_path / 'x.ini')).added == []


def test_il_programma_legge_i_pacchetti_aggiunti(gioco, monkeypatch):
    from singletons.config import config
    from singletons.expansions import expansions
    g, ini = gioco
    d.update_dlc_ini(g, ini)
    monkeypatch.chdir(os.path.dirname(ini))
    os.makedirs('prefs', exist_ok=True)
    os.replace(ini, os.path.join('prefs', 'dlc.ini'))
    config.set_value('dictionaries', 'gamepath', g)
    expansions.reload()
    nomi = [e.name for e in expansions.items if hasattr(e, 'folder') and e.folder == 'SP50']
    assert nomi and 'Test Kit' in nomi[0] or 'Kit Prova' in nomi[0]
    expansions.reload()


def test_dlc_ini_del_progetto_ha_i_pacchetti_del_gioco_dell_utente():
    ini = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'prefs', 'dlc.ini')
    for code in ('EP20', 'EP21', 'SP76', 'SP77', 'SP80'):
        assert code in d.known_packs(ini)
