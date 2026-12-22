# -*- coding: utf-8 -*-

import pytest

from engines import ai_config, credentials
from singletons.config import config


@pytest.fixture(scope='module')
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def config_pulita():
    """Ripristina le impostazioni IA toccate dal test (non salva nulla su disco)."""
    sezioni = ('ai', 'ai_openai', 'ai_claude')
    copia = {s: dict(config._ConfigManager__config[s]) for s in sezioni}
    yield
    for s in sezioni:
        config._ConfigManager__config[s] = copia[s]


def test_valori_predefiniti():
    assert ai_config.openai_settings()['preset'] == 'deepseek'
    assert ai_config.claude_model()
    assert ai_config.budget_usd() == 5.0
    assert ai_config.fallback_engine() == ''


def test_budget_tollerante(config_pulita):
    for valore, atteso in (('2,5', 2.5), ('abc', 0.0), ('-3', 0.0), (None, 0.0), (7, 7.0)):
        config.set_value('ai', 'budget', valore)
        assert ai_config.budget_usd() == atteso, valore
    ai_config.set_budget_usd(3.456)
    assert config.value('ai', 'budget') == '3.46'


def test_preset_sconosciuto_e_altro():
    assert ai_config.preset_by_id('boh').id == 'other'
    assert ai_config.preset_by_id('ollama').base_url == 'http://localhost:11434/v1'


def test_campo_chiave_salva_e_non_mostra_la_chiave(qapp):
    from widgets.key_field import KeyField
    campo = KeyField('claude')
    assert not credentials.has_key('claude') and not campo.btn_remove.isEnabled()
    campo.edit.setText('sk-ant-segretissima')
    campo.edit.editingFinished.emit()
    assert credentials.get_key('claude') == 'sk-ant-segretissima'
    assert campo.edit.text() == ''                                  # campo svuotato
    assert 'segretissima' not in campo.lbl_status.text()            # niente chiave nello stato
    assert campo.btn_remove.isEnabled()
    assert 'segretissima' not in str(config._ConfigManager__config)  # niente chiave nella configurazione
    campo.btn_remove.click()
    assert not credentials.has_key('claude') and not campo.btn_remove.isEnabled()


def test_campo_chiave_errore_gestore_mostrato(qapp):
    import keyring
    from tests.test_credentials import ArchivioRotto
    from widgets.key_field import KeyField
    campo = KeyField('openai')
    keyring.set_keyring(ArchivioRotto())
    credentials._cache.clear()
    campo.edit.setText('xxx')
    campo.save()
    assert 'Gestore credenziali' in campo.lbl_status.text()
    assert campo.edit.text() == ''


def test_scheda_preset_compila_indirizzo_e_modello(qapp, config_pulita):
    from windows.ai_settings_tab import AiSettingsTab
    scheda = AiSettingsTab()
    scheda.cb_preset.setCurrentIndex(scheda.cb_preset.findData('ollama'))
    assert scheda.txt_url.text() == 'http://localhost:11434/v1'
    assert config.value('ai_openai', 'base_url') == 'http://localhost:11434/v1'
    assert config.value('ai_openai', 'preset') == 'ollama'
    scheda.cb_preset.setCurrentIndex(scheda.cb_preset.findData('other'))
    assert scheda.txt_url.text() == 'http://localhost:11434/v1'  # "Altro" non cancella quanto scritto
    scheda.txt_model.setText('  llama3  ')
    assert config.value('ai_openai', 'model') == 'llama3'


def test_scheda_budget_e_riserva(qapp, config_pulita):
    from windows.ai_settings_tab import AiSettingsTab
    scheda = AiSettingsTab()
    scheda.sp_budget.setValue(12.5)
    assert ai_config.budget_usd() == 12.5
    scheda.sp_budget.setValue(0)
    assert ai_config.budget_usd() == 0.0
    nomi = [scheda.cb_fallback.itemData(i) for i in range(scheda.cb_fallback.count())]
    assert nomi[0] == '' and 'Google' in nomi
    scheda.cb_fallback.setCurrentIndex(nomi.index('Google'))
    assert ai_config.fallback_engine() == 'Google'


def test_finestra_opzioni_con_scheda_ia(qapp):
    from windows.options_dialog import OptionsDialog
    d = OptionsDialog(None)
    nomi = [d.tabs.tabText(i) for i in range(d.tabs.count())]
    assert 'AI engines' in nomi
    assert d.txt_deepl_key.key_name == 'deepl'
