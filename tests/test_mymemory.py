# -*- coding: utf-8 -*-

import json

import pytest

from engines import mymemory


class Risposta:
    def __init__(self, contenuto, codice=200):
        self.status_code = codice
        self._c = contenuto

    def json(self):
        return self._c


def traduci(monkeypatch, contenuto, testo='Hello'):
    monkeypatch.setattr(mymemory, 'get_with_retry', lambda *a, **k: (Risposta(contenuto), None))
    return mymemory.MyMemoryEngine().translate(testo)


def test_traduzione_normale(monkeypatch):
    r = traduci(monkeypatch, {'responseData': {'translatedText': 'Ciao'}, 'quotaFinished': False, 'responseStatus': 200})
    assert (r.status_code, r.text) == (200, 'Ciao')


@pytest.mark.parametrize('contenuto', [
    {'responseData': {'translatedText': 'MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY.'}},
    {'responseData': {'translatedText': 'qualsiasi'}, 'quotaFinished': True},
    {'responseData': {'translatedText': 'qualsiasi'}, 'responseStatus': 429}])
def test_limite_giornaliero_non_diventa_una_traduzione(monkeypatch, contenuto):
    r = traduci(monkeypatch, contenuto)
    assert r.status_code == 429 and 'finito le traduzioni gratuite' in r.text and 'WARNING' not in r.text


def test_lingue_uguali(monkeypatch):
    r = traduci(monkeypatch, {'responseData': {'translatedText': 'PLEASE SELECT TWO DISTINCT LANGUAGES'}})
    assert r.status_code == 400


def test_risposta_illeggibile(monkeypatch):
    assert traduci(monkeypatch, {'altro': 1}).status_code == 500
