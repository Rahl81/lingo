# -*- coding: utf-8 -*-

import re

from engines.base import TranslationEngine, Response, USER_AGENT
from engines.http import Throttle, get_with_retry
from engines.placeholders import extract_placeholders, remove_invented_codes, remove_invented_wrapping
from singletons.messages import msg
from singletons.interface import interface
from singletons.languages import languages


_throttle = Throttle(1.0)


_MARKER = re.compile(r'\(\d+\)')
_END = re.compile(r'[.!?…。]+$')


def _same_sentence(segment: str, text: str) -> bool:
    key = lambda s: re.sub(r'[\W_]+', ' ', s).strip().lower()
    return bool(key(text)) and key(segment) == key(text)


def _defects(text: str, value: str) -> int:
    """Quanto una risposta dell'archivio si allontana dalla frase chiesta (0 = niente di strano)."""
    end = lambda s: (_END.findall(s.strip()) or [''])[0][:1]
    sentences = lambda s: len(re.findall(r'[.!?…]+\s+\S', s))
    brackets = lambda s: sum(s.count(c) for c in '()[]"“”«»')
    count = 0
    if extract_placeholders(value)[1] or sorted(_MARKER.findall(value)) != sorted(_MARKER.findall(text)):
        count += 4
    if brackets(value) != brackets(text):
        count += 2
    if sentences(value) > sentences(text):
        count += 2
    if value.strip().lower() == text.strip().lower():
        count += 2                                      # non tradotta
    if end(value) != end(text):
        count += 1
    return count


def best_answer(text: str, content: dict) -> str:
    """La risposta da usare. MyMemory mette per prima la frase più SIMILE del suo archivio, che può essere un'altra frase, con
    codici e saluti di altri: si preferiscono la traduzione automatica della frase vera e le voci della stessa frase."""
    first = str(content['responseData']['translatedText'])
    found = []
    for match in content.get('matches') or []:
        if not isinstance(match, dict):
            continue
        segment, value = str(match.get('segment') or ''), str(match.get('translation') or '')
        if not value.strip() or not (match.get('created-by') == 'MT!' or _same_sentence(segment, text)):
            continue
        value = remove_invented_wrapping(text, remove_invented_codes(text, value)).strip()
        if value.endswith('.') and not value.endswith('..') and segment.rstrip()[-1:] in ('.', '。') and not _END.search(text.strip()):
            value = value[:-1]                          # il punto era della frase in archivio, non della nostra
        found.append(value)
    return min(found, key=lambda v: _defects(text, v)) if found else first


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

            req, errore = get_with_retry(url, payload, {'User-Agent': USER_AGENT}, _throttle, 'MyMemory',
                                      timeout=8, max_attempts=3, first_delay=2.0, max_delay=8.0)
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
                return Response(429, msg('MyMemory: the free translations of today are finished. '
                                         'Try again tomorrow or choose another engine.'))
            if str(translated).upper().startswith(('PLEASE SELECT TWO DISTINCT LANGUAGES', 'INVALID ')):
                return Response(400, msg('MyMemory refused the request: {}', translated))
            return Response(200, best_answer(text, content))

        return Response(404, interface.text('Errors', 'Language code not found!'))
