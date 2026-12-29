# -*- coding: utf-8 -*-
"""Nelle istruzioni date all'IA non deve esserci italiano se non si traduce in italiano (segnalazione 1 su GitHub)."""

import re

import pytest

from engines import ai_base, prompt, review, user_rules
from singletons.config import config

LINGUE = sorted(f'{k}_XX' for k in prompt._LANGUAGE_NAMES if k not in ('ITA', 'ENG'))
ITALIANO = re.compile(r"\b(scegli|nemici|impostazioni|benvenuto|mercato|schiavi|gatti|ciao|stanc\w*|stai|mancano|genere|ostinat\w*|"
                      r"gelos\w*|sopraffatto|italian|della|non è)\b", re.IGNORECASE)


@pytest.fixture(autouse=True)
def senza_file(tmp_path, monkeypatch):
    for modulo, nome in ((prompt, 'RULES_FILE'), (prompt, 'USER_RULES_FILE'), (user_rules, 'USER_FILE')):
        monkeypatch.setattr(modulo, nome, str(tmp_path / (nome + '.yaml')))
    config.set_value('glossary', 'file', str(tmp_path / 'g.yaml'))
    config.set_value('interface', 'language', 'de_DE')


@pytest.mark.parametrize('lingua', LINGUE)
def test_niente_italiano_per_le_altre_lingue(lingua):
    for testo in (prompt.build_system_prompt(destination=lingua), review.review_prompt(destination=lingua)):
        assert ITALIANO.findall(testo) == []
        assert prompt.language_name(lingua) in testo
    assert ITALIANO.findall(ai_base.DEFAULT_SYSTEM_PROMPT) == []


def test_esempi_e_motivo_nella_lingua_giusta():
    p = review.review_prompt(destination='GER_DE')
    assert 'one short sentence in German' in p and 'Erweiterte Beziehungseinstellungen' in p and 'gender tags' not in p
    assert 'gender tags' in review.review_prompt(destination='FRE_FR')
    assert 'one short sentence in German' in review.review_prompt(destination='ITA_IT')
    config.set_value('interface', 'language', 'it_IT')
    p = review.review_prompt(destination='ITA_IT')
    assert 'one short sentence in Italian' in p and 'Scegli {0.String} nemici' in p and 'Sei stanc{M0.o}{F0.a}' in p
    assert p.count('OUTPUT FORMAT') == 1


def test_tag_di_genere_inventati_in_tedesco_scartati():
    from test_review import Revisore, risposta
    config.set_value('translation', 'destination', 'GER_DE')
    e = Revisore(lambda i: risposta({'1': {'translation': 'Du bist müd{M0.o}{F0.a}', 'reason': 'x'}}))
    r = review.review_pairs(e, [('You are tired', 'Du bist müde')])
    assert r.proposals == [] and len(r.failed) == 1
