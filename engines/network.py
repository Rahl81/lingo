# -*- coding: utf-8 -*-

"""Connessione di rete dei motori, con la scelta del proxy (automatico / nessuno / manuale)."""

from typing import Optional

import requests

from singletons.config import config
from singletons.messages import msg

PROXY_AUTO = 'auto'      # usa il proxy di sistema (comportamento standard di requests)
PROXY_NONE = 'none'      # connessione diretta, ignora ogni proxy
PROXY_MANUAL = 'manual'  # usa l'indirizzo scelto dall'utente
PROXY_MODES = (PROXY_AUTO, PROXY_NONE, PROXY_MANUAL)


class ProxyConfigError(Exception):
    """Impostazioni del proxy non valide."""


def _with_secret(url: str) -> str:
    from engines import proxy_secret           # importato qui per evitare un giro di import
    return proxy_secret.url_for_use(url)


def _masked(url: str) -> str:
    from engines import proxy_secret
    return proxy_secret.hide(url)


def normalize_proxy_url(url: Optional[str]) -> str:
    """Pulisce l'indirizzo del proxy; aggiunge http:// se manca lo schema."""
    url = (url or '').strip()
    if not url:
        raise ProxyConfigError(msg('You chose the manual proxy but the address is missing '
                                   '(example: http://127.0.0.1:8080). Check the Options.'))
    if '://' not in url:
        url = 'http://' + url
    if url.split('://', 1)[1].strip('/') == '':
        raise ProxyConfigError(msg('The proxy address is not valid: {}', _masked(url)))
    return url


def make_session(mode: Optional[str] = None, url: Optional[str] = None) -> requests.Session:
    """Crea la sessione di rete secondo le impostazioni del proxy (lette dalla configurazione se non indicate)."""
    if mode is None:
        mode = config.value('proxy', 'mode')
    if url is None:
        url = config.value('proxy', 'url')
    mode = mode if mode in PROXY_MODES else PROXY_AUTO

    session = requests.Session()
    if mode == PROXY_NONE:
        session.trust_env = False  # ignora variabili d'ambiente e proxy di sistema
    elif mode == PROXY_MANUAL:
        proxy = normalize_proxy_url(_with_secret(url))
        session.trust_env = False
        session.proxies = {'http': proxy, 'https': proxy}
    return session


def httpx_client_kwargs(mode: Optional[str] = None, url: Optional[str] = None) -> dict:
    """Opzioni proxy per un client httpx (usato dall'SDK Anthropic), con le stesse regole di make_session()."""
    if mode is None:
        mode = config.value('proxy', 'mode')
    if url is None:
        url = config.value('proxy', 'url')
    if mode == PROXY_NONE:
        return {'trust_env': False}
    if mode == PROXY_MANUAL:
        return {'trust_env': False, 'proxy': normalize_proxy_url(_with_secret(url))}
    return {}
