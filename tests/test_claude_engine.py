# -*- coding: utf-8 -*-

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import engines
from engines import credentials, http
from engines.claude import ClaudeEngine, supports_effort
from singletons.config import config


class ApiFinta:
    """Server HTTP locale che imita l'API Messages di Anthropic."""

    def __init__(self):
        self.richieste = []   # (path, intestazioni, corpo)
        self.risposte = []    # (codice, corpo dict, intestazioni extra)
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                api.richieste.append((self.path, dict(self.headers), corpo))
                if api.risposte:
                    codice, payload, extra = api.risposte.pop(0)
                else:
                    ids = json.loads(corpo['messages'][0]['content'])
                    codice, extra = 200, {}
                    payload = api.messaggio(json.dumps({k: 'IT:' + v for k, v in ids.items()}))
                dati = json.dumps(payload).encode('utf-8')
                self.send_response(codice)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(dati)))
                for k, v in extra.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(dati)

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.httpd.server_port}'
        threading.Thread(target=self.httpd.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True).start()

    @staticmethod
    def messaggio(testo, stop='end_turn', i=11, o=22, blocchi=None):
        return {'id': 'msg_1', 'type': 'message', 'role': 'assistant', 'model': 'claude-sonnet-5-5',
                'content': blocchi if blocchi is not None else [{'type': 'text', 'text': testo}],
                'stop_reason': stop, 'stop_sequence': None, 'usage': {'input_tokens': i, 'output_tokens': o}}

    def errore(self, codice, tipo, messaggio, **extra):
        self.risposte.append((codice, {'type': 'error', 'error': {'type': tipo, 'message': messaggio}}, extra))


@pytest.fixture
def api():
    s = ApiFinta()
    yield s
    s.httpd.shutdown()


@pytest.fixture
def motore(api, monkeypatch):
    copia = {s: dict(config._ConfigManager__config[s]) for s in ('ai_claude', 'proxy')}
    config.set_value('ai_claude', 'model', 'claude-sonnet-5-5')
    config.set_value('proxy', 'mode', 'none')
    credentials.set_key(credentials.KEY_CLAUDE, 'sk-ant-segretissima')
    pause = []
    monkeypatch.setattr(http, 'pause', lambda s: pause.append(s) or True)
    http.cancel_event.clear()
    m = ClaudeEngine()
    m.base_url = api.url
    m.sdk_retries = 0          # i test non aspettano i tentativi interni dell'SDK
    m.pause = pause
    yield m
    for s, v in copia.items():
        config._ConfigManager__config[s] = v


def test_supports_effort():
    for m in ('claude-sonnet-5-5', 'claude-haiku-5-5', 'claude-opus-5-5', 'claude-opus-4-8', 'claude-sonnet-4-6',
              'claude-fable-5-2'):
        assert supports_effort(m), m
    for m in ('claude-haiku-4-5', 'claude-3-5-sonnet', '', 'altro'):
        assert not supports_effort(m), m


def test_disponibile_solo_con_la_chiave(motore):
    assert motore.available is True
    credentials.delete_key(credentials.KEY_CLAUDE)
    assert motore.available is False
    assert 'claude' in engines.ENGINES


def test_senza_chiave_nessuna_richiesta(motore, api):
    credentials.delete_key(credentials.KEY_CLAUDE)
    c = motore.complete('S', '{}')
    assert c.status_code == 401 and 'Manca la chiave' in c.text and api.richieste == []


def test_richiesta_ben_formata(motore, api):
    c = motore.complete('PROMPT DI SISTEMA', '{"1": "Hello"}')
    assert (c.status_code, c.input_tokens, c.output_tokens, c.finish_reason) == (200, 11, 22, 'stop')
    assert json.loads(c.text) == {'1': 'IT:Hello'}
    path, intestazioni, corpo = api.richieste[0]
    assert path == '/v1/messages'
    assert intestazioni['Authorization'] == 'Bearer sk-ant-segretissima'   # come la manda l'SDK ufficiale
    assert 'anthropic-version' in intestazioni
    assert corpo['model'] == 'claude-sonnet-5-5' and corpo['max_tokens'] == 16000
    assert corpo['system'] == 'PROMPT DI SISTEMA'
    assert corpo['messages'] == [{'role': 'user', 'content': '{"1": "Hello"}'}]
    assert corpo['output_config'] == {'effort': 'low'}
    for vietato in ('temperature', 'top_p', 'top_k', 'thinking'):
        assert vietato not in corpo


def test_modello_vecchio_senza_effort(motore, api):
    config.set_value('ai_claude', 'model', 'claude-haiku-4-5')
    motore.complete('S', '{"1": "Hello"}')
    assert 'output_config' not in api.richieste[0][2] and api.richieste[0][2]['model'] == 'claude-haiku-4-5'


def test_risposta_con_piu_blocchi_e_ragionamento(motore, api):
    blocchi = [{'type': 'thinking', 'thinking': 'ragiono', 'signature': 'x'},
               {'type': 'text', 'text': '{"1": '}, {'type': 'text', 'text': '"Ciao"}'}]
    api.risposte.append((200, api.messaggio('', blocchi=blocchi), {}))
    assert motore.complete('S', '{}').text == '{"1": "Ciao"}'


