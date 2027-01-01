# -*- coding: utf-8 -*-

"""Importa ed esporta i dati personali (dizionari, regole, glossario, scelte, segni di scansione, impostazioni).

Si importa da un'altra installazione (cartella) o da uno zip fatto con Esporta. Si aggiunge e non si cancella; sui
doppioni resta il dato presente, a meno di chiedere il contrario. L'origine puo' essere di chiunque: si leggono solo
i nomi previsti, con limiti di dimensione, e delle impostazioni passa solo un elenco chiuso di voci innocue.
"""

import json
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Dict, Iterable, List, Optional
from xml.etree import ElementTree

import yaml

from engines import consistency, glossary
from packer import Packer, safe_decompress
from singletons.config import config
from utils.constants import DICTIONARY_VERSION

DICTIONARIES, RULES, GLOSSARY, CHOICES, MARKS, SETTINGS = 'dictionaries', 'rules', 'glossary', 'choices', 'marks', 'settings'
DATA_CATEGORIES = (DICTIONARIES, RULES, GLOSSARY, CHOICES, MARKS)
CATEGORIES = DATA_CATEGORIES + (SETTINGS,)

RULE_FILES = ('regole_it.yaml', 'regole.yaml', 'regole_aggiunte.yaml')
GLOSSARY_FILE = 'glossario_utente.yaml'
CHOICES_FILE = 'scelte_traduzioni.yaml'
MARKS_FILE = 'prefs/scan_marks.json'
CONFIG_FILE = 'prefs/config.xml'
SINGLE_FILES = {**{name: RULES for name in RULE_FILES}, GLOSSARY_FILE: GLOSSARY, CHOICES_FILE: CHOICES,
                MARKS_FILE: MARKS, CONFIG_FILE: SETTINGS}
BACKUP_DIR = 'backup_import'

MAX_FILE = 64 * 1024 * 1024
MAX_DICTIONARIES = 50000

# mai chiavi, proxy, indirizzi dei servizi IA, percorsi o modelli di nome file
SAFE_SETTINGS = {
    'interface': ('language', 'theme', 'icon'),
    'translation': ('source', 'destination', 'keep_case', 'auto_validate', 'skip_dictionaries', 'ignore_existing'),
    'dictionaries': ('strong',),
    'save': ('backup', 'experemental'),
    'group': ('original', 'highbit', 'lowbit'),
    'view': ('id', 'instance', 'group', 'source', 'comment', 'colorbar', 'sidebar_wide', 'menubar_shown', 'focus'),
    'scan': ('subfolders', 'ignore_patterns'),
    'assistant': ('shown', 'still', 'donations', 'quiet'),
}
_LANGUAGE = re.compile(r'^[A-Z]{3}_[A-Z]{2}$')
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DEVICES = {'con', 'prn', 'aux', 'nul'} | {f'{p}{n}' for p in ('com', 'lpt') for n in range(1, 10)}


@dataclass
class Targets:
    """Dove stanno i dati di questa installazione."""
    base: str
    dictionaries: str
    glossary: str
    choices: str

    def path(self, key: str) -> str:
        if key == GLOSSARY_FILE:
            return self.glossary
        if key == CHOICES_FILE:
            return self.choices
        if key.startswith('dictionary/'):
            return os.path.join(self.dictionaries, key.split('/', 1)[1])
        return os.path.join(self.base, *key.split('/'))


def current_targets() -> Targets:
    return Targets(os.path.abspath('.'), config.value('dictionaries', 'dictpath') or os.path.abspath('dictionary'),
                   glossary.user_path(), consistency.choices_path())


@dataclass
class Report:
    added: int = 0       # voci o file nuovi
    changed: int = 0     # sostituiti dall'importato
    kept: int = 0        # doppioni diversi: rimasto il presente
    errors: List[str] = field(default_factory=list)
    backup: str = ''


