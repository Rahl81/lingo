# -*- coding: utf-8 -*-

"""Frasi tra parentesi con Ollama: risposta obbligata in JSON, parentesi non raddoppiate, righe fallite nel registro."""

import json
import logging

import pytest

from engines.ai_base import repair_brackets
from finestra_traduzione_aiuto import apri_finestra, aspetta, nuova_riga
from test_lingo_202 import motore, ollama  # noqa: F401  (fixture)
from utils.app_log import log


def test_ollama_deve_rispondere_in_json(ollama):
    o = ollama()
    motore().translate_texts(['(From Using The Toilet)'])
    assert o.richieste[0][1]['format'] == 'json'


@pytest.mark.parametrize('originale, risposta, attesa', [
    ('(From Using The Toilet)', "((Dall'uso del bagno))", "(Dall'uso del bagno)"),
    ('(From Using The Toilet)', "((Dall'uso del bagno)", "(Dall'uso del bagno)"),
    ('(From Using The Toilet)', "(Dall'uso del bagno)", "(Dall'uso del bagno)"),
    ('(From Using The Toilet)', "Dall'uso del bagno", "(Dall'uso del bagno)"),
    ('((Debug))', '((Debug))', '((Debug))'),
    ('(a) or (b)', '((a) o (b))', '((a) o (b))'),
    ('(Big) Day', '((Gran) Giorno', '((Gran) Giorno'),
    ('(From Using The Toilet)', "(- Dopo l'Uso del WC -)", "(Dopo l'Uso del WC)"),
    ('(From Using The Toilet)', '($Da Utilizzare Il Bagno$)', '(Da Utilizzare Il Bagno)'),
    ('(From Using The Toilet)', '(Dal Water-Closet)', '(Dal Water-Closet)'),
    ('(From Using The Toilet)', '((Utilizzando il Bagno)}', '(Utilizzando il Bagno)'),
    ('Add Milk', '**Aggiungi Latte**', 'Aggiungi Latte'),
    ('Add Milk', '*Aggiungi Latte*', 'Aggiungi Latte'),
    ('(Add Milk)', '**(Aggiungi Latte)**', '(Aggiungi Latte)'),
    ('Add **Milk**', 'Aggiungi **Latte**', 'Aggiungi **Latte**'),
    ('*sigh*', '*sospiro*', '*sospiro*'),
    ('(-5 Energy)', '(-5 Energia)', '(-5 Energia)'),
])
def test_parentesi_raddoppiate(originale, risposta, attesa):
    assert repair_brackets(originale, risposta) == attesa


def test_la_riga_non_tradotta_finisce_nel_registro(ollama, monkeypatch, caplog):  # noqa: F811
    from engines.ai_base import Completion
    from engines.openai_compat import OpenAICompatEngine
    ollama()
    monkeypatch.setattr(OpenAICompatEngine, 'complete_group', lambda *a, **k: Completion(200, 'non sono JSON'))
    riga = nuova_riga(1, 'Frase segreta del mod')
    _, finestra = apri_finestra(monkeypatch, [riga])
    monkeypatch.setattr(log, 'propagate', True)
    finestra.showEvent(None)
    finestra.rb_all.setChecked(True)
    with caplog.at_level(logging.INFO, logger=log.name):
        finestra.translate(from_scratch=True)
        aspetta(finestra)
    registro = '\n'.join(r.getMessage() for r in caplog.records)
    assert 'pkg' in registro and riga.id_hex in registro and 'JSON' in registro
    assert riga.instance_hex in registro
    assert 'Frase segreta' not in registro          # i testi dei mod nel registro non ci vanno
