# -*- coding: utf-8 -*-

import pytest

from singletons import interface as modulo
from singletons.config import config
from singletons.interface import interface, pick_language

CODICI = ['pt_BR', 'zh_TW', 'da_DK', 'en_US', 'fr_FR', 'de_DE', 'id_ID', 'it_IT', 'pl_PL', 'ru_RU', 'es_ES', 'uk_UA']


@pytest.mark.parametrize('scelta, sistema, atteso', [
    ('fr_FR', 'it_IT', 'fr_FR'),      # la scelta dell'utente vince sempre
    ('', 'it_IT', 'it_IT'),           # automatica: lingua di Windows
    ('', 'de_DE', 'de_DE'),
    ('', 'es_MX', 'es_ES'),           # stessa famiglia
    ('', 'zh_CN', 'zh_TW'),
    ('', 'pt_PT', 'pt_BR'),
    ('', 'ja_JP', 'en_US'),           # non disponibile: inglese
    ('', '', 'en_US'),                # non riconosciuta: inglese
    ('xx_XX', 'en_GB', 'en_US'),      # scelta non valida: si ricade sul sistema
])
def test_scelta_della_lingua(scelta, sistema, atteso):
    assert pick_language(CODICI, scelta, sistema) == atteso


def test_valore_predefinito_e_automatico():
    from singletons.config import ConfigManager
    assert ConfigManager.DEFAULTS['interface']['language'] == ''


def test_interfaccia_segue_il_sistema_e_si_puo_cambiare(monkeypatch):
    monkeypatch.setattr(modulo, 'system_language_code', lambda: 'it_IT')
    config.set_value('interface', 'language', '')
    interface.reload()
    assert interface.code == 'it_IT' and interface.text('OptionsDialog', 'Language') == 'Lingua'
    assert interface.languages[interface.current_index].code == 'it_IT'

    config.set_value('interface', 'language', 'en_US')     # scelta esplicita nelle Opzioni
    interface.reload()
    assert interface.code == 'en_US' and interface.text('OptionsDialog', 'Language') == 'Language'


def test_lettura_lingua_di_windows_non_fallisce():
    codice = modulo.system_language_code()
    assert isinstance(codice, str)


def test_versione():
    from utils.constants import APP_VERSION
    assert APP_VERSION == '2.0.10'
    assert interface.version is not None


def test_versione_delle_lingue_uguale_al_programma():
    """Se si dimentica, le Opzioni avvisano che l'interfaccia 'potrebbe non essere tradotta'."""
    import glob
    import xml.etree.ElementTree as ET
    from utils.constants import APP_VERSION
    for path in glob.glob('prefs/interface/*.xml'):
        assert ET.parse(path).getroot().get('version') == APP_VERSION, path