def _safe_dictionary(name: str) -> bool:
    stem, ext = os.path.splitext(name)
    return (ext.lower() == '.dct' and bool(stem) and not name.startswith('.') and not _BAD_NAME.search(name)
            and stem.split('.')[0].strip().lower() not in _DEVICES)


class _Source:

    def __init__(self) -> None:
        self.files: Dict[str, object] = {}      # chiave prevista -> dove leggerla

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        pass


class _FolderSource(_Source):

    def __init__(self, root: str) -> None:
        super().__init__()
        for key in SINGLE_FILES:
            path = os.path.join(root, *key.split('/'))
            if os.path.isfile(path):
                self.files[key] = path
        folder = os.path.join(root, 'dictionary')
        custom = _read_settings_value(self, 'dictionaries', 'dictpath')
        if custom and os.path.isdir(custom) and not custom.startswith('\\\\'):   # mai cartelle di rete da un file altrui
            folder = custom
        elif not os.path.isdir(folder):
            folder = root                       # cartella di soli dizionari
        for entry in sorted(os.scandir(folder), key=lambda e: e.name.lower()):
            if entry.is_file() and _safe_dictionary(entry.name):
                self.files[f'dictionary/{entry.name}'] = entry.path

    def read(self, key: str) -> bytes:
        path = self.files[key]
        if os.path.getsize(path) > MAX_FILE:
            raise ValueError('file too big')
        with open(path, 'rb') as fp:
            return fp.read()


class _ZipSource(_Source):

    def __init__(self, path: str) -> None:
        super().__init__()
        self.zip = zipfile.ZipFile(path)
        for info in self.zip.infolist():
            name = info.filename
            folder, _, leaf = name.partition('/')
            if name in SINGLE_FILES or (folder == 'dictionary' and _safe_dictionary(leaf)):
                self.files[name] = info

    def read(self, key: str) -> bytes:
        info = self.files[key]
        if info.file_size > MAX_FILE:
            raise ValueError('file too big')
        with self.zip.open(info) as fp:
            data = fp.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ValueError('file too big')
        return data

    def close(self) -> None:
        self.zip.close()


def open_source(path: str) -> _Source:
    """Cartella o zip. Solleva OSError/zipfile.BadZipFile se non si apre."""
    source = _FolderSource(path) if os.path.isdir(path) else _ZipSource(path)
    if sum(1 for k in source.files if k.startswith('dictionary/')) > MAX_DICTIONARIES:
        source.close()
        raise ValueError('too many dictionaries')
    return source


def _category(key: str) -> str:
    return DICTIONARIES if key.startswith('dictionary/') else SINGLE_FILES[key]


def inventory(source: _Source) -> Dict[str, int]:
    """Quanti file ci sono per categoria (solo le categorie presenti)."""
    result: Dict[str, int] = {}
    for key in source.files:
        result[_category(key)] = result.get(_category(key), 0) + 1
    return result


def parse_dct(data: bytes) -> list:
    """Voci di un .dct di qualunque versione, portate al formato di oggi: [id, originale, traduzione, commento]."""
    packer = Packer(data, mode='r')
    if packer.get_raw_bytes(3) == b'DCT':
        version = packer.get_byte()
        items = packer.get_json()
    else:
        version = 1
        items = json.loads(safe_decompress(packer.get_content()).decode('utf-8'))
    result = []
    for item in items:
        item = list(item)
        if version == 1:
            item[0] = int(item[0], 16)
            item.append(0)
        if version < 3:
            item.append('')
        if version < 4:
            item.pop(3)
        sid, source, translate, comment = item[:4]
        if not isinstance(sid, int) or not isinstance(source, str) or not isinstance(translate, str):
            raise ValueError('bad dictionary')
        result.append([sid, source, translate, comment])
    return result


def _build_dct(items: list) -> bytes:
    packer = Packer(b'', mode='w')
    packer.put_raw_bytes(b'DCT')
    packer.put_byte(DICTIONARY_VERSION)
    packer.put_json(items)
    return packer.get_content()


