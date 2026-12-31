# -*- coding: utf-8 -*-
"""Parole aggiunte dai modelli attorno ai segnaposto: 'Il/La {0.String} simName ...' (visto con Ollama e aya-expanse)."""

import json

import pytest

from engines import invented, obey, prompt, rules
from engines.ai_base import AiEngine, Completion
from singletons.config import config


@pytest.fixture(autouse=True)
def italiano():
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')


@pytest.mark.parametrize('source, wrong, right', [
    ('{0.String} waves.', 'Il/La {0.String} saluta.', '{0.String} saluta.'),
    ('Hi!\\n{0.String} waves.', 'Ciao!\\nil/la {0.String} saluta.', 'Ciao!\\n{0.String} saluta.'),
    ('{0.SimFirstName} waves.', 'Lo/La {0.SimFirstName} saluta.', '{0.SimFirstName} saluta.'),
])
def test_articolo_doppio_tolto(source, wrong, right):
    assert invented.problems(source, wrong)
    assert rules.fix_text(source, wrong) == right
    assert not invented.problems(source, right)


@pytest.mark.parametrize('source, wrong', [
    ('{0.String} waves.', '{0.String} simName saluta.'),
    ('{0.String} waves.', 'SimFirstName saluta {0.String}.'),
    ('{0.String} waves.', 'String saluta {0.String}.'),
    ("{0.String}'s bag", 'La borsa del/della {0.String}'),
    ("{0.SimFirstName}'s bag", 'La borsa di 0.SimFirstName}'),
])
def test_parole_inventate_segnalate(source, wrong):
    assert invented.problems(source, wrong)
    assert obey.problems(source, wrong)
    assert any(i.message in invented.problems(source, wrong) for i in rules.check_text(source, wrong))


@pytest.mark.parametrize('source, good', [
    ('{0.String} is ready.', '{0.String} è pront{M0.o}{F0.a}.'),
    ('The {0.String} is ready.', 'Il/La {0.String} è pronto.'),                    # l'articolo c'e' nell'originale
    ('Feed this {1.ObjectCatalogName}', 'Nutri questo/questa {1.ObjectCatalogName}'),
    ('Ask Where {1.SimFirstName} Went', 'Chiedi Dove È Andato/a {1.SimFirstName}'),
    ('Lacks trait(s) {1.String}', 'Non ha il/i tratto/i {1.String}'),
    ('Enter the string {0.String}', 'Scrivi la string {0.String}'),
    ('SimName {0.String}', 'SimName {0.String}'),
    ('{0.SimName} waves', '{0.SimName} saluta'),
])
def test_scelte_giuste_non_toccate(source, good):
    assert invented.problems(source, good) == []
    assert invented.clean(source, good) == good


class Modello(AiEngine):
    """Sbaglia le prime `errori` volte, poi traduce bene."""
    name = 'Modello'

    def __init__(self, errori):
        self.errori, self.chiamate = errori, 0

    def complete(self, system, user):
        self.chiamate += 1
        text = 'La borsa del/della {0.String} simName' if self.chiamate <= self.errori else 'La borsa di {0.String}'
        return Completion(200, json.dumps({'1': text}), 1, 1, 'stop')


def test_riga_con_parole_inventate_si_rifa():
    engine = Modello(1)
    result = engine.translate_texts(["{0.String}'s bag"])
    assert engine.chiamate == 2
    assert result.translations == {"{0.String}'s bag": 'La borsa di {0.String}'} and not result.warnings


def test_se_restano_la_riga_e_da_rivedere():
    result = Modello(99).translate_texts(["{0.String}'s bag"])
    assert any('simName' in w for w in result.warnings["{0.String}'s bag"])


def test_istruzione_nel_prompt_di_ogni_lingua():
    assert '(no "Il/La {0.String}")' in prompt.build_system_prompt(destination='ITA_IT')
    other = prompt.build_system_prompt(destination='GER_DE')
    assert 'becomes the name of a person' in other and 'Il/La' not in other and 'ti saluta' not in other
