# -*- coding: utf-8 -*-

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import engines
from engines import credentials, http
from engines.openai_compat import OpenAICompatEngine, is_local_address
from singletons.config import config


class ServizioFinto:
    """Server HTTP locale che imita un servizio compatibile OpenAI."""

    def __init__(self):
        self.richieste = []          # (path, intestazioni, corpo JSON)
        self.risposte = []           # lista di (codice, corpo dict/str, intestazioni extra)
        servizio = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                servizio.richieste.append((self.path, dict(self.headers), corpo))
                if servizio.risposte:
                    codice, payload, extra = servizio.risposte.pop(0)
                else:
                    payload = {'choices': [{'message': {'content': json.dumps(
                        {k: 'IT:' + v for k, v in json.loads(corpo['messages'][1]['content']).items()})},
                        'finish_reason': 'stop'}], 'usage': {'prompt_tokens': 11, 'completion_tokens': 22}}
                    codice, extra = 200, {}
                dati = (payload if isinstance(payload, str) else json.dumps(payload)).encode('utf-8')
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

    def risposta_ok(self, contenuto, finish='stop', **extra):
        self.risposte.append((200, {'choices': [{'message': {'content': contenuto, **extra},
                                                 'finish_reason': finish}], 'usage': {}}, {}))


@pytest.fixture
def servizio():
    s = ServizioFinto()
    yield s
    s.httpd.shutdown()


@pytest.fixture
def motore(servizio, monkeypatch):
    """Motore configurato sul servizio finto; connessione diretta e nessuna attesa vera."""
    sezioni = ('ai_openai', 'proxy')
    copia = {s: dict(config._ConfigManager__config[s]) for s in sezioni}
    config.set_value('ai_openai', 'base_url', servizio.url + '/v1/')   # con barra finale: va ripulita
    config.set_value('ai_openai', 'model', 'modello-di-prova')
    config.set_value('proxy', 'mode', 'none')
    monkeypatch.setattr(http, 'pause', lambda s: True)
    http.cancel_event.clear()
    yield OpenAICompatEngine()
    for s in sezioni:
        config._ConfigManager__config[s] = copia[s]


def test_indirizzi_locali():
    for u in ('http://localhost:11434/v1', 'http://127.0.0.1:1234/v1', 'http://192.168.1.20:8080', 'localhost:1234',
              'http://pc-salotto.local:11434'):
        assert is_local_address(u), u
    for u in ('https://api.deepseek.com', 'https://openrouter.ai/api/v1', ''):
        assert not is_local_address(u), u


def test_richiesta_ben_formata(motore, servizio):
    credentials.set_key(credentials.KEY_OPENAI, 'sk-di-prova')
    c = motore.complete('SISTEMA', '{"1": "Hello"}')
    assert (c.status_code, c.input_tokens, c.output_tokens, c.finish_reason) == (200, 11, 22, 'stop')
    assert json.loads(c.text) == {'1': 'IT:Hello'}
    path, intestazioni, corpo = servizio.richieste[0]
    assert path == '/v1/chat/completions'
    assert intestazioni['Authorization'] == 'Bearer sk-di-prova'
    assert corpo['model'] == 'modello-di-prova' and corpo['stream'] is False
    assert corpo['messages'] == [{'role': 'system', 'content': 'SISTEMA'},
                                 {'role': 'user', 'content': '{"1": "Hello"}'}]


def test_servizio_locale_senza_chiave(motore, servizio):
    c = motore.complete('S', '{"1": "Hello"}')   # 127.0.0.1 = locale: la chiave non serve
    assert c.status_code == 200
    assert 'Authorization' not in servizio.richieste[0][1]


def test_servizio_remoto_senza_chiave_non_parte(motore, servizio):
    config.set_value('ai_openai', 'base_url', 'https://api.example.com')
    c = motore.complete('S', '{}')
    assert c.status_code == 401 and 'chiave API' in c.text
    assert servizio.richieste == []     # nessuna richiesta di rete


@pytest.mark.parametrize('codice, atteso', [
    (401, 'Chiave API non valida'), (403, 'Chiave API non valida'),
    (402, 'Credito insufficiente'), (404, 'non trovato'), (400, 'Errore 400'), (418, 'Errore 418')])
