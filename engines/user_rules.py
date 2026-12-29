# -*- coding: utf-8 -*-

"""Regole aggiunte dall'utente con "Aggiungi alle regole" (regole_aggiunte.yaml, accanto al programma).

File a parte, scritto solo dal programma: regole_it.yaml e regole.yaml si modificano a mano e perderebbero i commenti.
Una regola può avere un testo con la sua traduzione (quel testo si traduce sempre così, e il modello lo prende a esempio),
un'istruzione scritta a parole, oppure tutte e due. Ogni regola vale solo per la lingua in cui è stata scritta.
"""

import os
import tempfile
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import yaml

from singletons.config import config

USER_FILE = 'regole_aggiunte.yaml'
MAX_EXAMPLES = 40          # esempi nel prompt (i più recenti): un modello piccolo si perde in un elenco lunghissimo

_HEADER = ('# Regole aggiunte dal programma (Lingo - Sims 4 Translator): menu del tasto destro > "Aggiungi alle regole".\n'
           '# Si guardano e si tolgono da Opzioni > Motori IA > Regole di traduzione.\n')


@dataclass(frozen=True)
class UserRule:
    en: str = ''
    text: str = ''
    instruction: str = ''
    language: str = ''

    @property
    def usable(self) -> bool:
        return bool((self.en.strip() and self.text.strip()) or self.instruction.strip())


_cache: Dict[str, Tuple[tuple, List[UserRule]]] = {}
_problems: Dict[str, str] = {}


def user_path(path: Optional[str] = None) -> str:
    return os.path.abspath(path or USER_FILE)


def _key(destination: Optional[str]) -> str:
    return str(destination or config.value('translation', 'destination') or '')[:3].upper()


def load(path: Optional[str] = None) -> List[UserRule]:
    """Tutte le regole, di ogni lingua (con cache finché il file non cambia)."""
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
        raw = data.get('regole') if isinstance(data, dict) else None
        rules = [UserRule(str(r.get('en') or ''), str(r.get('traduzione') or ''), str(r.get('istruzione') or ''),
                          str(r.get('lingua') or 'ITA')[:3].upper()) for r in (raw or []) if isinstance(r, dict)]
    except (OSError, ValueError, TypeError, yaml.YAMLError) as e:
        from engines.prompt import yaml_problem      # qui: prompt importa questo modulo
        _problems[path] = yaml_problem(os.path.basename(path), e)
        rules = []
    _cache[path] = (signature, rules)
    return rules


def problem(path: Optional[str] = None) -> Optional[str]:
    load(path)
    return _problems.get(user_path(path))


def for_language(destination: Optional[str] = None, path: Optional[str] = None) -> List[UserRule]:
    return [r for r in load(path) if r.usable and r.language == _key(destination)]


def exact(source: str, destination: Optional[str] = None) -> Optional[str]:
    """La traduzione imposta per questo testo, se c'è."""
    wanted = (source or '').strip()
    if not wanted:
        return None
    for rule in reversed(for_language(destination)):
        if rule.en.strip() == wanted and rule.text.strip():
            return rule.text.strip()
    return None


def save(rules: List[UserRule], path: Optional[str] = None) -> None:
    """Scrive il file, o tutto o niente. A parità di testo e lingua resta l'ultima regola."""
    path = user_path(path)
    unique: Dict[tuple, UserRule] = {}
    for rule in rules:
        if not rule.usable:
            continue
        key = (rule.language, rule.en.strip() or None, '' if rule.en.strip() else rule.instruction.strip())
        unique.pop(key, None)
        unique[key] = rule
    data = []
    for rule in unique.values():
        item = {'lingua': rule.language}
        for name, value in (('en', rule.en), ('traduzione', rule.text), ('istruzione', rule.instruction)):
            if value.strip():
                item[name] = value.strip()
        data.append(item)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fp:
            fp.write(_HEADER)
            yaml.safe_dump({'regole': data}, fp, allow_unicode=True, sort_keys=False, default_flow_style=False)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    _cache.pop(path, None)


def add(new: List[UserRule], path: Optional[str] = None) -> None:
    current = load(path)
    broken = problem(path)
    if broken:                 # non si riscrive un file rovinato: si perderebbero le regole che contiene
        raise ValueError(broken)
    save(current + list(new), path)
