# -*- coding: utf-8 -*-

"""Chiavi API nel Gestore credenziali di Windows (libreria keyring).

Le chiavi non vanno mai in config.xml né nel repository, e restano locali su ogni PC.
"""

from typing import Dict

import keyring
from singletons.messages import msg

from singletons.config import config

SERVICE = 'Lingo-Sims4Translator'
LEGACY_SERVICES = ('Sims4TranslatorITA',)      # nome usato fino alla 1.7.21: le chiavi gia' salvate si spostano da sole

KEY_DEEPL = 'deepl'
KEY_OPENAI = 'openai'   # servizio compatibile OpenAI (DeepSeek, OpenRouter, Ollama, LM Studio...)
KEY_CLAUDE = 'claude'
KEY_PROXY = 'proxy'     # solo la password del proxy manuale

_cache: Dict[str, str] = {}


class CredentialError(Exception):
    """Il Gestore credenziali non è utilizzabile."""


def _wrap(e: Exception) -> CredentialError:
    return CredentialError(msg('Windows Credential Manager cannot be used: {}', e))


def get_key(name: str) -> str:
    """Restituisce la chiave salvata ('' se non c'è). Solleva CredentialError se il Gestore non risponde."""
    if name not in _cache:
        try:
            value = keyring.get_password(SERVICE, name) or ''
            if not value:
                value = _migrate_legacy(name)
            _cache[name] = value
        except Exception as e:
            raise _wrap(e)
    return _cache[name]


def _migrate_legacy(name: str) -> str:
    """Se la chiave e' ancora sotto il vecchio nome del programma la copia sotto il nuovo e, solo dopo averla riletta
    identica, toglie quella vecchia. Se qualcosa non va la vecchia resta dov'e': non si perde mai."""
    for legacy in LEGACY_SERVICES:
        old = keyring.get_password(legacy, name) or ''
        if not old:
            continue
        keyring.set_password(SERVICE, name, old)
        if keyring.get_password(SERVICE, name) == old:
            keyring.delete_password(legacy, name)
        return old
    return ''


def has_key(name: str) -> bool:
    try:
        return bool(get_key(name))
    except CredentialError:
        return False


def set_key(name: str, value: str) -> None:
    """Salva la chiave; un valore vuoto la cancella."""
    value = (value or '').strip()
    if not value:
        delete_key(name)
        return
    try:
        keyring.set_password(SERVICE, name, value)
    except Exception as e:
        raise _wrap(e)
    _cache[name] = value


def delete_key(name: str) -> None:
    try:
        for service in (SERVICE,) + LEGACY_SERVICES:
            if keyring.get_password(service, name) is not None:
                keyring.delete_password(service, name)
    except Exception as e:
        raise _wrap(e)
    _cache[name] = ''


def migrate_plaintext_deepl_key() -> bool:
    """Sposta la chiave DeepL da config.xml (in chiaro) al Gestore credenziali.

    Restituisce True se ha spostato qualcosa. Se il Gestore non risponde o la chiave non si rilegge
    identica, la vecchia chiave resta dov'è: non si perde mai.
    """
    old = (config.value('api', 'deepl_key') or '').strip()
    if not old:
        return False
    try:
        set_key(KEY_DEEPL, old)
        _cache.pop(KEY_DEEPL, None)
        if get_key(KEY_DEEPL) != old:
            return False
    except CredentialError:
        return False
    config.set_value('api', 'deepl_key', '')
    config.save()
    return True
