# -*- coding: utf-8 -*-

import os
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import keyring
import keyring.backend
import pytest


def pytest_configure(config):
    config.addinivalue_line('markers', 'nostre_regole: usa regole_it.yaml, che nella copia pubblica non c\'e\'')


def pytest_collection_modifyitems(items):
    if os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'regole_it.yaml')):
        return
    for item in items:
        if item.get_closest_marker('nostre_regole'):
            item.add_marker(pytest.mark.skip(reason='manca regole_it.yaml (copia pubblica)'))


class MemoryKeyring(keyring.backend.KeyringBackend):
    """Archivio chiavi finto, in memoria: i test non toccano mai il vero Gestore credenziali di Windows."""
    priority = 1

    def __init__(self):
        super().__init__()
        self.data = {}

    def set_password(self, service, username, password):
        self.data[(service, username)] = password

    def get_password(self, service, username):
        return self.data.get((service, username))

    def delete_password(self, service, username):
        self.data.pop((service, username), None)


# File di test che controllano i messaggi così come li legge chi usa il programma in italiano
MESSAGGI_IN_ITALIANO = (
    'test_ai_base', 'test_ai_settings', 'test_batch_worker', 'test_check_translations', 'test_claude_engine',
    'test_correzioni_1513', 'test_credentials', 'test_http_retry', 'test_memory', 'test_mymemory', 'test_network',
    'test_ollama', 'test_openai_compat', 'test_placeholder_check', 'test_prompt', 'test_refusals', 'test_review',
    'test_rule_issues', 'test_rules', 'test_mod_scan', 'test_dlc_update', 'test_verify', 'test_wiring')


@pytest.fixture(autouse=True)
def impostazioni_di_fabbrica(request):
    """Ogni test parte dai valori predefiniti, non da prefs/config.xml di chi li esegue."""
    import copy
    from singletons.config import config, ConfigManager
    from singletons.interface import interface
    salvate = config._ConfigManager__config
    config._ConfigManager__config = copy.deepcopy(ConfigManager.DEFAULTS)
    italiano = request.module.__name__.split('.')[-1] in MESSAGGI_IN_ITALIANO
    config.set_value('interface', 'language', 'it_IT' if italiano else 'en_US')   # i test non dipendono dalla lingua del PC
    config.set_value('memory', 'choices_file', os.path.join(tempfile.gettempdir(), 'scelte_test_inesistente.yaml'))
    config.set_value('glossary', 'file', os.path.join(tempfile.gettempdir(), 'glossario_utente_test_inesistente.yaml'))
    from engines import user_rules
    user_rules.USER_FILE = os.path.join(tempfile.gettempdir(), 'regole_aggiunte_test_inesistente.yaml')
    interface.reload()
    yield
    config._ConfigManager__config = salvate
    interface.reload()


@pytest.fixture(autouse=True)
def recupero_di_prova(tmp_path_factory):
    """La copia di recupero dei test non finisce mai nella cartella del programma."""
    from storages import recovery
    vera = recovery.FOLDER
    recovery.FOLDER = str(tmp_path_factory.getbasetemp() / 'recupero')
    recovery.recovery.restart()
    yield
    recovery.recovery.restart()
    recovery.FOLDER = vera


@pytest.fixture(autouse=True)
def archivio_chiavi_finto():
    from engines import credentials
    vecchio = keyring.get_keyring()
    finto = MemoryKeyring()
    keyring.set_keyring(finto)
    credentials._cache.clear()
    yield finto
    keyring.set_keyring(vecchio)
    credentials._cache.clear()
