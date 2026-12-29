# -*- coding: utf-8 -*-

"""Impostazioni dei motori IA (tutto tranne le chiavi, che stanno in credentials.py)."""

from collections import namedtuple
from typing import List

from singletons.config import config

Preset = namedtuple('Preset', 'id name base_url model')

# L'indirizzo è quello a cui si aggiunge /chat/completions. I modelli sono suggerimenti modificabili.
PRESETS: List[Preset] = [
    Preset('deepseek', 'DeepSeek', 'https://api.deepseek.com', 'deepseek-chat'),
    Preset('openrouter', 'OpenRouter', 'https://openrouter.ai/api/v1', ''),
    Preset('ollama', 'Ollama', 'http://localhost:11434/v1', ''),
    Preset('lmstudio', 'LM Studio', 'http://localhost:1234/v1', ''),
    Preset('other', 'Other', '', ''),
]

DEFAULT_CLAUDE_MODEL = 'claude-sonnet-5-5'


def preset_by_id(preset_id: str) -> Preset:
    for p in PRESETS:
        if p.id == preset_id:
            return p
    return PRESETS[-1]


def openai_settings() -> dict:
    return {
        'preset': config.value('ai_openai', 'preset') or 'deepseek',
        'base_url': (config.value('ai_openai', 'base_url') or '').strip().rstrip('/'),
        'model': (config.value('ai_openai', 'model') or '').strip(),
    }


def preset_label(preset: Preset) -> str:
    """Nome del servizio nella lingua dell'interfaccia: 'Ollama (locale)', 'Altro'..."""
    from singletons.messages import msg
    if preset.id == 'other':
        return msg('Other')
    return msg('{} (local)', preset.name) if preset.id in ('ollama', 'lmstudio') else preset.name


def service_label() -> str:
    """Come si chiama, nelle liste dei motori, il servizio scelto: 'Ollama', 'DeepSeek'... (non il nome interno)."""
    from singletons.messages import msg
    preset = preset_by_id(openai_settings()['preset'])
    return msg('OpenAI-compatible') if preset.id == 'other' else preset.name


def claude_model() -> str:
    return (config.value('ai_claude', 'model') or '').strip() or DEFAULT_CLAUDE_MODEL


def budget_usd() -> float:
    """Tetto di spesa per ogni traduzione, in dollari. 0 = nessun limite."""
    try:
        return max(0.0, float(str(config.value('ai', 'budget')).replace(',', '.')))
    except (TypeError, ValueError):
        return 0.0


def set_budget_usd(value: float) -> None:
    config.set_value('ai', 'budget', f'{max(0.0, value):.2f}')


def fallback_engine() -> str:
    """Nome del motore di riserva ('' = nessuno)."""
    return (config.value('ai', 'fallback') or '').strip()