def _write(path: str, data: bytes) -> None:
    directory = os.path.dirname(path) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as fp:
            fp.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _dictionary(data: bytes, path: str, wins: bool, report: Report) -> None:
    incoming = parse_dct(data)
    if not os.path.isfile(path):
        _write(path, _build_dct(incoming))
        report.added += 1
        return
    with open(path, 'rb') as fp:
        current = parse_dct(fp.read())
    index = {(i[0], i[1]): n for n, i in enumerate(current)}
    dirty = False
    for item in incoming:
        n = index.get((item[0], item[1]))
        if n is None:
            index[(item[0], item[1])] = len(current)
            current.append(item)
            report.added += 1
            dirty = True
        elif current[n][2] != item[2]:
            if wins:
                current[n] = item
                report.changed += 1
                dirty = True
            else:
                report.kept += 1
    if dirty:
        _write(path, _build_dct(current))


def _yaml(data: bytes) -> dict:
    value = yaml.safe_load(data.decode('utf-8-sig')) or {}
    if not isinstance(value, dict):
        raise ValueError('bad yaml')
    return value


def _rules(data: bytes, path: str, wins: bool, report: Report) -> None:
    _yaml(data)
    if not os.path.isfile(path):
        _write(path, data)
        report.added += 1
        return
    with open(path, 'rb') as fp:
        same = fp.read().replace(b'\r\n', b'\n') == data.replace(b'\r\n', b'\n')
    if same:
        return
    if wins:
        _write(path, data)
        report.changed += 1
    else:
        report.kept += 1


def _merge(current: dict, incoming: dict, wins: bool, report: Report) -> bool:
    dirty = False
    for key, value in incoming.items():
        if key not in current:
            current[key] = value
            report.added += 1
            dirty = True
        elif current[key] != value:
            if wins:
                current[key] = value
                report.changed += 1
                dirty = True
            else:
                report.kept += 1
    return dirty


def _glossary(data: bytes, path: str, wins: bool, report: Report) -> None:
    raw = _yaml(data).get('glossario')
    entries = [glossary._entry(r, glossary.ORIGIN_USER) for r in (raw if isinstance(raw, list) else [])]
    current = {e.key: e for e in glossary.load_user(path)}
    dirty = False
    for entry in (e for e in entries if e):
        # una voce con la lingua si confronta anche con quella senza, che oggi vale per la stessa lingua
        other = current.get(entry.key) or current.get((entry.en.lower(), ''))
        if other is None:
            report.added += 1
        elif (other.it, other.maiuscole, other.note) == (entry.it, entry.maiuscole, entry.note):
            continue
        elif wins:
            del current[other.key]
            report.changed += 1
        else:
            report.kept += 1
            continue
        current[entry.key] = entry
        dirty = True
    if dirty:
        glossary.save_user(list(current.values()), path)


def _choices(data: bytes, path: str, wins: bool, report: Report) -> None:
    raw = _yaml(data).get('scelte')
    incoming = {str(k): str(v) for k, v in raw.items() if v} if isinstance(raw, dict) else {}
    current = dict(consistency.load_choices(path))
    if _merge(current, incoming, wins, report):
        consistency.save_choices(current, path)


def _marks(data: bytes, path: str, wins: bool, report: Report) -> None:
    incoming = json.loads(data.decode('utf-8-sig')).get('files')
    if not isinstance(incoming, dict):
        raise ValueError('bad marks')
    current = {}
    if os.path.isfile(path):
        with open(path, encoding='utf-8') as fp:
            current = json.load(fp).get('files', {})
    if _merge(current, {k: v for k, v in incoming.items() if isinstance(v, dict)}, wins, report):
        _write(path, json.dumps({'version': 1, 'files': current}, ensure_ascii=False).encode('utf-8'))


def _settings_values(data: bytes) -> dict:
    if len(data) > 1024 * 1024 or b'<!DOCTYPE' in data:
        raise ValueError('bad settings')
    root = ElementTree.fromstring(data)
    return {(section.tag, option.tag): (option.text or '') for section in root for option in section}


