# -*- coding: utf-8 -*-
"""Gli assistenti in più: pacchetti di soli dati (immagini WebP e model.json) nella cartella 'assistenti'.

Il Lingo di base sta dentro il programma e non passa di qui: è il ripiego se un pacchetto manca o è rovinato.
Un pacchetto può contenere solo model.json e file .webp: qualunque altra cosa lo fa rifiutare.
"""

import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import requests

from utils.constants import PROJECT_REPO

FOLDER = 'assistenti'
FORMAT = 1
REQUIRED = ('idle', 'walk_left', 'walk_right', 'wave', 'happy')
MAX_FILES, MAX_FILE, MAX_UNPACKED = 1500, 12 * 1024 * 1024, 120 * 1024 * 1024
_ID = re.compile(r'[a-z0-9][a-z0-9-]{1,39}')
_FILE = re.compile(r'(?:[A-Za-z0-9_-]+/){0,3}[A-Za-z0-9_-]+\.webp')


@dataclass(frozen=True)
class Offer:
    """Un assistente che si può scaricare. L'impronta sta nel programma, che è firmato: un file diverso non passa."""
    id: str
    name: str
    size: int
    sha256: str

    @property
    def url(self) -> str:
        return f'https://github.com/{PROJECT_REPO}/releases/download/assistenti/{self.id}.zip'


CATALOG = (
    Offer('lingo-3d', 'Lingo 3D', 11348934, '0cc3c65c130e070d7ab5dc6d2445c19fd61fb95b0b260ccb12823945855eb20b'),
    Offer('lingo-androide-f', 'Lingo Androide (donna)', 6672105, 'c190876803d3a7394b9f5730886ecd0b644cc38317ff7c6bc36b79c41428841e'),
)


# Quanto arrivano i gesti a sinistra e a destra dei piedi, in punti dell'immagine, per i pacchetti che non lo dicono
# da soli ("reach" in model.json). Senza nessuna misura si conta l'immagine intera.
REACH = {'lingo-3d': (286, 283), 'lingo-androide-f': (171, 182)}
HAT = {'lingo-androide-f': 0.40}           # grandezza del cappello di Natale ("hat" in model.json); di solito 0.56


@dataclass(frozen=True)
class Move:
    folder: str
    frames: int
    fps: float
    loop: bool
    head: Tuple[Tuple[float, float], ...]      # cima della testa per ogni immagine (per il cappello); può mancare


@dataclass(frozen=True)
class Robot:
    id: str
    name: str
    path: str
    preview: str
    frame: Tuple[int, int]
    feet: Tuple[float, float]
    walk_speed: float                           # punti al secondo nel riquadro 166x200
    moves: Dict[str, Move]
    reach: Tuple[float, float]                  # quanto arrivano i gesti a sinistra e a destra dei piedi
    hat: float = 0.56

    @property
    def top(self) -> float:
        """Dove comincia la testa da fermo, in punti dell'immagine."""
        head = self.moves['idle'].head
        return min(max(0.0, head[0][1]), self.feet[1] * 0.6) if head else 0.0


def _number(value, low, high) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f'numero fuori misura: {value!r}')
    return value


def _point(value) -> Tuple[float, float]:
    x, y = value
    return _number(x, -4000, 4000), _number(y, -4000, 4000)


def parse(data: dict, path: str, exists: Callable[[str], bool]) -> Robot:
    """Controlla model.json e che le sue immagini ci siano tutte. ValueError se qualcosa non va."""
    try:
        if data['format'] != FORMAT or not _ID.fullmatch(data['id']):
            raise ValueError('formato o nome interno non valido')
        width, height = (int(_number(data['frame'][k], 50, 2000)) for k in ('width', 'height'))
        moves = {}
        for raw in data['moves']:
            folder, frames = raw['folder'], int(_number(raw['frames'], 1, 300))
            if any(not _FILE.fullmatch(f'{folder}/{i:04d}.webp') or not exists(f'{folder}/{i:04d}.webp')
                   for i in range(1, frames + 1)):
                raise ValueError(f'mancano immagini in {folder}')
            head = tuple(_point(h) for h in raw.get('head') or ())
            moves[str(raw['id'])] = Move(folder, frames, _number(raw['fps'], 1, 60), bool(raw['loop']),
                                         head if len(head) == frames else ())
        if any(m not in moves for m in REQUIRED):
            raise ValueError('mancano movenze obbligatorie')
        preview = data['preview']
        if not _FILE.fullmatch(preview) or not exists(preview):
            raise ValueError('manca l\'anteprima')
        name = ' '.join(str(data['name']).split())[:40] or data['id']
        feet = _number(data['feet'][0], 1, width - 1), _number(data['feet'][1], height * 0.3, height)
        reach = data.get('reach') or REACH.get(data['id']) or (feet[0], width - feet[0])
        reach = tuple(_number(r, 10, 2000) for r in reach)
        if len(data['feet']) != 2 or len(reach) != 2:
            raise ValueError('misure non valide')
        return Robot(data['id'], name, path, preview, (width, height), feet,
                     _number(data['walk_speed'], 5, 600), moves, reach,
                     _number(data.get('hat') or HAT.get(data['id']) or 0.56, 0.1, 2))
    except (KeyError, IndexError, TypeError, AttributeError) as e:
        raise ValueError(f'model.json non valido: {e!r}') from e


