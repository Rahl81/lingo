# -*- coding: utf-8 -*-
"""Se Google non risponde Lingo chiede se provare con MyMemory."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

import engines
from engines.base import Response, TranslationEngine
from finestra_traduzione_aiuto import apri_finestra, aspetta, nuova_riga
from singletons.config import config


class Finto(TranslationEngine):
    def __init__(self, name, risposta):
        self.name, self.risposta, self.chiamate = name, risposta, []

    def translate(self, text):
        self.chiamate.append(text)
        return self.risposta(text)


@pytest.fixture
def motori(monkeypatch):
    def google(text):                      # la prima riga riesce, poi Google blocca
        return Response(200, 'uno') if text == 'one' else Response(429, 'Google blocca le richieste')

    g = Finto('Google', google)
    m = Finto('MyMemory', lambda text: Response(200, {'two': 'due', 'three': 'tre'}[text]))
    monkeypatch.setitem(engines.ENGINES, 'google', g)
    monkeypatch.setitem(engines.ENGINES, 'mymemory', m)
    config.set_value('api', 'engine', 'Google')
    return g, m


def _traduci(monkeypatch, risposta_utente):
    from windows import mymemory_offer
    domande = []
    monkeypatch.setattr(mymemory_offer, 'ask', lambda parent: domande.append(1) or risposta_utente)
    righe = [nuova_riga(i, t) for i, t in enumerate(('one', 'two', 'three'), 1)]
    td, finestra = apri_finestra(monkeypatch, righe)
    finestra.showEvent(None)
    finestra.translate(from_scratch=True)
    aspetta(finestra)
    aspetta(finestra)
    return righe, domande


def test_se_accetto_finisce_con_mymemory_solo_le_righe_rimaste(motori, monkeypatch):
    google, mymemory = motori
    righe, domande = _traduci(monkeypatch, True)
    assert [r.translate.lower() for r in righe] == ['uno', 'due', 'tre']
    assert mymemory.chiamate == ['two', 'three'] and domande == [1]
    assert config.value('api', 'engine') == 'Google'        # il motore scelto non cambia


def test_se_rifiuto_le_righe_restano(motori, monkeypatch):
    righe, domande = _traduci(monkeypatch, False)
    assert [r.translate.lower() for r in righe] == ['uno', 'two', 'three'] and domande == [1]
    assert motori[1].chiamate == []


def test_la_domanda_vale_solo_per_google():
    from windows import mymemory_offer
    assert mymemory_offer.possible('Google') and not mymemory_offer.possible('MyMemory') \
        and not mymemory_offer.possible('DeepL')
