# -*- coding: utf-8 -*-

import re
import html

from engines.base import TranslationEngine, Response, USER_AGENT
from engines.http import Throttle, get_with_retry
from singletons.interface import interface
from singletons.languages import languages


# Una richiesta alla volta, almeno 1,5 secondi tra una e l'altra (evita l'errore 429)
_throttle = Throttle(1.5)


class GoogleEngine(TranslationEngine):
    name = 'Google'

    def translate(self, text: str) -> Response:
        language = languages.destination

        if language and language.google:
            payload = {
                'sl': 'auto',
                'tl': language.google,
                'q': text
            }

            url = 'https://translate.google.com/m?sl=auto'

            req, errore = get_with_retry(url, payload, {'User-Agent': USER_AGENT}, _throttle, 'Google',
                                      timeout=8, max_attempts=3, first_delay=2.0, max_delay=8.0)
            if errore:
                return errore

            if req.status_code != 200:
                return Response(req.status_code,
                                interface.text('Errors', 'Translation failed with error code: {}').format(
                                    req.status_code))

            try:
                content = req.content.decode('utf-8')
                expr = r'(?s)class="(?:t0|result-container)">(.*?)<'
                return Response(200, html.unescape(re.findall(expr, content)[0]))
            except Exception as e:
                return Response(500, str(e))

        return Response(404, interface.text('Errors', 'Language code not found!'))