def load(robot_id: str) -> Optional[Robot]:
    """L'assistente installato con quel nome interno, o None se manca o è rovinato."""
    if not isinstance(robot_id, str) or not _ID.fullmatch(robot_id):
        return None
    path = os.path.abspath(os.path.join(FOLDER, robot_id))
    try:
        with open(os.path.join(path, 'model.json'), 'r', encoding='utf-8') as fp:
            robot = parse(json.load(fp), path, lambda name: os.path.isfile(os.path.join(path, name)))
    except (OSError, ValueError):
        return None
    return robot if robot.id == robot_id else None


def installed() -> List[Robot]:
    try:
        names = sorted(os.listdir(FOLDER))
    except OSError:
        return []
    return [r for r in map(load, names) if r]


def _move(source: str, target: str) -> None:
    """Sposta una cartella. Windows può tenere occupati per un attimo i file appena scritti (antivirus): si riprova."""
    for wait in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, None):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def install(zip_path: str) -> Robot:
    """Controlla il pacchetto e lo mette nella cartella degli assistenti. ValueError se non è un pacchetto buono."""
    os.makedirs(FOLDER, exist_ok=True)
    temporary = tempfile.mkdtemp(prefix='.nuovo_', dir=FOLDER)
    try:
        with zipfile.ZipFile(zip_path) as z:
            members = [m for m in z.infolist() if not m.is_dir()]
            names = {m.filename for m in members}
            if len(members) > MAX_FILES or len(names) != len(members) or sum(m.file_size for m in members) > MAX_UNPACKED:
                raise ValueError('pacchetto troppo grande')
            for m in members:
                if m.file_size > MAX_FILE or not (m.filename == 'model.json' or _FILE.fullmatch(m.filename)):
                    raise ValueError(f'file non ammesso: {m.filename}')
            if 'model.json' not in names:
                raise ValueError('manca model.json')
            robot = parse(json.loads(z.read('model.json').decode('utf-8')), '', names.__contains__)
            for m in members:
                data = z.read(m)
                if m.filename != 'model.json' and not (data[:4] == b'RIFF' and data[8:12] == b'WEBP'):
                    raise ValueError(f'non è una immagine: {m.filename}')
                target = os.path.join(temporary, *m.filename.split('/'))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, 'wb') as fp:
                    fp.write(data)
        final = os.path.join(FOLDER, robot.id)
        old = temporary + '_prima'
        if os.path.isdir(final):
            _move(final, old)                               # quello di prima si butta solo quando il nuovo è al suo posto
        try:
            _move(temporary, final)
        except OSError:
            if os.path.isdir(old):
                _move(old, final)
            raise
        shutil.rmtree(old, ignore_errors=True)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, RecursionError) as e:
        raise ValueError(str(e)) from e
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    result = load(robot.id)
    if result is None:
        raise ValueError('pacchetto non leggibile')
    return result


def remove(robot_id: str) -> None:
    if _ID.fullmatch(robot_id or ''):
        shutil.rmtree(os.path.join(FOLDER, robot_id), ignore_errors=True)


NOT_AVAILABLE, FAILED, STOPPED = 'not available', 'failed', 'stopped'


def download(offer: Offer, on_progress: Callable[[int], None] = lambda p: None,
             should_stop: Callable[[], bool] = lambda: False, session=None) -> Tuple[Optional[Robot], str]:
    """Scarica un assistente del catalogo, ne controlla l'impronta e lo installa. (assistente, '' o il motivo)."""
    from engines import updater
    folder = tempfile.mkdtemp(prefix='lingo_assistente_')
    path = os.path.join(folder, offer.id + '.zip')
    try:
        with (session or updater._session()).get(offer.url, stream=True, timeout=(10, 60)) as r:
            if r.status_code == 404:
                return None, NOT_AVAILABLE
            r.raise_for_status()
            done = 0
            with open(path, 'wb') as fp:
                for chunk in r.iter_content(chunk_size=128 * 1024):
                    if should_stop():
                        return None, STOPPED
                    done += len(chunk)
                    if done > offer.size:
                        return None, FAILED
                    fp.write(chunk)
                    on_progress(int(100 * done / offer.size))
        if updater.file_sha256(path) != offer.sha256:
            return None, FAILED
        return install(path), ''
    except (requests.RequestException, OSError, ValueError):
        return None, FAILED
    finally:
        shutil.rmtree(folder, ignore_errors=True)