def test_errori_comuni_messaggi_chiari(motore, servizio, codice, atteso):
    credentials.set_key(credentials.KEY_OPENAI, 'sk-segretissima')
    servizio.risposte.append((codice, {'error': {'message': 'dettaglio del servizio'}}, {}))
    c = motore.complete('S', '{}')
    assert c.status_code == codice and atteso in c.text
    assert 'dettaglio del servizio' in c.text
    assert 'segretissima' not in c.text     # la chiave non compare mai nei messaggi


def test_429_poi_ok_con_retry_after(motore, servizio, monkeypatch):
    pause = []
    monkeypatch.setattr(http, 'pause', lambda s: pause.append(s) or True)
    servizio.risposte.append((429, {'error': {'message': 'troppe richieste'}}, {'Retry-After': '7'}))
    c = motore.complete('S', '{"1": "Hello"}')
    assert c.status_code == 200 and len(servizio.richieste) == 2
    assert 7.0 in pause


def test_429_continuo_messaggio_chiaro(motore, servizio):
    for _ in range(4):
        servizio.risposte.append((429, {}, {}))
    c = motore.complete('S', '{}')
    assert c.status_code == 429 and 'bloccato temporaneamente' in c.text
    assert len(servizio.richieste) == 4


def test_risposta_non_riconosciuta(motore, servizio):
    servizio.risposte.append((200, {'qualcosa': 'altro'}, {}))
    c = motore.complete('S', '{}')
    assert c.status_code == 502 and 'compatibile OpenAI' in c.text


def test_content_filter_e_rifiuto_segnalati(motore, servizio):
    servizio.risposta_ok('', finish='content_filter')
    assert motore.complete('S', '{}').finish_reason == 'content_filter'
    servizio.risposta_ok('', refusal='Non posso aiutarti')
    assert motore.complete('S', '{}').finish_reason == 'refusal'


def test_mancano_indirizzo_o_modello(motore):
    config.set_value('ai_openai', 'model', '')
    assert 'modello' in motore.complete('S', '{}').text
    config.set_value('ai_openai', 'base_url', '')
    assert 'indirizzo' in motore.complete('S', '{}').text


def test_disponibilita(motore):
    assert motore.available is True                           # locale, senza chiave
    config.set_value('ai_openai', 'base_url', 'https://api.deepseek.com')
    assert motore.available is False                          # remoto senza chiave
    credentials.set_key(credentials.KEY_OPENAI, 'k')
    assert motore.available is True
    config.set_value('ai_openai', 'model', '')
    assert motore.available is False                          # senza modello


def test_registrato_nell_elenco_dei_motori(motore):
    assert 'OpenAI-compatibile' in engines.available_engines()
    config.set_value('ai_openai', 'base_url', 'https://api.deepseek.com')
    assert 'OpenAI-compatibile' not in engines.available_engines()


def test_traduzione_completa_di_un_gruppo(motore, servizio):
    servizio.risposta_ok('```json\n' + json.dumps({'1': 'Ciao {0.SimFirstName}', '2': 'Mondo'}) + '\n```')
    r = motore.translate_texts(['Hello {0.SimFirstName}', 'World'])
    assert r.translations == {'Hello {0.SimFirstName}': 'Ciao {0.SimFirstName}', 'World': 'Mondo'}
    assert r.failed == {} and r.warnings == {} and r.calls == 1


def test_traduzione_di_una_stringa_via_engines_translate(motore):
    r = engines.translate('OpenAI-compatibile', 'Hello <b>you</b>')
    assert r.status_code == 200 and r.text == 'IT:Hello <b>you</b>' and r.warnings == ()


@pytest.mark.nostre_regole
def test_il_prompt_con_regole_e_glossario_arriva_al_servizio(motore, servizio):
    motore.translate_texts(['Hello'])
    sistema = servizio.richieste[0][2]['messages'][0]
    assert sistema['role'] == 'system'
    assert 'MANDATORY GLOSSARY' in sistema['content'] and "Puttana dell'Umiliazione" in sistema['content']
    assert 'ostinat{M0.o}{F0.a}' in sistema['content'] and 'ONLY a JSON object' in sistema['content']
