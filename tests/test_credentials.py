# -*- coding: utf-8 -*-

import keyring
import keyring.backend
import pytest

from engines import credentials
from engines.credentials import CredentialError
from singletons.config import config


class ArchivioRotto(keyring.backend.KeyringBackend):
    priority = 1

    def set_password(self, *a):
        raise RuntimeError('rotto')

    def get_password(self, *a):
        raise RuntimeError('rotto')

    def delete_password(self, *a):
        raise RuntimeError('rotto')


def test_salva_legge_cancella(archivio_chiavi_finto):
    assert credentials.get_key('openai') == '' and not credentials.has_key('openai')
    credentials.set_key('openai', '  sk-segreta  ')
    assert credentials.get_key('openai') == 'sk-segreta'
    assert credentials.has_key('openai')
    assert archivio_chiavi_finto.data[(credentials.SERVICE, 'openai')] == 'sk-segreta'
    credentials.delete_key('openai')
    assert credentials.get_key('openai') == '' and not credentials.has_key('openai')


def test_valore_vuoto_cancella():
    credentials.set_key('claude', 'abc')
    credentials.set_key('claude', '   ')
    assert not credentials.has_key('claude')


def test_chiavi_separate_per_nome():
    credentials.set_key('claude', 'A')
    credentials.set_key('openai', 'B')
    assert (credentials.get_key('claude'), credentials.get_key('openai')) == ('A', 'B')


def test_gestore_non_utilizzabile_errore_chiaro():
    keyring.set_keyring(ArchivioRotto())
    credentials._cache.clear()
    with pytest.raises(CredentialError, match='Gestore credenziali'):
        credentials.get_key('openai')
    with pytest.raises(CredentialError):
        credentials.set_key('openai', 'x')
    assert credentials.has_key('openai') is False  # has_key non solleva mai


def test_migrazione_chiave_deepl_in_chiaro(monkeypatch):
    salvato = []
    monkeypatch.setattr(config, 'save', lambda: salvato.append(1))
    config.set_value('api', 'deepl_key', 'chiave-vecchia:fx')
    try:
        assert credentials.migrate_plaintext_deepl_key() is True
        assert credentials.get_key('deepl') == 'chiave-vecchia:fx'
        assert config.value('api', 'deepl_key') == ''
        assert salvato == [1]
        assert credentials.migrate_plaintext_deepl_key() is False  # niente da spostare
    finally:
        config.set_value('api', 'deepl_key', '')


def test_migrazione_con_gestore_rotto_non_perde_la_chiave(monkeypatch):
    monkeypatch.setattr(config, 'save', lambda: None)
    keyring.set_keyring(ArchivioRotto())
    credentials._cache.clear()
    config.set_value('api', 'deepl_key', 'chiave-vecchia:fx')
    try:
        assert credentials.migrate_plaintext_deepl_key() is False
        assert config.value('api', 'deepl_key') == 'chiave-vecchia:fx'  # resta dov'era
    finally:
        config.set_value('api', 'deepl_key', '')


def test_deepl_usa_il_gestore_credenziali():
    from engines.deepl import DeepLEngine
    motore = DeepLEngine()
    assert motore.available is False
    assert motore.translate('Hello').status_code == 403  # nessuna chiave: nessuna richiesta di rete
    credentials.set_key('deepl', 'k:fx')
    assert motore.available is True


def test_le_chiavi_con_il_vecchio_nome_si_spostano_sotto_il_nuovo(archivio_chiavi_finto):
    """Fino alla 1.7.21 il servizio si chiamava Sims4TranslatorITA: chi ha gia' salvato le chiavi non deve perderle."""
    assert credentials.SERVICE == 'Lingo-Sims4Translator' and 'Sims4TranslatorITA' in credentials.LEGACY_SERVICES
    archivio_chiavi_finto.data[('Sims4TranslatorITA', 'claude')] = 'sk-ant-vecchia'
    assert credentials.get_key('claude') == 'sk-ant-vecchia'
    assert archivio_chiavi_finto.data[(credentials.SERVICE, 'claude')] == 'sk-ant-vecchia'
    assert ('Sims4TranslatorITA', 'claude') not in archivio_chiavi_finto.data          # spostata, non duplicata


def test_cancellare_la_chiave_toglie_anche_quella_con_il_vecchio_nome(archivio_chiavi_finto):
    archivio_chiavi_finto.data[('Sims4TranslatorITA', 'deepl')] = 'vecchia'
    credentials.delete_key('deepl')
    credentials._cache.clear()
    assert credentials.get_key('deepl') == '' and not archivio_chiavi_finto.data


def test_se_non_c_e_nulla_non_inventa_niente(archivio_chiavi_finto):
    assert credentials.get_key('openai') == '' and not archivio_chiavi_finto.data
