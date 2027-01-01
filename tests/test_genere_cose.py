# -*- coding: utf-8 -*-
"""Il maschile/femminile del gioco serve per le persone, non per le cose."""

import json

from engines import rules, things
from engines.ai_base import AiEngine, Completion
from singletons.config import config


def test_aggettivo_di_una_cosa_segnalato():
    assert things.wrong('escluda il letto rumoros{M2.o}{F2.a}?') == ['letto rumoros…']
    assert things.wrong('La vecchia doccia è rumoros{M0.o}{F0.a}.') == ['vecchia doccia rumoros…']
    assert things.wrong('È gelos{M1.o}{F1.a} della nuova auto costos{M1.o}{F1.a}.') == ['nuova auto costos…']
    assert things.wrong('La cucin{M1.o}{F1.a} è grande.') == ['cucin…']
    assert things.wrong('È gelos{M1.o}{F1.a} della nuova auto costos{M1.o}{F1.a}.') == ['nuova auto costos…']
    assert things.wrong('La cucina buia è perfett{M0.o}{F0.a}.') == ['cucina buia perfett…']
    assert things.wrong('in un posto più tranquill{M0.o}{F0.a}?') == ['posto tranquill…']
    assert things.wrong('La vecchia cucina è buia. La porta rumoros{M0.o}{F0.a}.') == ['porta rumoros…']


def test_le_persone_restano_come_sono():
    for frase in ('Il tuo Sim è felic{M0.o}{F0.a}.', 'Dopo il lavoro stanc{M0.o}{F0.a}, dormi.',
                  '{0.SimFirstName} è molto ostinat{M0.o}{F0.a}.', 'una persona gelos{M0.o}{F0.a}',
                  'La fa sentire nervos{M0.o}{F0.a}', 'Ora sei {M0.un}{F0.una} Sim Ape!'):
        assert things.wrong(frase) == [], frase


def test_il_numero_e_quello_di_chi_e_nominato():
    assert things.right_person('che {2.String} è addormentat{M0.o}{F0.a}.') == 'che {2.String} è addormentat{M2.o}{F2.a}.'
    for giusta in ('Il cane di {1.String} è stanc{M0.o}{F0.a}.', '{0.String} pensa che sei stanc{M1.o}{F1.a}.'):
        assert things.right_person(giusta) == giusta


def test_volume_non_e_una_parola_rimasta_in_inglese():
    config.set_value('translation', 'destination', 'ITA_IT')
    assert not any(i.code == 'non_tradotta' for i in rules.check_text('He lowers the volume now', 'Abbassa il volume'))


class Ostinato(AiEngine):
    name = 'Ostinato'

    def __init__(self, impara):
        self.impara, self.note = impara, []

    def complete(self, system_prompt, user_message):
        inviati, fine = json.JSONDecoder().raw_decode(user_message)
        self.note.append(user_message[fine:])
        bene = self.impara and 'gender tags' in user_message[fine:]
        return Completion(200, json.dumps({k: 'Il letto rumoroso' if bene else 'Il letto rumoros{M0.o}{F0.a}'
                                           for k in inviati}), 1, 1, 'stop')


def test_il_motore_riprova_e_poi_segnala():
    config.set_value('translation', 'destination', 'ITA_IT')
    testo = 'The squeaky bed'
    buono = Ostinato(True).translate_texts([testo], system_prompt='x')
    assert buono.translations[testo] == 'Il letto rumoroso' and testo not in buono.warnings
    male = Ostinato(False).translate_texts([testo], system_prompt='x')
    assert 'letto' in str(male.warnings[testo][0])
