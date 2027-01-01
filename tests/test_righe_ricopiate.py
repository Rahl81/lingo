# -*- coding: utf-8 -*-
"""Un modello piccolo a volte ricopia l'inglese di tutto il gruppo: le righe si richiedono, dicendolo."""

import json

from engines.ai_base import AiEngine, Completion


class Ricopia(AiEngine):
    """Ricopia l'inglese finché non gli si dice di non farlo; 'Orb Plant Curry' lo traduce solo da solo,
    'Blood Moon Bar' mai."""
    name = 'Ricopia'

    def __init__(self):
        self.chiamate = []

    def complete(self, system_prompt, user_message):
        inviati, fine = json.JSONDecoder().raw_decode(user_message)
        avvisato = 'copied' in user_message[fine:]
        self.chiamate.append((list(inviati.values()), avvisato))
        risposta = {k: v if not avvisato or v == 'Blood Moon Bar' or (v == 'Orb Plant Curry' and len(inviati) > 1)
                    else 'IT:' + v for k, v in inviati.items()}
        return Completion(200, json.dumps(risposta), 1, 1, 'stop')


def test_righe_ricopiate_si_richiedono():
    motore = Ricopia()
    testi = ['Golden Flan', 'Orb Plant Curry', 'Blood Moon Bar', 'Serve Golden Flan']
    esito = motore.translate_texts(testi, system_prompt='x', max_items=10)
    assert esito.translations['Golden Flan'] == 'IT:Golden Flan'
    assert esito.translations['Serve Golden Flan'] == 'IT:Serve Golden Flan'
    assert esito.translations['Orb Plant Curry'] == 'IT:Orb Plant Curry'          # all'ultimo giro una alla volta
    assert esito.translations['Blood Moon Bar'] == 'Blood Moon Bar' and not esito.failed   # resta, segnata dal controllo
    assert motore.chiamate[0][1] is False and len(motore.chiamate) == 4


def test_nomi_singoli_e_sigle_non_si_richiedono():
    motore = Ricopia()
    motore.translate_texts(['Lilith', 'WW DP'], system_prompt='x')
    assert len(motore.chiamate) == 1
