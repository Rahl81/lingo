# -*- coding: utf-8 -*-
"""Parole inglesi rimaste dentro una frase italiana: si richiedono al motore e, se restano, si segnalano."""

import json

from engines import leftover, rules
from engines.ai_base import AiEngine, Completion
from singletons.config import config

COMUNI = leftover.common_words(["I haven't found my soulmate yet.", 'a cupcake and a computer', 'Talk to Lilith'])


def test_parole_rimaste():
    config.set_value('translation', 'destination', 'ITA_IT')
    assert leftover.left('Ask About Soulmate', 'Chiedi sul Soulmate', COMUNI) == ['Soulmate']
    assert leftover.left('Soulmates', 'Soulmates', COMUNI) == ['Soulmates']
    assert leftover.left('Talk to Lilith', 'Parla con Lilith', COMUNI) == []                # nome proprio
    assert leftover.left('Serve Cupcake', 'Servi il Cupcake', COMUNI) == []                 # si dice così
    assert leftover.left('Ask {0.SimFirstName} About Soulmate', "Chiedi a {0.SimFirstName} dell'Anima Gemella", COMUNI) == []
    assert leftover.left('Ask About Soulmate', 'Frag nach Soulmate', COMUNI, 'GER_DE') == []


def test_controlla_traduzioni_segnala_la_riga():
    config.set_value('translation', 'destination', 'ITA_IT')
    codici = [i.code for i in rules.check_text('Think about my soulmate', 'Pensare al mio soulmate')]
    assert 'non_tradotta' in codici


class Mezzo(AiEngine):
    name = 'Mezzo'

    def __init__(self, impara):
        self.impara, self.note = impara, []

    def complete(self, system_prompt, user_message):
        inviati, fine = json.JSONDecoder().raw_decode(user_message)
        self.note.append(user_message[fine:])
        bene = self.impara and 'soulmate' in user_message[fine:].lower()
        return Completion(200, json.dumps({k: "Chiedi sull'Anima Gemella" if bene else 'Chiedi sul Soulmate'
                                           for k in inviati}), 1, 1, 'stop')


def test_il_motore_riprova_e_poi_segnala():
    config.set_value('translation', 'destination', 'ITA_IT')
    testo = 'Ask About Soulmate'
    buono = Mezzo(True).translate_texts([testo], system_prompt='x', common={'soulmate'})
    assert buono.translations[testo] == "Chiedi sull'Anima Gemella" and testo not in buono.warnings
    testardo = Mezzo(False)
    esito = testardo.translate_texts([testo], system_prompt='x', common={'soulmate'})
    assert esito.translations[testo] == 'Chiedi sul Soulmate' and 'Soulmate' in str(esito.warnings[testo][0])
    assert len(testardo.note) == 3
