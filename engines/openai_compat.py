# -*- coding: utf-8 -*-

"""Motore per qualsiasi servizio compatibile con l'API OpenAI (chat/completions):
DeepSeek, OpenRouter, Ollama, LM Studio e simili. Indirizzo, modello e chiave si impostano nelle Opzioni."""

from urllib.parse import urlparse

from engines import ai_config, credentials
from engines.ai_base import AiEngine, Completion
from engines.http import Throttle, post_json_with_retry
from engines.base import USER_AGENT

# Servizi sul proprio PC o sulla propria rete: la chiave può non servire
_LOCAL_SUFFIXES = ('.local', '.lan', '.home')


def is_local_address(base_url: str) -> bool:
    host = (urlparse(base_url if '://' in base_url else 'http://' + base_url).hostname or '').lower()
    return (host in ('localhost', '::1') or host.startswith('127.') or host.startswith('192.168.')
            or host.startswith('10.') or host.endswith(_LOCAL_SUFFIXES))


def error_message(response) -> str:
    """Messaggio d'errore del servizio, breve e senza dati sensibili."""
    try:
        body = response.json()
        err = body.get('error', body) if isinstance(body, dict) else {}
        detail = err.get('message') if isinstance(err, dict) else str(err)
    except Exception:
        detail = (response.text or '')[:200]
    detail = (detail or '').strip().replace('\n', ' ')[:200]
    return f' ({detail})' if detail else ''


class OpenAICompatEngine(AiEngine):
    name = 'OpenAI-compatibile'
    timeout = 180  # i modelli locali possono essere lenti

    def __init__(self):
        self._throttle = Throttle(self.min_interval)

    @property
    def available(self) -> bool:
        s = ai_config.openai_settings()
        if not (s['base_url'] and s['model']):
            return False
        return credentials.has_key(credentials.KEY_OPENAI) or is_local_address(s['base_url'])

    def complete(self, system_prompt: str, user_message: str) -> Completion:
        s = ai_config.openai_settings()
        if not s['base_url']:
            return Completion(400, 'Manca l\'indirizzo del servizio IA: impostalo in Opzioni > Motori IA.')
        if not s['model']:
            return Completion(400, 'Manca il nome del modello: impostalo in Opzioni > Motori IA.')

        try:
            key = credentials.get_key(credentials.KEY_OPENAI)
        except credentials.CredentialError as e:
            return Completion(500, str(e))
        if not key and not is_local_address(s['base_url']):
            return Completion(401, 'Manca la chiave API del servizio IA: inseriscila in Opzioni > Motori IA.')

        headers = {'Content-Type': 'application/json', 'User-Agent': USER_AGENT}
        if key:
            headers['Authorization'] = f'Bearer {key}'

        body = {
            'model': s['model'],
            'messages': [{'role': 'system', 'content': system_prompt},
                         {'role': 'user', 'content': user_message}],
            'temperature': 0.3,
            'stream': False,
        }

        url = s['base_url'] + '/chat/completions'
        response, error = post_json_with_retry(url, body, headers, self._throttle, 'Il servizio IA',
                                               timeout=self.timeout)
        if error:
            return Completion(error.status_code, error.text)

        code = response.status_code
        if code in (401, 403):
            return Completion(code, 'Chiave API non valida o senza permessi' + error_message(response) + '.')
        if code == 402:
            return Completion(code, 'Credito insufficiente presso il servizio IA' + error_message(response) + '.')
        if code == 404:
            return Completion(code, 'Indirizzo o modello non trovato: controlla le Opzioni'
                              + error_message(response) + '.')
        if code != 200:
            return Completion(code, f'Errore {code} dal servizio IA' + error_message(response) + '.')

        try:
            data = response.json()
            choice = data['choices'][0]
            message = choice.get('message') or {}
            text = message.get('content') or ''
            finish = choice.get('finish_reason') or ''
            if message.get('refusal'):
                finish = 'refusal'
            usage = data.get('usage') or {}
            return Completion(200, text, int(usage.get('prompt_tokens') or 0),
                              int(usage.get('completion_tokens') or 0), finish)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            return Completion(502, 'Risposta del servizio IA non riconosciuta: '
                                   'controlla che l\'indirizzo sia quello di un servizio compatibile OpenAI.')
