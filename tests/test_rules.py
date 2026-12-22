# -*- coding: utf-8 -*-

import os

import pytest

from engines import rules
from engines.rules import fix_text, check_text, ERROR, WARNING

REGOLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'regole_it.yaml')


def fix(testo, sorgente='x'):
    return fix_text(sorgente, testo, REGOLE, 'ITA_IT')


def codici(sorgente, tradotto):
    return [i.code for i in check_text(sorgente, tradotto, REGOLE, 'ITA_IT')]


@pytest.mark.nostre_regole
@pytest.mark.parametrize('prima, dopo', [
    ("un{M0.'}{F0.'} Sim Ape", '{M0.un}{F0.una} Sim Ape'),                   # esempi del file
    ('{M0.è}{F0.è}', 'è'), ('{M0.sua}{F0.sua}', 'sua'), ('{M0.È}{F0.È}', 'È'),
    ('stato{0.o}{0.a}', 'stat{M0.o}{F0.a}'),
    ('Amant{M0.e}{F0.e}', 'Amante'), ('Il barist{M0.a}{F0.a} è qui', 'Il barista è qui'),
    ('Sei {M0.un}{F0.una} Pianist{M1.a}{F1.a}', 'Sei {M0.un}{F0.una} Pianista'),
    ('ostinat{M0.o}{F0.a}', 'ostinat{M0.o}{F0.a}'),                           # già corretto: invariato
    ('{0.SimFirstName} è {1.SimName}', '{0.SimFirstName} è {1.SimName}'),
    ('Nessun tag qui', 'Nessun tag qui'),
])
def test_correzioni(prima, dopo):
    assert fix(prima) == dopo


def test_correzioni_idempotenti():
    t = "un{M0.'}{F0.'} stato{0.o}{0.a} {M0.è}{F0.è} Amant{M0.e}{F0.e}"
    uno = fix(t)
    assert fix(uno) == uno


@pytest.mark.nostre_regole
def test_epiceno_non_tocca_altre_parole():
    assert fix('Artist{M0.a}{F0.a} e Artiglieria') == 'Artista e Artiglieria'
    assert fix('Quartista{M0.o}{F0.a}') == 'Quartista{M0.o}{F0.a}'     # contiene la parola ma non è la parola


def test_solo_per_l_italiano():
    assert fix_text('x', '{M0.è}{F0.è}', REGOLE, 'FRE_FR') == '{M0.è}{F0.è}'


def test_file_mancante_non_blocca(tmp_path):
    assert fix_text('x', '{M0.è}{F0.è}', str(tmp_path / 'no.yaml'), 'ITA_IT') == '{M0.è}{F0.è}'


def test_regex_rotta_nel_file_viene_saltata(tmp_path):
    f = tmp_path / 'r.yaml'
    f.write_text("correzioni:\n  - {nome: rotta, cerca: '(', sostituisci: x}\n  - {nome: ok, cerca: 'aaa', sostituisci: b}\n",
                 encoding='utf-8')
    assert fix_text('x', 'aaa(', str(f), 'ITA_IT') == 'b('


def test_controlli_a_posto():
    assert codici('Hello {0.SimFirstName}', 'Ciao {0.SimFirstName}') == []
    assert codici('Hello', '') == []                                   # righe vuote non si controllano


@pytest.mark.nostre_regole
def test_sintassi_di_genere_non_valida():
    assert 'sintassi_genere' in codici('Stubborn', 'ostinato{0.a?}')


def test_segnaposto_tag_e_a_capo():
    assert codici('Hello {0.Name}', 'Ciao') == ['segnaposto']
    assert codici('<b>Hi</b>', 'Ciao') == ['segnaposto', 'segnaposto']
    assert codici('One\\nTwo', 'Uno Due') == ['segnaposto']


def test_maiuscole():
    assert codici('Mod Settings Menu', 'Menu delle impostazioni del mod') == ['maiuscole']
    assert codici('Mod Settings Menu', 'Menu delle Impostazioni del Mod') == []


def test_non_tradotta():
    assert 'non_tradotta' in codici('Choose settings to modify.', 'Choose settings to modify.')
    assert codici('OK', 'OK') == [] and codici('Sims', 'Sims') == [] and codici('100', '100') == []
    assert codici('MOD MENU', 'MOD MENU') == []                        # sigla/tutto maiuscolo


@pytest.mark.nostre_regole
def test_glossario():
    ris = check_text('Start woohoo now', 'Inizia il sesso ora', REGOLE, 'ITA_IT')
    assert ris == []
    ris = check_text('Start woohoo now', 'Inizia ora', REGOLE, 'ITA_IT')
    assert [i.code for i in ris] == ['glossario'] and ris[0].severity == WARNING and 'sesso' in ris[0].message
    assert 'glossario' in codici('Winterfest', 'invernalia')     # voce a maiuscole esatte: 'Invernalia'
    assert 'glossario' not in codici('Winterfest', 'Invernalia')
    assert check_text('Whims', 'Capricci', REGOLE, 'ITA_IT') == []
    assert 'glossario' in codici('Whim', 'Capricci')        # 'Whim' vuole 'Capriccio'
    assert check_text('Humiliation Slut', "Puttana dell'Umiliazione", REGOLE, 'ITA_IT') == []


def test_gravita():
    ris = check_text('Hello {0.Name}', 'ciao', REGOLE, 'ITA_IT')
    assert any(i.severity == ERROR for i in ris)


def test_altre_lingue_niente_glossario_italiano():
    assert check_text('woohoo', 'xyz', REGOLE, 'FRE_FR') == []


def test_tag_di_genere_aggiunti_dal_traduttore_sono_ammessi():
    assert codici('{0.SimFirstName} is jealous', '{0.SimFirstName} è gelos{M0.o}{F0.a}') == []
    assert codici('Both are tired', 'Entramb{M0.i}{F0.e} sono stanch{M0.i}{F0.e}') == []


def test_tag_di_genere_non_in_coppia():
    ris = check_text('Jealous', 'gelos{M0.o}', REGOLE, 'ITA_IT')
    assert 'sintassi_genere' in [i.code for i in ris] and 'Sim 0' in ris[0].message
    assert 'sintassi_genere' in codici('Jealous', 'gelos{F1.a}')


def test_parole_nei_tag_di_genere_si_traducono():
    assert codici('{M0.he}{F0.she} runs', '{M0.lui}{F0.lei} corre') == []
