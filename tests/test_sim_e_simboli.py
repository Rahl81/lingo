# -*- coding: utf-8 -*-

""""Sima" non esiste (Sim è invariabile) e i simboli che l'originale non ha non passano per buoni."""

import pytest

from engines import invented, memory, prompt, rules
from engines.memory import MemoryLookup
from finestra_traduzione_aiuto import nuova_riga
from utils.constants import FLAG_PROGRESS, FLAG_TRANSLATED

DOMANDA = 'Da un{M0.Sim}{F0.Sima} che Chiede'


def test_il_tag_inventato_si_corregge():
    assert invented.clean('A Sim asks', DOMANDA) == 'Da un Sim che Chiede'
    assert invented.clean('A Sim asks', 'Per la {M0.Sim}{F0.Sima}.') == 'Per la Sim.'
    assert rules.fix_text('From A Sim Asking', DOMANDA, destination='ITA_IT') == 'Da un Sim che Chiede'


@pytest.mark.parametrize('testo', [DOMANDA, 'Una Sima felice', 'Le Sime ballano', 'I Simi', '**Aggiungi**', 'Latte $', '~Latte~', 'Testo (aggiunto)'])
def test_si_segnalano(testo):
    assert invented.problems('A Sim text', testo)


@pytest.mark.parametrize('originale, testo', [
    ('Max', 'La massima'), ('Sima waves', 'Sima saluta'), ('*sigh*', '*sospiro*'), ('Pay $5', 'Paga 5 $'), ('A Sim', 'Un Sim'),
])
def test_non_si_segnalano(originale, testo):
    assert not invented.problems(originale, testo)


def test_parentesi_sparite():
    assert invented.problems('(From a Sim)', 'Un Sim')
    assert not invented.problems('(From a Sim)', '(Da un Sim)')


def test_dal_dizionario_resta_da_rivedere():
    righe = [nuova_riga(1, 'A Sim asks'), nuova_riga(2, 'Hello')]
    trovate = MemoryLookup()
    trovate.hits.update({'A Sim asks': DOMANDA, 'Hello': 'Ciao'})
    memory.apply_to_items(righe, trovate)
    assert [r.flag for r in righe] == [FLAG_PROGRESS, FLAG_TRANSLATED]


def test_la_regola_arriva_al_modello():
    assert '"Sima"' in prompt.build_system_prompt(source='ENG_US', destination='ITA_IT')


def test_in_italiano_sim_non_ha_il_plurale():
    assert invented.clean('Sims love it', 'I Sims lo adorano') == 'I Sim lo adorano'
    assert invented.clean('Play The Sims', 'Gioca a The Sims') == 'Gioca a The Sims'
    assert invented.clean('Made for Sims 4', 'Fatto per Sims 4') == 'Fatto per Sims 4'
    assert invented.clean('SimSims', 'SimSims {0.Sims}') == 'SimSims {0.Sims}'
