# -*- coding: utf-8 -*-

from engines.base import TranslationEngine, Response, USER_AGENT
from engines.http import Throttle, get_with_retry
from singletons.interface import interface
from singletons.languages import languages


_throttle = Throttle(1.0)


class MyMemoryEngine(TranslationEngine):
    name = 'MyMemory'

    def translate(self, text: str) -> Response:
        if len(text) > 500:
            return Response(404, interface.text('Errors', 'A maximum of 500 characters is allowed.'))

        src = languages.source
        dst = languages.destination

        if src and src.google and dst and dst.google:
            payload = {
                'langpair': '{}|{}'.format(src.google, dst.google),
                'q': text
            }

            url = 'https://api.mymemory.translated.net/get'

            req, errore = get_with_retry(url, payload, {'User-Agent': USER_AGENT}, _throttle, 'MyMemory')
            if errore:
                return errore

            if req.status_code != 200:
                return Response(req.status_code,
                                interface.text('Errors', 'Translation failed with error code: {}').format(
                                    req.status_code))

            try:
                content = req.json()
                translated = content['responseData']['translatedText']
            except Exception as e:
                return Response(500, str(e))

            # Limite giornaliero finito: MyMemory risponde 200 con un avviso al posto della traduzione
            if content.get('quotaFinished') or str(content.get('responseStatus')) == '429' \
                    or str(translated).upper().startswith('MYMEMORY WARNING'):
                return Response(429, 'MyMemory: hai finito le traduzioni gratuite di oggi. '
                                     'Riprova domani oppure scegli un altro motore.')
            if str(translated).upper().startswith(('PLEASE SELECT TWO DISTINCT LANGUAGES', 'INVALID ')):
                return Response(400, f'MyMemory ha rifiutato la richiesta: {translated}')
            return Response(200, translated)

        return Response(404, interface.text('Errors', 'Language code not found!'))
