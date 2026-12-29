# -*- coding: utf-8 -*-

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import engines
from engines.base import TranslationEngine, Response
from singletons.translator import translator


class FakeEngine(TranslationEngine):
    name = 'Fake'

    def __init__(self, status=200):
        self.status = status
        self.received = None

    def translate(self, text):
        self.received = text
        if self.status != 200:
            return Response(self.status, 'errore')
        return Response(200, text.upper())


def test_segnaposto_estratti_e_reinseriti():
    testo = 'Hello {0.SimFirstName}, <b>welcome</b>!'
    modificato, segnaposto = engines.extract_placeholders(testo)
    assert segnaposto == ['{0.SimFirstName}', '<b>', '</b>']
    assert modificato == 'Hello (0), (1)welcome(2)!'
    assert engines.insert_placeholders(modificato, segnaposto) == testo


def test_translate_ripristina_segnaposto_e_a_capo(monkeypatch):
    fake = FakeEngine()
    monkeypatch.setitem(engines.ENGINES, 'fake', fake)
    r = engines.translate('Fake', 'Hi {0.SimFirstName}\\nbye')
    assert r.status_code == 200
    # il motore riceve (0) e un vero a capo; il risultato torna con \n letterale e segnaposto originale
    assert fake.received == 'Hi (0)\nbye'
    assert r.text == 'Hi {0.SimFirstName}\\nbye'          # il TUTTO MAIUSCOLO che l'originale non ha si toglie


def test_errore_del_motore_restituito_senza_modifiche(monkeypatch):
    monkeypatch.setitem(engines.ENGINES, 'fake', FakeEngine(status=429))
    r = engines.translate('fake', 'Hello')
    assert r == Response(429, 'errore')


def test_motore_sconosciuto_usa_google(monkeypatch):
    fake = FakeEngine()
    monkeypatch.setitem(engines.ENGINES, 'google', fake)
    assert engines.translate('inesistente', 'Hello').text == 'Hello' and fake.received == 'Hello'


def test_motori_disponibili_senza_chiave_deepl():
    nomi = engines.available_engines()
    assert nomi[:2] == ['Google', 'MyMemory']


def test_facciata_compatibile():
    assert translator.available
    assert 'Google' in translator.engines
    assert translator.extract_placeholders('a {0.X} b')[1] == ['{0.X}']


def test_google_estrae_la_traduzione(monkeypatch):
    from types import SimpleNamespace
    from engines import google
    html_finto = '<div class="result-container">Ciao &amp; benvenuto</div>'
    monkeypatch.setattr(google, 'get_with_retry',
                        lambda *a, **k: (SimpleNamespace(status_code=200, content=html_finto.encode()), None))
    monkeypatch.setattr(google.languages, '_Languages__destination', None, raising=False)
    monkeypatch.setattr(type(google.languages), 'destination',
                        property(lambda self: SimpleNamespace(google='it')), raising=False)
    r = google.GoogleEngine().translate('Hello')
    assert r == Response(200, 'Ciao & benvenuto')
