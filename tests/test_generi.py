# -*- coding: utf-8 -*-
"""Tag di genere spaiati: si completano quando e' sicuro, altrimenti si rifa' la riga o la si segnala."""

import json

import pytest

from engines import genders, memory, rules
from engines.ai_base import AiEngine, Completion

FRASE = '{0.SimFirstName} feels so...jealous. Oh to be young again. {0.SimFirstName} would do anything.'
SBAGLIATA = '{0.SimFirstName} si sente così...gelos{M0.o}. Oh, essere giovani di nuovo. {0.SimFirstName} farebbe qualsiasi cosa.'
GIUSTA = SBAGLIATA.replace('{M0.o}', '{M0.o}{F0.a}')


@pytest.mark.parametrize('prima, dopo', [
    (SBAGLIATA, GIUSTA),
    ('geloso{M0.o}', 'gelos{M0.o}{F0.a}'), ('GELOS{M0.O}', 'GELOS{M0.O}{F0.A}'),
    ('content{M1.i} e stanch{M1.i}', 'content{M1.i}{F1.e} e stanch{M1.i}{F1.e}'),
    ('gelos{F0.a}', 'gelos{M0.o}{F0.a}'), ('geloso{F0.a}', 'gelos{M0.o}{F0.a}'),
    ('at{M0.tore}', 'at{M0.tore}{F0.trice}'), ('{M0.un} Sim', '{M0.un}{F0.una} Sim'), ('{M0.Lui} ride', '{M0.Lui}{F0.Lei} ride'),
    ('stanc{M0.o}{F0.a} e gelos{M0.o}', 'stanc{M0.o}{F0.a} e gelos{M0.o}{F0.a}'),
    ('me stess{M0.o}{F1.a}', 'me stess{M0.o}{F0.a}'),
    ('bell{MO.0}{F0.a}', 'bell{M0.o}{F0.a}'), ('Pur{Mo.o}{F0.a}', 'Pur{M0.o}{F0.a}'), ('Quest{M0.o}{Fo.a} Sim', 'Quest{M0.o}{F0.a} Sim'),
    # giuste, o non si sa: non si toccano
    ('un{F0.a} Sim', 'un{F0.a} Sim'), ('Campione{F0.ssa}', 'Campione{F0.ssa}'), ('Re{F0.gina} del{F0.la}', 'Re{F0.gina} del{F0.la}'), ('delus{M0.o}{F0.a}', 'delus{M0.o}{F0.a}'),
    ('un{M0.0}{F0.a} Sim', 'un{M0.0}{F0.a} Sim'), ('amic{M0.i}', 'amic{M0.i}'), ('{M0.insieme}{F0.{M1.insieme}{F1.insieme}}', '{M0.insieme}{F0.{M1.insieme}{F1.insieme}}'),
    ('{M0.he} ride', '{M0.he} ride'), ('Bambol{M0.otto{F0.a}', 'Bambol{M0.otto{F0.a}'), ('nessun tag', 'nessun tag'), ('', '')])
def test_completa_solo_quando_e_sicuro(prima, dopo):
    assert genders.pair(FRASE, prima, 'ITA_IT') == dopo
    assert genders.pair(FRASE, dopo, 'ITA_IT') == dopo                   # una seconda volta non cambia niente


def test_il_sim_giusto_e_quello_dell_originale():
    assert genders.pair('{1.SimFirstName} is tired', 'stanc{M0.o}{F1.a}', 'ITA_IT') == 'stanc{M1.o}{F1.a}'
    incerto = 'stanc{M0.o}{F1.a}'
    assert genders.pair('{0.SimFirstName} and {1.SimFirstName}', incerto, 'ITA_IT') == incerto


def test_solo_in_italiano_e_le_forme_giuste_non_si_segnalano():
    assert genders.pair('x', 'cansad{M0.o}', 'SPA_ES') == 'cansad{M0.o}'
    assert genders.problems('cansad{M0.o}', 'SPA_ES') and genders.problems('amic{M0.i}', 'ITA_IT')
    for testo, lingua in (('sposat{M0.i}{F0.{M1.i}{F1.e}}', 'ITA_IT'), ('un{F0.a} Sim', 'ITA_IT'), ('Student{F0.in}', 'GER_DE'), ('fatigué{F0.e}', 'FRE_FR')):
        assert genders.problems(testo, lingua) == []
    assert genders.problems('{M0.He} ride', 'ITA_IT', source='{M0.He} laughs') == []      # svista dell'autore


def test_correzione_e_controllo_della_riga():
    assert rules.fix_text(FRASE, SBAGLIATA, destination='ITA_IT') == GIUSTA
    assert [i.code for i in rules.check_text(FRASE, SBAGLIATA, destination='ITA_IT')] == ['sintassi_genere']
    assert rules.check_text(FRASE, GIUSTA, destination='ITA_IT') == []


class Smemorato(AiEngine):
    name = 'smemorato'
    risposte = []

    @property
    def available(self):
        return True

    def complete(self, _system, _message):
        return Completion(200, json.dumps({'1': self.risposte.pop(0)}))


@pytest.fixture
def italiano():
    from singletons.config import config
    prima = config.value('translation', 'destination')
    config.set_value('translation', 'destination', 'ITA_IT')
    yield
    config.set_value('translation', 'destination', prima)


def test_il_motore_dimentica_il_femminile(italiano):
    m = Smemorato()
    m.risposte = [SBAGLIATA]
    r = m.translate_texts([FRASE], system_prompt='x')
    assert r.translations == {FRASE: GIUSTA} and r.calls == 1 and not r.warnings
    # non si sa quale sia il femminile: si richiede, e se insiste si segnala
    m.risposte = ['I tuoi amic{M0.i}', 'I tuoi amic{M0.i}{F0.he}']
    r = m.translate_texts(['Your friends'], system_prompt='x')
    assert r.translations == {'Your friends': 'I tuoi amic{M0.i}{F0.he}'} and not r.warnings
    m.risposte = ['I tuoi amic{M0.i}'] * 3
    r = m.translate_texts(['Your friends'], system_prompt='x')
    assert r.translations == {'Your friends': 'I tuoi amic{M0.i}'} and len(r.warnings['Your friends']) == 1


def test_anche_dai_dizionari_esce_completa(italiano):
    t = memory.lookup([FRASE], search=lambda s: [SBAGLIATA], ready=lambda: True)
    assert t.hits == {FRASE: GIUSTA}
