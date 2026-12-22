# -*- coding: utf-8 -*-

"""Incoerenze nei dizionari: lo stesso testo originale tradotto in modi diversi.

Si leggono i file .dct direttamente (sola lettura), così si sa in quali dizionari compare ogni traduzione.
La scelta dell'utente non riscrive nessun dizionario: va in un file a parte (scelte_traduzioni.yaml) e da quel
momento la ricerca nei dizionari restituisce quella traduzione, senza segnalare ambiguità.
"""

import glob
import os
import tempfile
import json
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import yaml

from singletons.config import config

CHOICES_FILE = 'scelte_traduzioni.yaml'

_HEADER = ('# Traduzioni scelte dall\'utente per i testi con più traduzioni nei dizionari (Lingo - Sims 4 Translator).\n'
           '# Si modifica dalla finestra Traduzione > Incoerenze dei dizionari.\n')


@dataclass
class Inconsistency:
    source: str
    variants: Dict[str, List[str]] = field(default_factory=dict)   # traduzione -> nomi dei dizionari che la usano

    @property
    def uses(self) -> int:
        return sum(len(v) for v in self.variants.values())

    def most_used(self) -> str:
        return max(self.variants, key=lambda t: len(self.variants[t]))


def read_dct(path: str) -> List[Tuple[str, str]]:
    """Coppie (originale, traduzione) di un .dct (tutte le versioni del formato). File illeggibile: lista vuota."""
    from packer import Packer, safe_decompress
    try:
        with open(path, 'rb') as fp:
            packer = Packer(fp.read(), mode='r')
        if packer.get_raw_bytes(3) == b'DCT':
            packer.get_byte()
            items = packer.get_json()
        else:
            items = json.loads(safe_decompress(packer.get_content()).decode('utf-8'))
        return [(i[1], i[2]) for i in items if len(i) > 2 and isinstance(i[1], str) and isinstance(i[2], str)]
    except Exception:
        return []


def scan(directory: str, on_progress: Optional[Callable[[int, int], None]] = None,
         should_stop: Optional[Callable[[], bool]] = None) -> List[Inconsistency]:
    """Testi originali con più di una traduzione nei dizionari della cartella, i più usati per primi."""
    files = sorted(glob.glob(os.path.join(directory, '*.dct')))
    found: Dict[str, Dict[str, List[str]]] = {}

    for n, path in enumerate(files, 1):
        if should_stop and should_stop():
            break
        name = os.path.splitext(os.path.basename(path))[0]
        for source, translation in read_dct(path):
            # come il resto del programma: righe vuote o non tradotte (uguali all'originale) non contano
            if not source.strip() or not translation.strip() or source == translation:
                continue
            names = found.setdefault(source, {}).setdefault(translation, [])
            if name not in names:
                names.append(name)
        if on_progress:
            on_progress(n, len(files))

    result = [Inconsistency(s, v) for s, v in found.items() if len(v) > 1]
    result.sort(key=lambda i: (-i.uses, i.source.lower()))
    return result


# --- scelte dell'utente
_cache: Dict[str, Tuple[tuple, Dict[str, str]]] = {}


def choices_path(path: Optional[str] = None) -> str:
    return os.path.abspath(path or config.value('memory', 'choices_file') or CHOICES_FILE)


def load_choices(path: Optional[str] = None) -> Dict[str, str]:
    path = choices_path(path)
    try:
        stat = os.stat(path)
    except OSError:
        return {}
    signature = (stat.st_mtime_ns, stat.st_size)
    cached = _cache.get(path)
    if cached and cached[0] == signature:
        return cached[1]
    try:
        with open(path, 'r', encoding='utf-8') as fp:
            data = yaml.safe_load(fp) or {}
        raw = data.get('scelte') if isinstance(data, dict) else None
        choices = {str(k): str(v) for k, v in raw.items() if v} if isinstance(raw, dict) else {}
    except (OSError, yaml.YAMLError):
        choices = {}
    _cache[path] = (signature, choices)
    return choices


def save_choices(choices: Dict[str, str], path: Optional[str] = None) -> None:
    path = choices_path(path)
    directory = os.path.dirname(path) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fp:
            fp.write(_HEADER)
            yaml.safe_dump({'scelte': dict(choices)}, fp, allow_unicode=True, sort_keys=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    _cache.pop(path, None)


def apply_choice(source: str, translations: list, path: Optional[str] = None) -> list:
    """Se l'utente ha scelto una traduzione per questo testo ed è tra quelle note, la restituisce da sola."""
    chosen = load_choices(path).get(source)
    if chosen and chosen in translations:
        return [chosen]
    return translations
