# -*- coding: utf-8 -*-
"""Firma Ed25519 degli aggiornamenti: si accetta solo un file firmato con la chiave segreta di chi pubblica.

L'impronta SHA-256 di GitHub dice che il file e' arrivato intero; la firma dice che lo ha pubblicato davvero il
proprietario, anche se qualcuno entrasse nel suo account. Nella firma c'e' anche il numero di versione, cosi' un
file vecchio (firmato) non puo' essere ripresentato come nuovo.
"""

import base64
import binascii

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from engines import update_key


def message(version: str, sha256: str) -> bytes:
    return f'lingo-update-v1\n{version}\n{sha256.lower()}\n'.encode('ascii')


def public_key() -> str:
    return update_key.PUBLIC_KEY


def verify(version: str, sha256: str, signature: str, key_hex: str = '') -> bool:
    """True solo se la firma (base64) e' giusta per quella versione e quell'impronta."""
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(key_hex or public_key()))
        key.verify(base64.b64decode(signature.strip(), validate=True), message(version, sha256))
    except (InvalidSignature, ValueError, binascii.Error):
        return False
    return True
