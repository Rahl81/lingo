# -*- coding: utf-8 -*-

"""Motore per qualsiasi servizio compatibile con l'API OpenAI (chat/completions):
DeepSeek, OpenRouter, Ollama, LM Studio e simili. Indirizzo, modello e chiave si impostano nelle Opzioni."""

from urllib.parse import urlparse

from engines import ai_config, credentials, ollama_chat
from engines.ai_base import AiEngine, Completion
from engines.http import Throttle, post_json_with_retry
from engines.base import USER_AGENT
from singletons.messages import msg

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

    @property
    def label(self) -> str:
        return ai_config.service_label()

    @property
    def slow(self) -> bool:
        return is_local_address(ai_config.openai_settings()['base_url'])

    @property
    def paid(self) -> bool:
        return not self.slow and not ai_config.openai_settings()['model'].endswith(':free')      # OpenRouter: modelli gratuiti

    @property
    def price(self):
        from engines import spending
        return ai_config.own_price() or spending.list_price(ai_config.openai_settings()['model'])

    def complete(self, system_prompt: str, user_message: str) -> Completion:
        return self.complete_group(system_prompt, user_message)

    def complete_group(self, system_prompt: str, user_message: str, on_text=None) -> Completion:
        s = ai_config.openai_settings()
        if not s['base_url']:
            return Completion(400, msg('The address of the AI service is missing: set it in Options > AI engines.'))
        if not s['model']:
            return Completion(400, msg('The name of the model is missing: set it in Options > AI engines.'))

        try:
            key = credentials.get_key(credentials.KEY_OPENAI)
        except credentials.CredentialError as e:
            return Completion(500, str(e))
        if not key and not is_local_address(s['base_url']):
            return Completion(401, msg('The API key of the AI service is missing: enter it in Options > AI engines.'))

        if ollama_chat.is_ollama(s):
            return ollama_chat.chat(s['base_url'], s['model'], system_prompt, user_message, key, on_text)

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

        if s['model'] == 'deepseek-flash' and ai_config.is_deepseek(s['base_url']):
            body['thinking'] = {'type': 'disabled'}      # parte col ragionamento acceso: per tradurre costa e rallenta soltanto

        url = s['base_url'] + '/chat/completions'
        response, error = post_json_with_retry(url, body, headers, self._throttle, self.label,
                                               timeout=self.timeout)
        if error:
            return Completion(error.status_code, error.text)

        code = response.status_code
        if code in (401, 403):
            return Completion(code, msg('The API key is not valid or has no permissions{}.', error_message(response)))
        if code == 402:
            return Completion(code, msg('Not enough credit with the AI service{}.', error_message(response)))
        if code == 404:
            return Completion(code, msg('Address or model not found: check the Options{}.', error_message(response)))
        if code != 200:
            return Completion(code, msg('Error {} from the AI service{}.', code, error_message(response)))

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
            return Completion(502, msg('The answer of the AI service was not understood: check that the address belongs to an '
                                       'OpenAI-compatible service.'))
