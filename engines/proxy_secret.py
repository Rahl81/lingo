# -*- coding: utf-8 -*-
"""La password del proxy non resta in chiaro in config.xml: sta nel Gestore credenziali di Windows.

In configurazione si salva l'indirizzo senza password (http://utente@host:porta); la password si rimette
solo quando serve aprire la connessione.
"""

import re
from typing import Tuple

from engines import credentials
from singletons.config import config

MASK = '••••'
_URL = re.compile(r'^(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*://)?(?P<user>[^/@:]*)(?::(?P<password>[^/]*))?@(?P<rest>.*)$')


def split(url: str) -> Tuple[str, str]:
    """(indirizzo senza password, password). Senza password restituisce l'indirizzo com'e' e ''."""
    m = _URL.match((url or '').strip())
    if not m or m.group('password') is None:
        return (url or '').strip(), ''
    return f"{m.group('scheme') or ''}{m.group('user')}@{m.group('rest')}", m.group('password')


def with_password(url: str, password: str) -> str:
    m = _URL.match((url or '').strip())
    if not password or not m or m.group('password') is not None:
        return (url or '').strip()
    return f"{m.group('scheme') or ''}{m.group('user')}:{password}@{m.group('rest')}"


def hide(url: str) -> str:
    """L'indirizzo con la password coperta, per messaggi e registri."""
    clean, password = split(url)
    return with_password(clean, MASK) if password else clean


def url_for_use(url: str) -> str:
    """Rimette la password salvata, se l'indirizzo ha un utente e nessuna password."""
    if '@' not in (url or ''):
        return url
    try:
        return with_password(url, credentials.get_key(credentials.KEY_PROXY))
    except credentials.CredentialError:
        return url


def url_for_display() -> str:
    """Quello che si mostra nel campo delle Opzioni: con i puntini al posto della password salvata."""
    url = config.value('proxy', 'url') or ''
    try:
        if '@' in url and credentials.has_key(credentials.KEY_PROXY):
            return with_password(url, MASK)
    except credentials.CredentialError:
        pass
    return url


def store(text: str) -> bool:
    """Salva quello che l'utente ha scritto. False se il Gestore non risponde (la configurazione non cambia)."""
    clean, password = split(text)
    try:
        if password and password != MASK:
            credentials.set_key(credentials.KEY_PROXY, password)
        elif not password:
            credentials.delete_key(credentials.KEY_PROXY)
    except credentials.CredentialError:
        return False
    config.set_value('proxy', 'url', clean)
    return True


def migrate_plaintext_password() -> bool:
    """All'avvio: sposta nel Gestore la password rimasta in chiaro nelle vecchie configurazioni."""
    url = config.value('proxy', 'url') or ''
    clean, password = split(url)
    if not password:
        return False
    try:
        credentials.set_key(credentials.KEY_PROXY, password)
        credentials._cache.pop(credentials.KEY_PROXY, None)
        if credentials.get_key(credentials.KEY_PROXY) != password:
            return False
    except credentials.CredentialError:
        return False
    config.set_value('proxy', 'url', clean)
    config.save()
    return True
