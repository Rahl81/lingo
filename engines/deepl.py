# -*- coding: utf-8 -*-

from engines.base import TranslationEngine, Response
from engines.network import make_session
from engines import credentials
from singletons.interface import interface
from singletons.languages import languages


class DeepLEngine(TranslationEngine):
    name = 'DeepL'

    @property
    def available(self) -> bool:
        return credentials.has_key(credentials.KEY_DEEPL)

    by_characters = True

    @property
    def paid(self) -> bool:
        try:
            return ':fx' not in (credentials.get_key(credentials.KEY_DEEPL) or ':fx')        # :fx = piano gratuito
        except credentials.CredentialError:
            return False

    def translate(self, text: str, xml_mode=True) -> Response:
        try:
            api_key = credentials.get_key(credentials.KEY_DEEPL)
        except credentials.CredentialError as e:
            return Response(500, str(e))
        if not api_key:
            return Response(403, interface.text('Errors', 'Invalid API key.'))

        src = languages.source
        dst = languages.destination

        if src and src.deepl and dst and dst.deepl:
            payload = {
                'text': text,
                'source_lang': src.deepl,
                'target_lang': dst.deepl,
                'split_sentences': 1,
                'tag_handling': 'xml' if xml_mode else 'plain'
            }

            url = 'https://api.deepl.com/v2/translate'
            url_free = 'https://api-free.deepl.com/v2/translate'
            api_url = url_free if ':fx' in api_key else url

            try:
                resp = make_session().post(
                    api_url,
                    data=payload,
                    headers={'Authorization': f'DeepL-Auth-Key {api_key}'},
                    timeout=10
                )

                if resp.status_code == 200:
                    txt = resp.json()['translations'][0]['text']
                    return Response(200, txt)
                elif resp.status_code == 403:
                    return Response(403, interface.text('Errors', 'Invalid API key.'))
                elif resp.status_code == 456:
                    return Response(456, interface.text('Errors', 'Your quota has exceeded!'))
                elif resp.status_code == 500:
                    return Response(500,
                                    interface.text('Errors', 'There was a temporary problem with the DeepL Service.'))
                else:
                    return Response(resp.status_code,
                                    interface.text('Errors', 'Translation failed with error code: {}').format(
                                        resp.status_code))
            except Exception as e:
                return Response(500, str(e))

        return Response(404, interface.text('Errors', 'Language code not found!'))
