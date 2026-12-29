# -*- coding: utf-8 -*-

"""Glossario: le voci di regole_it.yaml più quelle dell'utente (glossario_utente.yaml).

Il file dell'utente è separato apposta: regole_it.yaml si modifica a mano e ha dei commenti che un programma
che lo riscrive perderebbe. Il percorso del file utente si può cambiare (config.xml, sezione glossary > file),
ad esempio per tenerlo in una cartella sincronizzata tra due PC. Se una voce utente ha lo stesso termine inglese
di una voce di regole_it.yaml, vince quella dell'utente.
"""

import os
import tempfile
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import yaml

from singletons.config import config

USER_FILE = 'glossario_utente.yaml'
SEGUE = 'segue'
ESATTE = 'esatte'
TO_CONFIRM = 'DA CONFERMARE'

ORIGIN_RULES = 'regole'
ORIGIN_USER = 'utente'

_HEADER = ('# Glossario dell\'utente (Lingo - Sims 4 Translator). Si modifica dalla finestra Glossario.\n'
           '# Le voci qui vincono su quelle di regole_it.yaml con lo stesso termine inglese.\n'
           '# maiuscole: segue (si adatta al testo) | esatte (sempre come scritto)\n')


@dataclass(frozen=True)
class Entry:
    en: str
    it: str
    maiuscole: str = SEGUE
    note: str = ''
    origin: str = ORIGIN_USER

    @property
    def usable(self) -> bool:
        """Le voci senza traduzione decisa non si impongono (né ai motori IA né nei controlli)."""
        return bool(self.en and self.it and self.it.upper() != TO_CONFIRM)


_cache: Dict[str, Tuple[tuple, List[Entry]]] = {}
_problems: Dict[str, str] = {}         # percorso -> che cosa non va nel file


def user_path(path: Optional[str] = None) -> str:
    return os.path.abspath(path or config.value('glossary', 'file') or USER_FILE)


def _entry(raw, origin: str) -> Optional[Entry]:
    if not isinstance(raw, dict):
        return None
    en, it = str(raw.get('en') or '').strip(), str(raw.get('it') or raw.get('traduzione') or '').strip()
    if not en:
        return None
    how = ESATTE if raw.get('maiuscole') == ESATTE else SEGUE
    return Entry(en, it, how, str(raw.get('note') or '').strip(), origin)


def entries_from_rules(rules: dict) -> List[Entry]:
    raw = rules.get('glossario') if isinstance(rules, dict) else None
    return [e for e in (_entry(r, ORIGIN_RULES) for r in (raw if isinstance(raw, list) else [])) if e]


def load_user(path: Optional[str] = None) -> List[Entry]:
    """Voci del file utente (con cache finché il file non cambia). File mancante o rotto: nessuna voce."""
    path = user_path(path)
    try:
        stat = os.stat(path)
    except OSError:
        _problems.pop(path, None)
        return []
    signature = (stat.st_mtime_ns, stat.st_size)
    cached = _cache.get(path)
    if cached and cached[0] == signature:
        return cached[1]
    _problems.pop(path, None)
    try:
        with open(path, 'r', encoding='utf-8') as fp:
            data = yaml.safe_load(fp) or {}
        raw = data.get('glossario') if isinstance(data, dict) else data
        entries = [e for e in (_entry(r, ORIGIN_USER) for r in (raw if isinstance(raw, list) else [])) if e]
    except (OSError, ValueError, yaml.YAMLError) as e:
        from engines.prompt import yaml_problem      # qui: prompt importa questo modulo
        _problems[path] = yaml_problem(os.path.basename(path), e)
        entries = []
    _cache[path] = (signature, entries)
    return entries


def user_problem(path: Optional[str] = None) -> Optional[str]:
    """Che cosa non va nel glossario dell'utente, con la riga (None = a posto o file assente)."""
    load_user(path)
    return _problems.get(user_path(path))


def merged(rules: dict, path: Optional[str] = None) -> List[Entry]:
    """Voci di regole_it.yaml e dell'utente; a parità di termine inglese (senza badare alle maiuscole) vince l'utente."""
    result: Dict[str, Entry] = {}
    for entry in entries_from_rules(rules) + load_user(path):
        result[entry.en.lower()] = entry
    return list(result.values())


def save_user(entries: List[Entry], path: Optional[str] = None) -> None:
    """Scrive il file utente (solo le voci con origine 'utente'), in modo atomico: o tutto o niente."""
    path = user_path(path)
    seen = set()
    data = []
    for e in entries:
        if e.origin != ORIGIN_USER or not e.en.strip() or e.en.strip().lower() in seen:
            continue
        seen.add(e.en.strip().lower())
        item = {'en': e.en.strip(), 'it': e.it.strip(), 'maiuscole': e.maiuscole}
        if e.note.strip():
            item['note'] = e.note.strip()
        data.append(item)

    directory = os.path.dirname(path) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fp:
            fp.write(_HEADER)
            yaml.safe_dump({'glossario': data}, fp, allow_unicode=True, sort_keys=False, default_flow_style=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    _cache.pop(path, None)
