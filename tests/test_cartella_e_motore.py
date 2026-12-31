# -*- coding: utf-8 -*-
"""Al primo avvio, dopo le lingue: cartella dei mod e motore di traduzione."""

import pytest
from PySide6.QtWidgets import QApplication

from engines import credentials, setup_choices
from singletons.config import ConfigManager, config
from utils import mod_scan
from windows.welcome_dialog import WelcomeDialog


@pytest.fixture
def nuovo(monkeypatch, tmp_path):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(ConfigManager, 'save', lambda self: None)
    monkeypatch.setattr(setup_choices, 'ollama_models', lambda: [])
    monkeypatch.setattr(credentials, 'has_key', lambda name: False)
    monkeypatch.setattr(mod_scan, 'default_mods_folder', lambda: str(tmp_path))
    for section, name in (('api', 'engine'), ('scan', 'folder'), ('translation', 'asked'), ('translation', 'destination')):
        monkeypatch.setitem(config._ConfigManager__config[section], name, '')
    monkeypatch.setitem(config._ConfigManager__config['translation'], 'destination', 'ITA_IT')
    return tmp_path


def al_terzo_passo():
    d = WelcomeDialog()
    d.accept()
    d.accept()
    assert d.pages.currentIndex() == 2
    return d


def test_propone_la_cartella_e_il_motore_consigliato(nuovo):
    d = al_terzo_passo()
    assert d.txt_folder.text() == str(nuovo) and d.chosen().id == 'google'
    d.accept()
    assert config.value('api', 'engine') == 'Google' and config.value('scan', 'folder') == str(nuovo)
    assert config.value('translation', 'asked') and d.engine_choice is None


def test_si_possono_saltare(nuovo):
    d = al_terzo_passo()
    d.skip()
    assert not config.value('api', 'engine') and not config.value('scan', 'folder') and config.value('translation', 'asked')


def test_un_motore_da_preparare_apre_poi_le_opzioni(nuovo):
    d = al_terzo_passo()
    choice = next(i for i, c in enumerate(setup_choices.choices([])) if c.id == 'claude')
    d._WelcomeDialog__radios[choice][0].setChecked(True)
    d.accept()
    assert config.value('api', 'engine') == 'Claude' and d.engine_choice.id == 'claude'


def test_chi_ha_gia_un_motore_non_rivede_il_passo(nuovo):
    config.set_value('api', 'engine', 'DeepL')
    d = WelcomeDialog()
    d.accept()
    d.accept()
    assert d.result() and d.pages.count() == 2 and config.value('api', 'engine') == 'DeepL'


def test_ollama_pronto_e_consigliato():
    assert setup_choices.recommended(setup_choices.choices(['qwen3:8b'])) == 'ollama'


def test_la_cartella_dei_mod_anche_con_il_gioco_in_un_altra_lingua(monkeypatch, tmp_path):
    mods = tmp_path / 'Documents' / 'Electronic Arts' / 'Die Sims 4' / 'Mods'
    mods.mkdir(parents=True)
    monkeypatch.setattr('os.path.expanduser', lambda p: str(tmp_path))
    monkeypatch.setattr('PySide6.QtCore.QStandardPaths.writableLocation', lambda *a: '')
    assert mod_scan.default_mods_folder() == str(mods)


def test_una_riga_rimasta_in_inglese_non_si_convalida():
    from engines import obey
    assert obey.left_as_is('Clit Vibrator [0nizu]', 'Clit Vibrator [0nizu]')
    assert not obey.left_as_is('Sex Toys', 'Giocattoli sessuali')
    for uguale in ('Bella', '{0.SimFirstName}', 'posturalpost_moduletwo_sub', '<b>OK</b>'):
        assert not obey.left_as_is(uguale, uguale), uguale
