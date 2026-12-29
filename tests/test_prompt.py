# -*- coding: utf-8 -*-

import os
import time

import pytest
import yaml

from engines import prompt
from engines.ai_base import FORMAT_RULES

REGOLE_REALI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'regole_it.yaml')


def scrivi(percorso, testo):
    with open(percorso, 'w', encoding='utf-8') as fp:
        fp.write(testo)


@pytest.mark.nostre_regole
def test_prompt_con_le_regole_reali():
    p = prompt.build_system_prompt(REGOLE_REALI, 'ENG_US', 'ITA_IT')
    assert prompt.rules_warning() is None
    assert 'from English to Italian' in p
    assert FORMAT_RULES in p                                   # regole sul formato sempre presenti
    for atteso in ('ostinat{M0.o}{F0.a}', '{M0.un}{F0.una} Sim', 'sopraffatto/a', '{0.SimFirstName}', '<b>',
                   'explicit', 'Amante, Barista', 'Whims', 'Capricci', 'Manualità', 'bebè', 'Invernalia',
                   "Puttana dell'Umiliazione", 'instead of "{M0.è}{F0.è}" write "è"'):
        assert atteso in p, atteso


@pytest.mark.nostre_regole
def test_tutto_il_glossario_del_file_e_nel_prompt():
    glossario = yaml.safe_load(open(REGOLE_REALI, encoding='utf-8'))['glossario']
    p = prompt.build_system_prompt(REGOLE_REALI, 'ENG_US', 'ITA_IT')
    assert len(glossario) >= 10
    for voce in glossario:
        assert f'"{voce["en"]}" -> "{voce["it"]}"' in p, voce


@pytest.mark.nostre_regole
def test_maiuscole_esatte_e_che_seguono():
    p = prompt.build_system_prompt(REGOLE_REALI, 'ENG_US', 'ITA_IT')
    assert '"Braindances" -> "Condizionamento Mentale" (always exactly as written here)' in p
    assert '"Whims" -> "Capricci" (adapt the capitalization to the source text)' in p


def test_voce_da_confermare_non_si_impone(tmp_path):
    f = tmp_path / 'regole.yaml'
    scrivi(f, 'glossario:\n  - {en: Foo, it: Bar, maiuscole: segue}\n  - {en: Baz, it: "DA CONFERMARE"}\n'
              '  - {en: Vuoto, it: ""}\n')
    p = prompt.build_system_prompt(str(f), 'ENG_US', 'ITA_IT')
    assert '"Foo" -> "Bar"' in p and 'Baz' not in p and 'Vuoto' not in p


def test_file_mancante_prompt_di_base_e_avviso(tmp_path):
    p = prompt.build_system_prompt(str(tmp_path / 'non_esiste.yaml'), 'ENG_US', 'ITA_IT')
    assert 'non trovato' in prompt.rules_warning()
    assert FORMAT_RULES in p and '{0.SimFirstName}' in p       # regole di base presenti
    assert 'MANDATORY GLOSSARY' not in p


@pytest.mark.parametrize('contenuto', ['glossario: [\n  rotto', '- solo\n- una\n- lista', ''])
def test_file_non_valido_prompt_di_base_e_avviso(tmp_path, contenuto):
    f = tmp_path / 'regole.yaml'
    scrivi(f, contenuto)
    p = prompt.build_system_prompt(str(f), 'ENG_US', 'ITA_IT')
    assert 'regole.yaml' in prompt.rules_warning() and 'regole predefinite' in prompt.rules_warning()
    assert FORMAT_RULES in p


def test_file_con_struttura_strana_non_blocca(tmp_path):
    f = tmp_path / 'regole.yaml'
    scrivi(f, 'glossario: 5\ncorrezioni:\n  - 7\n  - {esempi: [1, "a -> b"], parole: [x, 3]}\nstile: null\n')
    p = prompt.build_system_prompt(str(f), 'ENG_US', 'ITA_IT')
    assert 'instead of "a" write "b"' in p and 'x, 3' in p


def test_altre_lingue_senza_regole_italiane():
    p = prompt.build_system_prompt(REGOLE_REALI, 'ENG_US', 'FRE_FR')
    assert 'from English to French' in p
    assert 'ITALIAN GENDER TAGS' not in p and 'Capricci' not in p
    assert FORMAT_RULES in p and '{0.SimFirstName}' in p


def test_nomi_delle_lingue():
    assert prompt.language_name('ENG_US') == 'English' and prompt.language_name('CHS_CN') == 'Simplified Chinese'
    assert prompt.language_name('XYZ_XX') == 'XYZ_XX'


def test_il_file_modificato_viene_riletto(tmp_path):
    f = tmp_path / 'regole.yaml'
    scrivi(f, 'glossario:\n  - {en: Uno, it: Primo}\n')
    assert '"Uno" -> "Primo"' in prompt.build_system_prompt(str(f), 'ENG_US', 'ITA_IT')
    time.sleep(0.02)
    scrivi(f, 'glossario:\n  - {en: Uno, it: Secondo}\n  - {en: Due, it: Altro}\n')
    p = prompt.build_system_prompt(str(f), 'ENG_US', 'ITA_IT')
    assert '"Uno" -> "Secondo"' in p and '"Due" -> "Altro"' in p and 'Primo' not in p


def test_lingue_dalla_configurazione(tmp_path):
    from singletons.config import config
    # predefiniti: ENG_US -> ITA_IT
    assert 'from English to Italian' in prompt.build_system_prompt(REGOLE_REALI)


def test_percorso_relativo_alla_cartella_corrente(tmp_path, monkeypatch):
    scrivi(tmp_path / prompt.RULES_FILE, 'glossario:\n  - {en: Locale, it: Trovato}\n')
    monkeypatch.chdir(tmp_path)   # come fa il programma: parte dalla propria cartella
    assert '"Locale" -> "Trovato"' in prompt.build_system_prompt(None, 'ENG_US', 'ITA_IT')
