# -*- coding: utf-8 -*-

"""Traduzione con Ollama attraverso la sua API (/api/chat), invece di quella compatibile OpenAI.

Serve a tre cose che l'altra non permette: leggere la risposta mentre arriva (la barra si muove), spegnere il
"ragionamento" dei modelli come Qwen3 (per tradurre non serve e fa perdere più della metà del tempo) e chiedere una
memoria di lavoro abbastanza grande per le regole (quella predefinita può tagliare l'inizio del messaggio).
"""

import json
from typing import Callable, Optional

import requests

from engines import http
from engines.ai_base import Completion
from engines.base import USER_AGENT
from singletons.messages import msg

CONNECT_TIMEOUT = 10
READ_TIMEOUT = 600          # il primo caricamento del modello dal disco può durare minuti: lo Stop resta immediato
CONTEXT_SIZES = (4096, 8192, 16384, 32768)


def is_ollama(settings: dict) -> bool:
    return settings.get('preset') == 'ollama' or ':11434' in (settings.get('base_url') or '')


def native_url(base_url: str) -> str:
    """'http://localhost:11434/v1' -> 'http://localhost:11434/api/chat'"""
    base = (base_url or '').rstrip('/')
    if base.endswith('/v1'):
        base = base[:-3]
    return base.rstrip('/') + '/api/chat'


def context_size(system_prompt: str, user_message: str) -> int:
    """Memoria di lavoro (in token) che basta per regole, testi e risposta; la più piccola possibile, perché occupa
    memoria video. Stima prudente: 3 caratteri per token, e una risposta lunga il doppio del testo."""
    need = len(system_prompt) // 3 + len(user_message) + 300
    return next((size for size in CONTEXT_SIZES if size >= need), CONTEXT_SIZES[-1])


def _error_text(data) -> str:
    return str(data.get('error') or '').strip()[:300] if isinstance(data, dict) else ''


def _failure(code: int, detail: str, model: str) -> Completion:
    if code == 404 or 'not found' in detail.lower():
        return Completion(404, msg('The model "{}" is not on this computer. Open Options > AI engines, choose a model marked '
                                   '"installed" (or press "Download the model") and then "Use this model".', model))
    if 'memory' in detail.lower():
        return Completion(507, msg('The model "{}" does not fit in the memory of this computer: choose a smaller one in '
                                   'Options > AI engines.', model) + f' ({detail})')
    return Completion(code, msg('Ollama answered with error {}.', code) + (f' ({detail})' if detail else ''))


def chat(base_url: str, model: str, system_prompt: str, user_message: str, key: Optional[str] = None,
         on_text: Optional[Callable[[str], None]] = None) -> Completion:
    """Una richiesta. `on_text` riceve il testo arrivato fin lì. Lo Stop (http.cancel_event) ha effetto subito."""
    abandoned = {'yes': False}

    def work() -> Completion:
        headers = {'User-Agent': USER_AGENT}
        if key:
            headers['Authorization'] = f'Bearer {key}'
        size = context_size(system_prompt, user_message)
        body = {
            'model': model,
            'messages': [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': user_message}],
            'stream': True,
            'think': False,
            'format': 'json',                        # senza, certi modelli sbagliano le virgolette: risposta illeggibile
            'options': {'temperature': 0.3, 'num_ctx': size,
                        'num_predict': max(512, 2 * len(user_message))},     # un modello che si ripete non va avanti all'infinito
        }
        session = requests.Session()
        session.trust_env = False                # Ollama è sul PC o sulla propria rete: mai passare da un proxy
        with session, session.post(native_url(base_url), json=body, headers=headers, stream=True,
                                   timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)) as response:
            if response.status_code != 200:
                try:
                    detail = _error_text(response.json())
                except ValueError:
                    detail = ''
                return _failure(response.status_code, detail, model)

            text = ''
            for line in response.iter_lines():
                if abandoned['yes']:             # chiudendo la risposta Ollama smette di lavorare
                    return Completion(http.CODICE_ANNULLATO, '')
                if not line:
                    continue
                data = json.loads(line)
                if data.get('error'):
                    return _failure(500, _error_text(data), model)
                piece = (data.get('message') or {}).get('content') or ''
                if piece:
                    text += piece
                    if on_text:
                        on_text(text)
                if data.get('done'):
                    return Completion(200, text, int(data.get('prompt_eval_count') or 0),
                                      int(data.get('eval_count') or 0), str(data.get('done_reason') or ''))
            return Completion(502, msg('Ollama stopped before the end of the answer. Try again.'))

    try:
        return http.interruptible(work)
    except http.Cancelled:
        abandoned['yes'] = True
        return Completion(http.CODICE_ANNULLATO, msg('Translation stopped.'))
    except requests.Timeout:
        return Completion(504, msg('Ollama took too long to answer. A smaller model can help (Options > AI engines).'))
    except requests.RequestException:
        return Completion(503, msg('Ollama does not answer. It may be closed, or updating itself: open Options > AI engines, press '
                                   '"Check again" and, if needed, "Start Ollama".'))
    except (ValueError, AttributeError, TypeError):
        return Completion(502, msg('The answer of the AI service was not understood: check that the address belongs to an '
                                   'OpenAI-compatible service.'))
