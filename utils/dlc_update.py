# -*- coding: utf-8 -*-

"""Aggiorna prefs/dlc.ini con i pacchetti (espansioni, giochi, kit...) installati e non ancora elencati.

I nomi nelle 18 lingue si leggono dai dati dell'installer del gioco
(<gioco>/__Installer/DLC/<codice>/__Installer/installerdata.xml), la stessa fonte del file originale.
Il campo Code (SIMS4.OFF.SOLP.0x...) non è nei dati dell'installer e il programma non lo usa: per le voci nuove manca.
"""

import os
import re
import tempfile
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from singletons.messages import msg

PACK_CODE = re.compile(r'^(EP|GP|SP|FP)\d+$', re.IGNORECASE)
INI_SECTION = re.compile(r'^\[([A-Za-z]+\d+)\]\s*$', re.MULTILINE)


@dataclass
class DlcUpdate:
    added: List[str] = field(default_factory=list)
    skipped: List[Tuple[str, str]] = field(default_factory=list)      # (codice, motivo)


def _natural(code: str):
    m = re.match(r'([A-Za-z]+)(\d+)$', code)
    return (m.group(1).upper(), int(m.group(2))) if m else (code, 0)


def installed_packs(gamepath: str) -> List[str]:
    if not gamepath or not os.path.isdir(gamepath):
        return []
    return sorted((d for d in os.listdir(gamepath)
                   if PACK_CODE.match(d) and os.path.isdir(os.path.join(gamepath, d))), key=_natural)


def known_packs(ini_path: str) -> set:
    try:
        with open(ini_path, 'r', encoding='utf-8') as fp:
            return {c.upper() for c in INI_SECTION.findall(fp.read())}
    except OSError:
        return set()


def read_titles(gamepath: str, code: str) -> List[Tuple[str, str]]:
    """[(lingua, nome)] dai dati dell'installer; vuoto se non ci sono."""
    path = os.path.join(gamepath, '__Installer', 'DLC', code, '__Installer', 'installerdata.xml')
    try:
        tree = ElementTree.parse(path)
    except (OSError, ElementTree.ParseError):
        return []
    titles = []
    for node in tree.getroot().iter('gameTitle'):
        locale, text = node.get('locale'), (node.text or '').strip()
        if locale and text and re.match(r'^[a-z]{2}_[A-Z]{2}$', locale) and '\n' not in text:
            titles.append((locale, text))
    return titles


def missing_packs(gamepath: str, ini_path: str) -> List[str]:
    known = known_packs(ini_path)
    return [c for c in installed_packs(gamepath) if c.upper() not in known]


def update_dlc_ini(gamepath: str, ini_path: str) -> DlcUpdate:
    """Aggiunge in fondo a dlc.ini le sezioni mancanti. Il resto del file non si tocca (stessi a capo)."""
    result = DlcUpdate()
    todo = missing_packs(gamepath, ini_path)
    if not todo:
        return result

    try:
        with open(ini_path, 'r', encoding='utf-8', newline='') as fp:
            content = fp.read()
    except OSError:
        content = ''
    newline = '\r\n' if '\r\n' in content or not content else '\n'

    blocks = []
    for code in todo:
        titles = read_titles(gamepath, code)
        if not any(loc == 'en_US' for loc, _ in titles):
            result.skipped.append((code, msg('name not found in the installer data')))
            continue
        lines = [f'[{code.upper()}]'] + [f'Name_{loc} = {text}' for loc, text in titles]
        blocks.append(newline.join(lines) + newline)
        result.added.append(code.upper())

    if blocks:
        if content and not content.endswith(newline):
            content += newline
        if content and not content.endswith(newline * 2):
            content += newline
        content += newline.join(blocks)

        directory = os.path.dirname(os.path.abspath(ini_path))
        fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8', newline='') as fp:
                fp.write(content)
            os.replace(tmp, ini_path)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    return result
