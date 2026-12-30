# -*- coding: utf-8 -*-
"""Quanto costa tradurre con un servizio IA a pagamento: stima prima di partire, conto durante, stop al tetto."""

import re
import threading
from collections import namedtuple
from typing import Iterable, List, Optional

from engines import ai_config
from singletons.messages import msg

Price = namedtuple('Price', 'input output')         # dollari per milione di token

# Prezzi di listino al 29/12/2026. Per DeepSeek vale la tariffa piena (nelle ore di minor traffico costa la meta').
# Un modello che non e' qui ha prezzo sconosciuto: non si indovina.
PRICES = {
    'claude-fable-5-2': Price(8, 40), 'claude-fable-5-1': Price(10, 50), 'claude-fable-5': Price(10, 50),
    'claude-opus-5-6': Price(4, 20), 'claude-opus-5-5': Price(4, 20), 'claude-opus-5': Price(5, 25),
    'claude-opus-4-8': Price(5, 25), 'claude-opus-4-7': Price(5, 25), 'claude-opus-4-6': Price(5, 25),
    'claude-sonnet-5-6': Price(2, 10), 'claude-sonnet-5-5': Price(2, 10), 'claude-sonnet-5': Price(2, 10),
    'claude-sonnet-4-6': Price(3, 15),
    'claude-haiku-5-5': Price(0.10, 0.50), 'claude-haiku-4-5': Price(1, 5),
    'deepseek-flash': Price(0.30, 1.20), 'deepseek-v4-flash': Price(0.30, 1.20), 'deepseek-v4-pro': Price(1.32, 3.96),
}

CHARS_PER_TOKEN = 3.0        # prudente: in inglese sono circa 4
ROW_TOKENS = 8               # numero della riga e virgolette nella richiesta
OUTPUT_FACTOR = 1.6          # la traduzione e' piu' lunga dell'originale, e qualche riga si rifa'


def list_price(model: str) -> Optional[Price]:
    return PRICES.get(re.sub(r'-20\d{6}$', '', (model or '').strip().lower()))


def cost(price: Price, input_tokens: float, output_tokens: float) -> float:
    return (input_tokens * price.input + output_tokens * price.output) / 1e6


def estimate(price: Price, texts: List[str], prompt_chars: int, groups: int) -> float:
    tokens = sum(len(t) for t in texts) / CHARS_PER_TOKEN + ROW_TOKENS * len(texts)
    return cost(price, tokens + groups * prompt_chars / CHARS_PER_TOKEN, tokens * OUTPUT_FACTOR)


def money(value: float) -> str:
    return '< 0.01' if 0 < value < 0.01 else f'{value:.2f}'


class Meter:
    """Il conto di una traduzione. Ci si ferma PRIMA della richiesta che farebbe passare il tetto."""

    def __init__(self, limit: float, first_call: float = 0.0):
        self.limit = limit
        self.spent = 0.0
        self.biggest = first_call           # quanto potrebbe costare la prossima richiesta

    def add(self, value: float) -> None:
        self.spent += value
        self.biggest = max(self.biggest, value)

    def stop_reason(self) -> Optional[str]:
        if self.limit and self.spent + self.biggest > self.limit:
            return msg('Spending limit reached: the next request would go over {} $. Spent so far: about {} $.',
                       f'{self.limit:.2f}', money(self.spent))
        return None


_lock = threading.Lock()
_active: List[Meter] = []


def start(first_call: float = 0.0) -> Meter:
    meter = Meter(ai_config.budget_usd(), first_call)
    with _lock:
        _active.append(meter)
    return meter


def finish(meter: Optional[Meter]) -> None:
    with _lock:
        if meter in _active:
            _active.remove(meter)


def charge(engine, completion) -> None:
    """Dopo ogni risposta di un servizio (anche quello di riserva): si aggiunge quanto e' costata davvero."""
    price = engine.price if engine.paid else None
    if price is None:
        return
    value = cost(price, completion.input_tokens or 0, completion.output_tokens or 0)
    with _lock:
        for meter in _active:
            meter.add(value)


def stop_reason(engine) -> Optional[str]:
    if not engine.paid or engine.price is None:
        return None
    with _lock:
        meters: Iterable[Meter] = list(_active)
    return next((why for why in (m.stop_reason() for m in meters) if why), None)
