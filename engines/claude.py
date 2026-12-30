# -*- coding: utf-8 -*-

"""Motore Claude (API Anthropic, SDK ufficiale). Modello e chiave si impostano nelle Opzioni > Motori IA."""

import re
from typing import Optional

import anthropic

from engines import ai_config, credentials, http
from engines.ai_base import AiEngine, Completion
from engines.http import Throttle, parse_retry_after
from engines.network import httpx_client_kwargs, ProxyConfigError
from singletons.messages import msg

MAX_TOKENS = 16000     # una risposta per gruppo: i gruppi da 80 stringhe stanno largamente sotto
MAX_ATTEMPTS = 4       # tentativi totali sugli errori temporanei (oltre ai 2 interni dell'SDK)
FIRST_DELAY = 5.0
MAX_DELAY = 60.0

# Per tradurre non serve ragionare a lungo: con 'effort' basso si spende e si aspetta meno.
# Il parametro esiste solo sui modelli recenti (sui più vecchi darebbe errore 400).
_EFFORT_MODELS = re.compile(r'^claude-(?:fable|mythos|opus|sonnet|haiku)-5|^claude-(?:opus-4-[678]|sonnet-4-6)')

_FINISH = {'end_turn': 'stop', 'stop_sequence': 'stop', 'max_tokens': 'length', 'refusal': 'refusal'}


def supports_effort(model: str) -> bool:
    return bool(_EFFORT_MODELS.match(model or ''))


def _retry_after(e: anthropic.APIStatusError) -> Optional[float]:
    try:
        return parse_retry_after(e.response.headers.get('retry-after'))
    except Exception:
        return None


class ClaudeEngine(AiEngine):
    name = 'Claude'

    # Solo per i test: indirizzo alternativo dell'API (None = quello ufficiale)
    base_url: Optional[str] = None
    # Nuovi tentativi interni dell'SDK (i nostri, con pause interrompibili, vengono dopo)
    sdk_retries = 2
    timeout = 300.0

    def __init__(self):
        self._throttle = Throttle(self.min_interval)

    @property
    def available(self) -> bool:
        return credentials.has_key(credentials.KEY_CLAUDE)

    paid = True

    @property
    def price(self):
        from engines import spending
        return spending.list_price(ai_config.claude_model())

    def complete(self, system_prompt: str, user_message: str) -> Completion:
        try:
            key = credentials.get_key(credentials.KEY_CLAUDE)
        except credentials.CredentialError as e:
            return Completion(500, str(e))
        if not key:
            return Completion(401, msg('The Claude API key is missing: enter it in Options > AI engines.'))

        model = ai_config.claude_model()
        try:
            proxy = httpx_client_kwargs()
        except ProxyConfigError as e:
            return Completion(400, str(e))

        params = {'model': model, 'max_tokens': MAX_TOKENS, 'system': system_prompt,
                  'messages': [{'role': 'user', 'content': user_message}]}
        if supports_effort(model):
            params['output_config'] = {'effort': 'low'}

        delay = FIRST_DELAY
        last = Completion(500, msg('Claude did not answer.'))
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if not self._throttle.wait_turn():
                return Completion(http.CODICE_ANNULLATO, msg('Translation stopped.'))

            wait = None
            try:
                def ask():
                    with anthropic.Anthropic(api_key=key, base_url=self.base_url, max_retries=self.sdk_retries,
                                             timeout=anthropic.Timeout(self.timeout, connect=15.0),
                                             http_client=anthropic.DefaultHttpxClient(**proxy)) as client:
                        return client.messages.create(**params)

                return self._read(http.interruptible(ask))
            except http.Cancelled:
                return Completion(http.CODICE_ANNULLATO, msg('Translation stopped.'))
            except anthropic.AuthenticationError:
                return Completion(401, msg('The Claude API key is not valid.'))
            except anthropic.PermissionDeniedError as e:
                return Completion(403, msg('The Claude API key has no permission for this request ({}).', e.message))
            except anthropic.NotFoundError:
                return Completion(404, msg('Model "{}" not found: check the name in Options > AI engines.', model))
            except anthropic.PaymentRequiredError as e:
                return Completion(402, msg('Not enough credit with Anthropic ({}).', e.message))
            except anthropic.BadRequestError as e:
                return Completion(400, msg('Claude refused the request ({}).', e.message))
            except anthropic.APIStatusError as e:
                if e.status_code != 429 and e.status_code < 500:
                    return Completion(e.status_code, msg('Error {} from Claude ({}).', e.status_code, e.message))
                wait = _retry_after(e)
                last = (Completion(429, msg('Claude has limited the requests (error 429): too many in a short time. '
                                            'Wait a few minutes and try again, or choose another engine.'))
                        if e.status_code == 429 else
                        Completion(e.status_code, msg('Claude is not available at the moment (error {}).', e.status_code)))
            except anthropic.APIConnectionError:  # include i timeout
                last = Completion(500, msg('Could not connect to Claude (network or proxy). Check the connection.'))

            if attempt < MAX_ATTEMPTS:
                if not http.pause(wait if wait is not None else delay):
                    return Completion(http.CODICE_ANNULLATO, msg('Translation stopped.'))
                delay = min(MAX_DELAY, delay * 2)
        return last

    @staticmethod
    def _read(response) -> Completion:
        text = ''.join(block.text for block in response.content if block.type == 'text')
        usage = response.usage
        finish = _FINISH.get(response.stop_reason or '', response.stop_reason or '')
        return Completion(200, text, usage.input_tokens or 0, usage.output_tokens or 0, finish)
