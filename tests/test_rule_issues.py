# -*- coding: utf-8 -*-

import time

import pytest

from singletons.rule_issues import RuleIssues
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED, FLAG_TRANSLATED, FLAG_VALIDATED, FLAG_PROGRESS


def riga(source, translate, flag=FLAG_TRANSLATED, id_=1, package='p'):
    return MainRecord(0, id_, 7, 0, source, translate, flag, None, None, package, None, None, [], '')


def test_righe_a_posto_e_righe_con_problemi():
    r = RuleIssues()
    buona, persa = riga('Hello {0.Name}', 'Ciao {0.Name}', id_=1), riga('Hello {0.Name}', 'Ciao', id_=2)
    assert r.check_items([buona, persa]) == (1, 0)
    assert r.worst(buona) is None and r.worst(persa) == 'errore'
    assert 'manca {0.Name}' in r.message(persa)


def test_solo_avvisi():
    r = RuleIssues()
    maiuscole = riga('Mod Settings Menu', 'Menu delle impostazioni')
    assert r.check_items([maiuscole]) == (0, 1) and r.worst(maiuscole) == 'avviso'


def test_righe_non_tradotte_o_vuote_non_si_controllano():
    r = RuleIssues()
    righe = [riga('Choose settings to modify.', 'Choose settings to modify.', FLAG_UNVALIDATED),   # non ancora tradotta
             riga('Hello {0.Name}', '', FLAG_TRANSLATED, id_=2), riga('Hello {0.Name}', '   ', FLAG_TRANSLATED, id_=3)]
    assert r.check_items(righe) == (0, 0) and all(r.worst(x) is None for x in righe)


def test_il_problema_sparisce_dopo_la_correzione():
    r = RuleIssues()
    x = riga('Hello {0.Name}', 'Ciao')
    r.check_item(x)
    assert r.worst(x) == 'errore'
    x.translate = 'Ciao {0.Name}'
    r.check_item(x)
    assert r.worst(x) is None and r.get(x) == []


def test_righe_con_stesso_id_in_pacchetti_diversi_sono_distinte():
    r = RuleIssues()
    a, b = riga('Hi {0.N}', 'Ciao', package='uno'), riga('Hi {0.N}', 'Ciao {0.N}', package='due')
    r.check_items([a, b])
    assert r.worst(a) == 'errore' and r.worst(b) is None


@pytest.mark.nostre_regole
def test_correzioni_automatiche_e_annulla():
    r = RuleIssues()
    toccate = []
    righe = [riga('You are a Sim', "Sei un{M0.'}{F0.'} Sim", id_=1), riga('Fine', 'Fine', id_=2),
             riga('You', "Sei {M0.è}{F0.è}", id_=3), riga('X', "un{M0.'}{F0.'}", FLAG_UNVALIDATED, id_=4)]
    assert RuleIssues.fix_items(righe, on_change=toccate.append) == 2
    assert righe[0].translate == 'Sei {M0.un}{F0.una} Sim' and righe[2].translate == 'Sei è'
    assert righe[3].translate == "un{M0.'}{F0.'}"           # non tradotta: non si tocca
    assert toccate == [righe[0], righe[2]]


def test_regola_che_si_rompe_non_blocca(monkeypatch):
    from engines import rules
    monkeypatch.setattr(rules, 'check_text', lambda *a, **k: 1 / 0)
    r = RuleIssues()
    x = riga('Hi', 'Ciao')
    assert r.check_item(x) == [] and r.worst(x) is None


def test_velocita_su_molte_righe():
    r = RuleIssues()
    righe = [riga(f'Hello {{0.Name}} number {i}', f'Ciao {{0.Name}} numero {i}', id_=i) for i in range(3000)]
    t = time.time()
    RuleIssues.fix_items(righe)
    r.check_items(righe)
    assert time.time() - t < 6, 'troppo lento per una mod grande'
