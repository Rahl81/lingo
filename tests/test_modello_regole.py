# -*- coding: utf-8 -*-
"""Il modello di regole compilato da chi traduce in un'altra lingua deve funzionare davvero."""

import yaml

from engines import prompt, rules
from singletons.config import config


def _compilato(tmp_path, monkeypatch):
    testo = open('regole_modello.yaml', encoding='utf-8').read()
    for riga in ('#  - "Address the player informally."', '#  - {en: woohoo, traduzione: "...",',
                 '#  - {en: "Your Sim is now overwhelmed.", traduzione: "..."}', '#  - {nome: "double space"'):
        assert riga in testo
        testo = testo.replace(riga, riga[1:])
    testo = testo.replace('traduzione: "..."', 'traduzione: "oba"')
    p = tmp_path / 'regole.yaml'
    p.write_text(testo, encoding='utf-8')
    monkeypatch.setattr(prompt, 'RULES_FILE', str(tmp_path / 'manca.yaml'))
    monkeypatch.setattr(prompt, 'USER_RULES_FILE', str(p))


def test_il_modello_vuoto_e_valido():
    data = yaml.safe_load(open('regole_modello.yaml', encoding='utf-8'))
    assert data['lingua_destinazione'] == 'POR_BR' and not data['glossario']
    assert prompt.build_system_prompt('regole_modello.yaml', source='ENG_US', destination='POR_BR')


def test_modello_compilato_vale_per_la_sua_lingua(tmp_path, monkeypatch):
    _compilato(tmp_path, monkeypatch)
    text = prompt.build_system_prompt(source='ENG_US', destination='POR_BR')
    assert 'Address the player informally.' in text and '"woohoo" -> "oba"' in text
    assert '"Your Sim is now overwhelmed." -> "oba"' in text and 'ITALIAN' not in text
    assert rules.fix_text('a b', 'a   b', destination='POR_BR') == 'a b'
    assert any(i.code == 'glossario' for i in rules.check_text('woohoo now', 'agora', destination='POR_BR'))
    other = prompt.build_system_prompt(source='ENG_US', destination='FRE_FR')
    assert 'Address the player informally.' not in other and 'woohoo' not in other


def test_il_glossario_dell_utente_vale_in_ogni_lingua(tmp_path, monkeypatch):
    monkeypatch.setattr(prompt, 'RULES_FILE', str(tmp_path / 'manca.yaml'))
    monkeypatch.setattr(prompt, 'USER_RULES_FILE', str(tmp_path / 'manca2.yaml'))
    g = tmp_path / 'glossario_utente.yaml'
    g.write_text('glossario:\n  - {en: Whim, it: Desejo, maiuscole: segue}\n', encoding='utf-8')
    config.set_value('glossary', 'file', str(g))
    assert '"Whim" -> "Desejo"' in prompt.build_system_prompt(source='ENG_US', destination='POR_BR')
