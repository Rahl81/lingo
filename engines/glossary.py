# -*- coding: utf-8 -*-

"""Glossario: le voci di regole_it.yaml più quelle dell'utente (glossario_utente.yaml).

Il file dell'utente è separato apposta: regole_it.yaml si modifica a mano e ha dei commenti che un programma
che lo riscrive perderebbe. Il percorso del file utente si può cambiare (config.xml, sezione glossary > file),
ad esempio per tenerlo in una cartella sincronizzata tra due PC. Se una voce utente ha lo stesso termine inglese
di una voce di regole_it.yaml, vince quella dell'utente.

Ogni voce dell'utente ricorda la lingua in cui si traduceva (lingua: ITA, GER...). Quelle senza lingua, scritte
prima, valgono per tutte; a parita' di termine vince quella con la lingua.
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
ORIGIN_COMMUNITY = 'comunita'
COMMUNITY_FILE = 'glossario_comunita.yaml'   # i termini scaricati, separati dai propri

_HEADER = ('# Glossario dell\'utente (Lingo - Sims 4 Translator). Si modifica dalla finestra Glossario.\n'
           '# Le voci qui vincono su quelle di regole_it.yaml con lo stesso termine inglese.\n'
           '# maiuscole: segue (si adatta al testo) | esatte (sempre come scritto)\n'
           '# lingua: la lingua di destinazione (ITA, GER...); senza, la voce vale per tutte\n')


@dataclass(frozen=True)
class Entry:
    en: str
    it: str
    maiuscole: str = SEGUE
    note: str = ''
    origin: str = ORIGIN_USER
    lingua: str = ''             # '' = tutte le lingue
    sostituisce: str = ''        # termine della comunità scelto al posto di questa mia traduzione

    @property
    def key(self) -> Tuple[str, str]:
        return self.en.strip().lower(), self.lingua

    def applies(self, language: str) -> bool:
        return self.lingua in ('', language)

    @property
    def usable(self) -> bool:
        """Le voci senza traduzione decisa non si impongono (né ai motori IA né nei controlli)."""
        return bool(self.en and self.it and self.it.upper() != TO_CONFIRM)


_cache: Dict[str, Tuple[tuple, List[Entry]]] = {}
_problems: Dict[str, str] = {}         # percorso -> che cosa non va nel file


def language_key(destination: Optional[str] = None) -> str:
    return str(destination or config.value('translation', 'destination') or '')[:3].upper()


def user_path(path: Optional[str] = None) -> str:
    return os.path.abspath(path or config.value('glossary', 'file') or USER_FILE)


def _entry(raw, origin: str) -> Optional[Entry]:
    if not isinstance(raw, dict):
        return None
    en, it = str(raw.get('en') or '').strip(), str(raw.get('it') or raw.get('traduzione') or '').strip()
    if not en:
        return None
    how = ESATTE if raw.get('maiuscole') == ESATTE else SEGUE
    language = str(raw.get('lingua') or '').strip()[:3].upper()
    return Entry(en, it, how, str(raw.get('note') or '').strip(), origin, language,
                 str(raw.get('sostituisce') or '').strip())


def entries_from_rules(rules: dict) -> List[Entry]:
    raw = rules.get('glossario') if isinstance(rules, dict) else None
    return [e for e in (_entry(r, ORIGIN_RULES) for r in (raw if isinstance(raw, list) else [])) if e]


def community_path(path: Optional[str] = None) -> str:
    """Il file dei termini scaricati sta accanto a quello dell'utente."""
    return os.path.join(os.path.dirname(user_path(path)), COMMUNITY_FILE)


def load_user(path: Optional[str] = None) -> List[Entry]:
    """Voci del file utente (con cache finché il file non cambia). File mancante o rotto: nessuna voce."""
    return _load(user_path(path), ORIGIN_USER)


def load_community(path: Optional[str] = None) -> List[Entry]:
    """Termini scaricati dalla comunità (`path` è quello del file utente)."""
    return _load(community_path(path), ORIGIN_COMMUNITY)


def _load(path: str, origin: str) -> List[Entry]:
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
        entries = [e for e in (_entry(r, origin) for r in (raw if isinstance(raw, list) else [])) if e]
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


def base(rules: dict, user: List[Entry], community: List[Entry], language: str) -> Dict[str, Entry]:
    """Le voci in vigore per una lingua, per termine inglese in minuscolo.

    Nell'ordine: regole, comunità, voci dell'utente (quelle della lingua vincono su quelle senza). Un termine della
    comunità scelto al posto del proprio vale finché il proprio resta quello di allora.
    """
    community = [e for e in community if e.applies(language)]
    own = sorted((e for e in user if e.applies(language)), key=lambda e: bool(e.lingua))
    result: Dict[str, Entry] = {}
    for entry in entries_from_rules(rules) + [e for e in community if not e.sostituisce] + own:
        result[entry.en.lower()] = entry
    for entry in (e for e in community if e.sostituisce):
        current = result.get(entry.en.lower())
        if current is None or current.it == entry.sostituisce:
            result[entry.en.lower()] = entry
    return result


def merged(rules: dict, path: Optional[str] = None, destination: Optional[str] = None) -> List[Entry]:
    """Voci di regole_it.yaml, della comunità e dell'utente per una lingua (vedi `base`)."""
    return list(base(rules, load_user(path), load_community(path), language_key(destination)).values())


def save_user(entries: List[Entry], path: Optional[str] = None) -> None:
    """Scrive il file utente (solo le voci con origine 'utente'), in modo atomico: o tutto o niente."""
    _save(user_path(path), [e for e in entries if e.origin == ORIGIN_USER], _HEADER)


def save_community(entries: List[Entry], path: Optional[str] = None) -> None:
    target = community_path(path)
    if entries:
        _save(target, entries, '# Termini scaricati dalla comunità (Lingo). Si tolgono dalla finestra Glossario.\n')
        return
    if os.path.exists(target):
        os.remove(target)
    _cache.pop(target, None)


def _save(path: str, entries: List[Entry], header: str) -> None:
    seen = set()
    data = []
    for e in entries:
        if not e.en.strip() or e.key in seen:
            continue
        seen.add(e.key)
        item = {'en': e.en.strip(), 'it': e.it.strip(), 'maiuscole': e.maiuscole}
        if e.note.strip():
            item['note'] = e.note.strip()
        if e.lingua:
            item['lingua'] = e.lingua
        if e.sostituisce:
            item['sostituisce'] = e.sostituisce
        data.append(item)

    directory = os.path.dirname(path) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fp:
            fp.write(header)
            yaml.safe_dump({'glossario': data}, fp, allow_unicode=True, sort_keys=False, default_flow_style=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    _cache.pop(path, None)
