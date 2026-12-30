# -*- coding: utf-8 -*-

"""Impostazioni dei motori IA (tutto tranne le chiavi, che stanno in credentials.py)."""

from collections import namedtuple
from urllib.parse import urlparse
from typing import List

from singletons.config import config

Preset = namedtuple('Preset', 'id name base_url model')

# L'indirizzo è quello a cui si aggiunge /chat/completions. I modelli sono suggerimenti modificabili.
PRESETS: List[Preset] = [
    Preset('deepseek', 'DeepSeek', 'https://api.deepseek.com', 'deepseek-flash'),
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
    base_url = (config.value('ai_openai', 'base_url') or '').strip().rstrip('/')
    model = (config.value('ai_openai', 'model') or '').strip()
    if model == 'deepseek-chat' and is_deepseek(base_url):
        model = 'deepseek-flash'            # nome ritirato da DeepSeek il 24/07/2026: chi l'aveva salvato usa quello nuovo
    return {
        'preset': config.value('ai_openai', 'preset') or 'deepseek',
        'base_url': base_url,
        'model': model,
    }


def is_deepseek(base_url: str) -> bool:
    """Il servizio di DeepSeek stesso (non un altro che ne offre i modelli)."""
    return (urlparse(base_url if '://' in base_url else 'https://' + base_url).hostname or '').lower() == 'api.deepseek.com'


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


def own_price():
    """Prezzo del servizio scritto dall'utente (dollari per milione di token), o None. Vale per il servizio compatibile OpenAI."""
    from engines.spending import Price
    values = []
    for name in ('price_in', 'price_out'):
        try:
            values.append(max(0.0, float(str(config.value('ai_openai', name)).replace(',', '.'))))
        except (TypeError, ValueError):
            values.append(0.0)
    return Price(*values) if any(values) else None


def fallback_engine() -> str:
    """Nome del motore di riserva ('' = nessuno)."""
    return (config.value('ai', 'fallback') or '').strip()
