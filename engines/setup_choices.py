# -*- coding: utf-8 -*-
"""Il motore di traduzione proposto al primo avvio: quali ci sono, quali sono gia' pronti su questo PC, quale consigliare."""

from collections import namedtuple
from typing import List

from engines import ai_config, credentials, ollama_tools
from singletons.config import config

Choice = namedtuple('Choice', 'id name engine note ready')

FREE_LIMITED = 'Free, no registration. After many requests it can stop answering for a while.'
FREE_DAILY = 'Free, no registration, with a daily limit.'
ON_PC = 'Free on your PC: it needs Ollama and a downloaded model.'
PAID_KEY = 'Paid service: it needs your API key.'
DEEPL_KEY = 'It needs your API key (there is a free plan).'


def ollama_models() -> List[str]:
    """I modelli gia' scaricati (lista vuota se Ollama non c'e' o e' spento)."""
    return ollama_tools.installed_models(timeout=1.0) or []


def choices(models: List[str]) -> List[Choice]:
    deepseek = ai_config.openai_settings()['preset'] == 'deepseek' and credentials.has_key(credentials.KEY_OPENAI)
    return [
        Choice('google', 'Google', 'Google', FREE_LIMITED, True),
        Choice('mymemory', 'MyMemory', 'MyMemory', FREE_DAILY, True),
        Choice('ollama', 'Ollama', 'OpenAI-compatibile', ON_PC, bool(models)),
        Choice('deepseek', 'DeepSeek', 'OpenAI-compatibile', PAID_KEY, deepseek),
        Choice('claude', 'Claude', 'Claude', PAID_KEY, credentials.has_key(credentials.KEY_CLAUDE)),
        Choice('deepl', 'DeepL', 'DeepL', DEEPL_KEY, credentials.has_key(credentials.KEY_DEEPL)),
    ]


def recommended(items: List[Choice]) -> str:
    """Il primo gia' pronto tra quelli che traducono meglio; altrimenti Google, che non chiede niente."""
    ready = {c.id for c in items if c.ready}
    return next((i for i in ('ollama', 'deepseek', 'claude', 'deepl') if i in ready), 'google')


def apply(choice: Choice, models: List[str]) -> None:
    config.set_value('api', 'engine', choice.engine)
    if choice.id in ('ollama', 'deepseek'):
        preset = ai_config.preset_by_id(choice.id)
        model = preset.model
        if choice.id == 'ollama' and models:
            best = ollama_tools.best_model(ollama_tools.vram_gb(ollama_tools.gpu_info())).tag
            model = best if ollama_tools.is_installed(best, models) else models[0]
        config.set_value('ai_openai', 'preset', preset.id)
        config.set_value('ai_openai', 'base_url', preset.base_url)
        config.set_value('ai_openai', 'model', model)