@pytest.mark.parametrize('stop, atteso', [('max_tokens', 'length'), ('refusal', 'refusal'), ('end_turn', 'stop')])
def test_motivo_di_fine(motore, api, stop, atteso):
    api.risposte.append((200, api.messaggio('', stop=stop), {}))
    assert motore.complete('S', '{}').finish_reason == atteso


@pytest.mark.parametrize('codice, tipo, atteso', [
    (401, 'authentication_error', 'Chiave API di Claude non valida'),
    (403, 'permission_error', 'non ha i permessi'),
    (404, 'not_found_error', 'non trovato'),
    (400, 'invalid_request_error', 'Claude ha rifiutato la richiesta'),
    (402, 'billing_error', 'Credito insufficiente')])
def test_errori_non_temporanei_messaggi_chiari(motore, api, codice, tipo, atteso):
    api.errore(codice, tipo, 'dettaglio del servizio')
    c = motore.complete('S', '{}')
    assert c.status_code == codice and atteso in c.text
    assert 'segretissima' not in c.text            # la chiave non compare mai
    assert len(api.richieste) == 1                  # nessun nuovo tentativo


def test_429_poi_ok_rispetta_retry_after(motore, api):
    api.errore(429, 'rate_limit_error', 'troppe richieste', **{'retry-after': '9'})
    c = motore.complete('S', '{"1": "Hello"}')
    assert c.status_code == 200 and len(api.richieste) == 2
    assert 9.0 in motore.pause


def test_429_continuo_messaggio_chiaro(motore, api):
    for _ in range(4):
        api.errore(429, 'rate_limit_error', 'troppe richieste')
    c = motore.complete('S', '{}')
    assert c.status_code == 429 and 'limitato le richieste' in c.text
    assert len(api.richieste) == 4
    assert [p for p in motore.pause if p >= 1] == [5.0, 10.0, 20.0]


def test_servizio_sovraccarico_529_e_500_si_riprovano(motore, api):
    api.errore(529, 'overloaded_error', 'sovraccarico')
    api.errore(500, 'api_error', 'errore interno')
    c = motore.complete('S', '{"1": "Hello"}')
    assert c.status_code == 200 and len(api.richieste) == 3


def test_500_continuo(motore, api):
    for _ in range(4):
        api.errore(500, 'api_error', 'errore interno')
    c = motore.complete('S', '{}')
    assert c.status_code == 500 and 'non è disponibile' in c.text


def test_rete_non_raggiungibile(motore):
    motore.base_url = 'http://127.0.0.1:9'   # porta chiusa
    c = motore.complete('S', '{}')
    assert c.status_code == 500 and 'Connessione a Claude non riuscita' in c.text


def test_stop_utente_durante_l_attesa(motore, api, monkeypatch):
    api.errore(429, 'rate_limit_error', 'troppe richieste')
    esiti = iter([True, False])   # turno ok, poi Stop durante l'attesa
    monkeypatch.setattr(http, 'pause', lambda s: next(esiti))
    c = motore.complete('S', '{}')
    assert c.status_code == http.CODICE_ANNULLATO and len(api.richieste) == 1


def test_proxy_manuale_instrada_la_richiesta(motore, api):
    proxy = ApiFinta()
    try:
        config.set_value('proxy', 'mode', 'manual')
        config.set_value('proxy', 'url', proxy.url)
        motore.base_url = 'http://api.esempio.invalid'
        c = motore.complete('S', '{"1": "Hello"}')
        assert c.status_code == 200
        assert proxy.richieste[0][0] == 'http://api.esempio.invalid/v1/messages'   # passato dal proxy
        assert api.richieste == []
    finally:
        proxy.httpd.shutdown()


def test_proxy_manuale_incompleto(motore, api):
    config.set_value('proxy', 'mode', 'manual')
    config.set_value('proxy', 'url', '')
    c = motore.complete('S', '{}')
    assert c.status_code == 400 and 'proxy manuale' in c.text and api.richieste == []


def test_traduzione_completa_di_un_gruppo(motore, api):
    api.risposte.append((200, api.messaggio(json.dumps({'1': 'Ciao {0.SimFirstName}', '2': 'Mondo'})), {}))
    r = motore.translate_texts(['Hello {0.SimFirstName}', 'World'])
    assert r.translations == {'Hello {0.SimFirstName}': 'Ciao {0.SimFirstName}', 'World': 'Mondo'}
    assert r.failed == {} and r.warnings == {} and (r.input_tokens, r.output_tokens) == (11, 22)


def test_chiave_non_valida_ferma_la_batch(motore, api):
    api.errore(401, 'authentication_error', 'invalid x-api-key')
    r = motore.translate_texts(['a', 'b'], max_items=1)
    assert r.status_code == 401 and 'non valida' in r.error and len(api.richieste) == 1 and set(r.failed) == {'a', 'b'}