def _read_settings_value(source: _Source, section: str, option: str) -> str:
    if CONFIG_FILE not in source.files:
        return ''
    try:
        return _settings_values(source.read(CONFIG_FILE)).get((section, option), '')
    except (OSError, ValueError, ElementTree.ParseError):
        return ''


def _settings(data: bytes, report: Report) -> None:
    values = _settings_values(data)
    for section, options in SAFE_SETTINGS.items():
        for option in options:
            text = values.get((section, option))
            default = config.DEFAULTS.get(section, {}).get(option)
            if text is None or len(text) > 500:
                continue
            if isinstance(default, bool):
                if text.lower() not in ('true', 'false'):
                    continue
                value = text.lower() == 'true'
            else:
                value = text
                if option in ('source', 'destination') and section == 'translation' and not _LANGUAGE.match(text):
                    continue
            if config.value(section, option) != value:
                config.set_value(section, option, value)
                report.changed += 1
    config.save()


def _export_settings() -> bytes:
    root = ElementTree.Element('config')
    for section, options in SAFE_SETTINGS.items():
        element = ElementTree.SubElement(root, section)
        for option in options:
            value = config.value(section, option)
            if value is not None:
                text = ('true' if value else 'false') if isinstance(value, bool) else str(value)
                ElementTree.SubElement(element, option).text = text
    return ElementTree.tostring(root, encoding='utf-8')


def _own_files(targets: Targets, categories: Iterable[str]) -> List[str]:
    keys = [k for k, c in SINGLE_FILES.items() if c in categories and c != SETTINGS and os.path.isfile(targets.path(k))]
    if DICTIONARIES in categories and os.path.isdir(targets.dictionaries):
        keys += sorted(f'dictionary/{n}' for n in os.listdir(targets.dictionaries) if _safe_dictionary(n))
    return keys


def export_data(targets: Targets, zip_path: str, categories: Iterable[str],
                on_progress: Callable[[int, int], None] = lambda done, total: None) -> int:
    """Scrive lo zip e restituisce quanti file contiene."""
    categories = set(categories)
    keys = _own_files(targets, categories)
    temporary = zip_path + '.tmp'
    try:
        with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
            for n, key in enumerate(keys, 1):
                archive.write(targets.path(key), key)
                on_progress(n, len(keys))
            if SETTINGS in categories:
                archive.writestr(CONFIG_FILE, _export_settings())
        os.replace(temporary, zip_path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return len(keys) + (1 if SETTINGS in categories else 0)


def import_data(source: _Source, targets: Targets, categories: Iterable[str], imported_wins: bool,
                on_progress: Callable[[int, int], None] = lambda done, total: None) -> Report:
    """Importa le categorie scelte, dopo aver messo da parte una copia dei dati presenti."""
    categories = set(categories)
    keys = [k for k in source.files if _category(k) in categories]
    report = Report()
    if keys:
        folder = os.path.join(targets.base, BACKUP_DIR)
        os.makedirs(folder, exist_ok=True)
        report.backup = os.path.join(folder, f'prima_{datetime.now():%Y%m%d_%H%M%S_%f}.zip')
        export_data(targets, report.backup, CATEGORIES)          # se non riesce, non si importa niente
    handlers = {RULES: _rules, GLOSSARY: _glossary, CHOICES: _choices, MARKS: _marks}
    for n, key in enumerate(keys, 1):
        category = _category(key)
        try:
            data = source.read(key)
            if category == DICTIONARIES:
                _dictionary(data, targets.path(key), imported_wins, report)
            elif category == SETTINGS:
                _settings(data, report)
            else:
                handlers[category](data, targets.path(key), imported_wins, report)
        except Exception:                                        # un file rovinato non ferma gli altri
            report.errors.append(key.rsplit('/', 1)[-1])
        on_progress(n, len(keys))
    return report
