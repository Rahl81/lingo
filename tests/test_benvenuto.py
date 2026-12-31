# -*- coding: utf-8 -*-

import glob
import xml.etree.ElementTree as ElementTree

import pytest
from PySide6.QtWidgets import QApplication

from singletons import config as modulo
from singletons.config import ConfigManager, config
from singletons.interface import interface
from singletons.languages import languages
from windows import welcome_dialog
from windows.welcome_dialog import NAMES, WelcomeDialog


@pytest.fixture
def salvati(monkeypatch):
    QApplication.instance() or QApplication([])
    volte = []
    monkeypatch.setattr(ConfigManager, 'save', lambda self: volte.append(1))
    monkeypatch.setitem(config._ConfigManager__config['api'], 'engine', 'Google')   # cartella e motore: test_cartella_e_motore
    return volte


def scegli(combo, codice):
    combo.setCurrentIndex(combo.findData(codice))
    combo.activated.emit(combo.currentIndex())


def test_windows_in_inglese_non_diventa_italiano(salvati):
    config.set_value('translation', 'destination', modulo.destination_for('en_US'))
    assert welcome_dialog.needed()
    d = WelcomeDialog()
    assert d.pages.currentIndex() == 0 and d.cb_interface.currentData() == 'en_US' and d.btn_next.text() == 'Continue'
    assert d.btn_next.isEnabled() and d.btn_back.isHidden()
    d.accept()                                              # secondo passo
    assert d.pages.currentIndex() == 1 and not d.btn_back.isHidden()
    assert d.cb_dest.currentIndex() == -1 and not d.btn_next.isEnabled() and d.cb_source.currentData() == 'ENG_US'
    d.accept()                                              # Invio senza aver scelto: non succede niente
    assert not salvati and welcome_dialog.needed()
    scegli(d.cb_dest, 'ENG_US')
    assert not d.btn_next.isEnabled() and d.lbl_problem.text()
    scegli(d.cb_dest, 'SPA_ES')
    assert d.btn_next.isEnabled() and not d.lbl_problem.text()
    d.accept()
    assert salvati and config.value('translation', 'destination') == 'SPA_ES' and not welcome_dialog.needed()


def test_chi_aggiorna_ritrova_le_sue_lingue(salvati):
    config.set_value('interface', 'language', 'it_IT')
    config.set_value('translation', 'destination', 'GER_DE')
    config.set_value('translation', 'source', 'FRE_FR')
    interface.reload()
    d = WelcomeDialog()
    assert d.cb_interface.currentData() == 'it_IT' and d.btn_next.text() == 'Continua'      # niente inglese a chi ha gia' scelto
    scegli(d.cb_interface, 'es_ES')
    assert d.btn_next.text() == interface.text('WelcomeDialog', 'Continue') != 'Continua'    # la finestra cambia subito
    d.accept()
    assert d.btn_next.text() == 'Empezar'                   # il secondo passo e' nella lingua appena scelta
    assert (d.cb_source.currentData(), d.cb_dest.currentData()) == ('FRE_FR', 'GER_DE') and d.btn_next.isEnabled()
    d.back()
    assert d.pages.currentIndex() == 0 and d.btn_next.isEnabled()
    d.reject()                                              # chiusa: niente cambia e la domanda torna
    assert not salvati and config.value('interface', 'language') == 'it_IT' and welcome_dialog.needed()


def test_la_lingua_del_programma_propone_quella_in_cui_tradurre(salvati):
    config.set_value('translation', 'destination', '')
    d = WelcomeDialog()
    scegli(d.cb_interface, 'pt_BR')
    d.accept()
    assert d.cb_dest.currentData() == 'POR_BR' and d.btn_next.isEnabled()
    d.back()                                                # ci ripensa: la proposta segue la nuova lingua
    scegli(d.cb_interface, 'id_ID')                         # il gioco non ha l'indonesiano: resta da scegliere
    d.accept()
    assert d.cb_dest.currentIndex() == -1 and not d.btn_next.isEnabled()


@pytest.mark.parametrize('windows, attesa', [('en_GB', ''), ('hu_HU', ''), ('de_AT', 'GER_DE'), ('it_IT', 'ITA_IT')])
def test_prima_volta_senza_impostazioni(tmp_path, monkeypatch, windows, attesa):
    (tmp_path / 'prefs').mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(modulo, 'system_locale', lambda: windows)
    nuovo = ConfigManager()
    assert nuovo.value('translation', 'destination') == attesa and nuovo.value('interface', 'language') == 'en_US'
    riletto = ConfigManager()                               # chiusa e riaperta: ancora da chiedere
    assert riletto.value('translation', 'destination') == attesa and riletto.value('translation', 'asked') is False


def test_nomi_e_testi_in_tutte_le_lingue():
    assert set(NAMES) == set(languages.locales)
    inglese = None
    for path in glob.glob('prefs/interface/*.xml'):
        testi = {s.findtext('source'): s.findtext('translation') for c in ElementTree.parse(path).getroot()
                 if c.get('name') == 'WelcomeDialog' for s in c}
        inglese = inglese or set(testi)
        assert len(testi) == 29 and set(testi) == inglese
        assert path.endswith('english.xml') or all(testi.values()), path
