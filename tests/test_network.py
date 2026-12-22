# -*- coding: utf-8 -*-

import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines import network
from engines.network import make_session, normalize_proxy_url, ProxyConfigError
from engines.http import get_with_retry, Throttle


class Server:
    """Piccolo server locale che registra le richieste ricevute (fa da proxy o da destinazione)."""

    def __init__(self, nome):
        self.richieste = []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                server.richieste.append(self.path)
                self.send_response(200)
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'ok')

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.httpd.server_port}'
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()


@pytest.fixture
def proxy():
    s = Server('proxy')
    yield s
    s.stop()


@pytest.fixture
def destinazione():
    s = Server('destinazione')
    yield s
    s.stop()


@pytest.fixture(autouse=True)
def senza_proxy_di_sistema(monkeypatch):
    for v in ('HTTP_PROXY', 'http_proxy', 'HTTPS_PROXY', 'https_proxy', 'NO_PROXY', 'no_proxy'):
        monkeypatch.delenv(v, raising=False)


def test_indirizzo_senza_schema_diventa_http():
    assert normalize_proxy_url('127.0.0.1:8080') == 'http://127.0.0.1:8080'
    assert normalize_proxy_url(' https://proxy.example:3128 ') == 'https://proxy.example:3128'


def test_indirizzo_vuoto_o_non_valido():
    with pytest.raises(ProxyConfigError):
        normalize_proxy_url('')
    with pytest.raises(ProxyConfigError):
        normalize_proxy_url('http://')


def test_modalita_sconosciuta_equivale_ad_automatico():
    s = make_session('boh', '')
    assert s.trust_env is True and not s.proxies


def test_manuale_senza_indirizzo_da_errore():
    with pytest.raises(ProxyConfigError):
        make_session('manual', '')


def test_manuale_instrada_la_richiesta_nel_proxy(proxy):
    r = make_session('manual', proxy.url).get('http://esempio.invalid/pagina', timeout=5)
    assert r.status_code == 200
    assert proxy.richieste == ['http://esempio.invalid/pagina']  # il proxy ha ricevuto l'indirizzo completo


def test_nessuno_ignora_il_proxy_di_sistema(proxy, destinazione, monkeypatch):
    monkeypatch.setenv('HTTP_PROXY', proxy.url)
    monkeypatch.setenv('NO_PROXY', '')
    r = make_session('none', '').get(destinazione.url + '/x', timeout=5)
    assert r.status_code == 200
    assert destinazione.richieste == ['/x'] and proxy.richieste == []


def test_automatico_usa_il_proxy_di_sistema(proxy, monkeypatch):
    monkeypatch.setenv('HTTP_PROXY', proxy.url)
    monkeypatch.setenv('NO_PROXY', '')
    # requests salta il proxy per gli indirizzi locali anche con NO_PROXY vuoto: uso un nome non locale
    r = make_session('auto', '').get('http://esempio.invalid/auto', timeout=5)
    assert r.status_code == 200
    assert proxy.richieste == ['http://esempio.invalid/auto']


def test_get_with_retry_usa_le_impostazioni_proxy(proxy, monkeypatch):
    valori = {('proxy', 'mode'): 'manual', ('proxy', 'url'): proxy.url}
    monkeypatch.setattr(network.config, 'value', lambda s, o: valori.get((s, o)))
    req, errore = get_with_retry('http://esempio.invalid/g', {}, {}, Throttle(0), 'Google')
    assert errore is None and req.status_code == 200
    assert proxy.richieste == ['http://esempio.invalid/g']


def test_get_with_retry_proxy_manuale_incompleto_messaggio_chiaro(monkeypatch):
    valori = {('proxy', 'mode'): 'manual', ('proxy', 'url'): ''}
    monkeypatch.setattr(network.config, 'value', lambda s, o: valori.get((s, o)))
    req, errore = get_with_retry('http://x', {}, {}, Throttle(0), 'Google')
    assert req is None and errore.status_code == 400 and 'proxy manuale' in errore.text


def test_proxy_che_non_risponde_da_errore_chiaro_senza_blocchi(monkeypatch):
    valori = {('proxy', 'mode'): 'manual', ('proxy', 'url'): 'http://127.0.0.1:9'}  # porta chiusa
    monkeypatch.setattr(network.config, 'value', lambda s, o: valori.get((s, o)))
    from engines import http
    monkeypatch.setattr(http, 'pause', lambda s: True)
    req, errore = get_with_retry('http://esempio.invalid/', {}, {}, Throttle(0), 'Google', max_attempts=2)
    assert req is None and 'non riuscita' in errore.text
