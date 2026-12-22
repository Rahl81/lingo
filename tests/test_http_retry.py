# -*- coding: utf-8 -*-

import os
import sys
from types import SimpleNamespace

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines import http
from engines.http import Throttle, get_with_retry, parse_retry_after, CODICE_ANNULLATO


def risposta(codice, testo='', headers=None):
    return SimpleNamespace(status_code=codice, content=testo.encode('utf-8'), headers=headers or {})


@pytest.fixture
def rete(monkeypatch):
    """Rete finta: restituisce in ordine le risposte indicate e registra le pause richieste."""
    stato = SimpleNamespace(risposte=[], chiamate=0, pause=[])

    def finto_get(url, params=None, headers=None, timeout=None):
        stato.chiamate += 1
        r = stato.risposte.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    def finta_pause(secondi):
        stato.pause.append(secondi)
        return True

    monkeypatch.setattr(http, 'make_session', lambda: SimpleNamespace(get=finto_get))
    monkeypatch.setattr(http, 'pause', finta_pause)
    http.cancel_event.clear()
    return stato


def chiama(throttle=None):
    return get_with_retry('http://x', {}, {}, throttle or Throttle(0), 'Google')


def test_ok_al_primo_tentativo(rete):
    rete.risposte = [risposta(200, 'ciao')]
    req, errore = chiama()
    assert errore is None and req.status_code == 200
    assert rete.chiamate == 1


def test_429_poi_ok_attesa_crescente(rete):
    rete.risposte = [risposta(429), risposta(429), risposta(200)]
    req, errore = chiama()
    assert errore is None and req.status_code == 200
    assert rete.chiamate == 3
    assert [p for p in rete.pause if p > 0] == [5.0, 10.0]


def test_retry_after_rispettato(rete):
    rete.risposte = [risposta(429, headers={'Retry-After': '17'}), risposta(200)]
    req, errore = chiama()
    assert req.status_code == 200
    assert 17.0 in rete.pause


def test_429_continuo_messaggio_chiaro(rete):
    rete.risposte = [risposta(429) for _ in range(5)]
    req, errore = chiama()
    assert req is None
    assert errore.status_code == 429
    assert 'bloccato temporaneamente' in errore.text and '5 tentativi' in errore.text
    assert rete.chiamate == 5
    assert [p for p in rete.pause if p > 0] == [5.0, 10.0, 20.0, 40.0]


def test_attesa_massima_60_secondi(rete):
    rete.risposte = [risposta(500) for _ in range(5)]
    chiama()
    assert max(rete.pause) <= 60.0


def test_codice_non_ritentabile_restituito_subito(rete):
    rete.risposte = [risposta(404)]
    req, errore = chiama()
    assert errore is None and req.status_code == 404
    assert rete.chiamate == 1


def test_errore_di_rete_ritentato(rete):
    rete.risposte = [requests.ConnectionError('giù'), risposta(200)]
    req, errore = chiama()
    assert errore is None and req.status_code == 200
    assert rete.chiamate == 2


def test_errore_di_rete_continuo(rete):
    rete.risposte = [requests.Timeout('lento') for _ in range(5)]
    req, errore = chiama()
    assert req is None and 'non riuscita' in errore.text


def test_interruzione_utente_durante_attesa(rete, monkeypatch):
    rete.risposte = [risposta(429), risposta(200)]
    esiti = iter([True, False])  # 1a pausa (turno) ok, poi l'utente preme Stop durante l'attesa del retry
    monkeypatch.setattr(http, 'pause', lambda s: next(esiti))
    req, errore = chiama()
    assert req is None and errore.status_code == CODICE_ANNULLATO
    assert rete.chiamate == 1


def test_pausa_minima_tra_richieste(monkeypatch):
    pause = []
    monkeypatch.setattr(http, 'pause', lambda s: pause.append(round(s, 2)) or True)
    orologio = iter([100.0, 100.0, 100.4, 100.4, 105.0, 105.0])
    monkeypatch.setattr(http.time, 'monotonic', lambda: next(orologio))
    t = Throttle(1.5)
    assert t.wait_turn() and t.wait_turn() and t.wait_turn()
    # 1a: nessuna richiesta prima (attende poco o nulla); 2a: ~1,1 s dopo 0,4 s; 3a: già passato abbastanza
    assert pause[1] == 1.1
    assert pause[2] < 0


def test_parse_retry_after():
    assert parse_retry_after('30') == 30.0
    assert parse_retry_after('9999') == 120.0
    assert parse_retry_after('Wed, 21 Oct 2026 07:28:00 GMT') is None
    assert parse_retry_after(None) is None
