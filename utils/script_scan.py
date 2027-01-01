# -*- coding: utf-8 -*-
"""Gli script (.ts4script) nella scansione della cartella dei mod. Legge soltanto, non esegue niente.

Per ogni script conta le frasi che stanno solo lì: quelle già presenti nei file di testi dello stesso mod non contano.
Le frasi "sicure" decidono lo stato; quelle da confermare si dicono a parte, perché possono essere messaggi tecnici.

Uno script tradotto si riconosce in due modi: dall'impronta della copia scritta da Lingo (`ScriptDone`), che smette di
valere appena il creatore aggiorna il file, oppure perché le sue frasi sono già nella lingua di destinazione."""

import hashlib
import json
import os
import re
from typing import Dict, Iterable, List, Optional

from ts4script import read_script
from utils import mod_scan as ms
from utils.translation_need import texts_of, _norm

DONE_FILE = './prefs/script_done.json'

# parole comunissime di ogni lingua che in inglese non esistono (per gli script tradotti fuori da Lingo)
_MARKERS = {
    'ITA_IT': 'il lo la gli le di che è e un una per non con sono ti mi del della alla tuo tua questo questa più',
    'SPA_ES': 'el la los las de que y un una por para con es tu su este esta más pero',
    'FRA_FR': 'le la les des que est et un une pour pas avec vous je tu ce cette plus',
    'GER_DE': 'der die das und ist nicht mit du ich ein eine für auf dein mehr',
    'POR_BR': 'o os as de que é um uma para não com você seu sua este mais',
}
_ENGLISH = set('the you your and it is not of for to my with that this what have be are they them there her his she our '
               'will would can when who how why about than very was were been'.split())


class ScriptDone:
    """Le copie tradotte scritte da Lingo: {impronta del file: frasi sicure rimaste in inglese}."""

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path = path or DONE_FILE
        try:
            with open(path, encoding='utf-8') as fp:
                self.data: Dict[str, int] = dict(json.load(fp)['files'])
        except (OSError, ValueError, KeyError, TypeError):
            self.data = {}

    @staticmethod
    def stamp(path: str) -> str:
        digest = hashlib.sha256()
        with open(path, 'rb') as fp:
            for block in iter(lambda: fp.read(1 << 20), b''):
                digest.update(block)
        return digest.hexdigest()

    def left(self, path: str) -> Optional[int]:
        return self.data.get(self.stamp(path)) if self.data else None

    def record(self, path: str, left: int) -> None:
        try:
            self.data[self.stamp(path)] = int(left)
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path, 'w', encoding='utf-8') as fp:
                json.dump({'files': self.data}, fp)
        except OSError:
            pass                    # senza memoria lo script si riconosce comunque dalla lingua


def find_scripts(folder: str, subfolders: bool = True) -> List[str]:
    found: List[str] = []
    if not folder or not os.path.isdir(folder):
        return found
    for root, dirs, files in os.walk(folder):
        found.extend(os.path.join(root, f) for f in files if f.lower().endswith('.ts4script'))
        if not subfolders:
            dirs.clear()
    return sorted(found, key=str.lower)


class Nearby:
    """I .package dello stesso mod di uno script: quelli nella sua cartella (e sotto), quelli della cartella sopra, e
    quelli con lo stesso nome ovunque. Per uno script sciolto in Mods: solo i file sciolti e quelli con lo stesso nome.

    L'elenco dei package si scorre una volta sola, qualunque sia il numero degli script."""

    def __init__(self, folder: str, packages: Iterable[str]) -> None:
        self.top = self._norm(folder)
        self.direct: Dict[str, list] = {}           # cartella -> package che ci stanno
        self.below: Dict[str, list] = {}            # cartella (non Mods) -> package nelle sue sottocartelle
        self.named: Dict[str, list] = {}
        for path in packages:
            parent = os.path.dirname(self._norm(path))
            self.direct.setdefault(parent, []).append(path)
            self.named.setdefault(self._stem(path), []).append(path)
            up = os.path.dirname(parent)
            while len(up) > len(self.top):
                self.below.setdefault(up, []).append(path)
                up = os.path.dirname(up)
        self.stamps: Dict[str, str] = {}

    @staticmethod
    def _norm(path: str) -> str:
        return os.path.normcase(os.path.abspath(path))

    @staticmethod
    def _stem(path: str) -> str:
        return os.path.splitext(os.path.basename(path))[0].lower()

    def __call__(self, script: str) -> List[str]:
        here = os.path.dirname(self._norm(script))
        found = list(self.direct.get(here, ()))
        if here != self.top:
            found += self.below.get(here, ())
            above = os.path.dirname(here)
            if above != self.top:
                found += self.direct.get(above, ())
        found += self.named.get(self._stem(script), ())
        return sorted(set(found))

    def stamp(self, packages: Iterable[str], extra: Iterable[str] = ()) -> str:
        """Impronta dei file vicini (data e dimensione): se ne cambia uno, lo script si ricontrolla."""
        parts = []
        for path in list(packages) + list(extra):
            if path not in self.stamps:
                try:
                    st = os.stat(path)
                    self.stamps[path] = f'{path}|{int(st.st_mtime)}|{st.st_size}'
                except OSError:
                    self.stamps[path] = ''
            parts.append(self.stamps[path])
        return hashlib.sha1('\n'.join(parts).encode('utf-8')).hexdigest()[:16]


def _speaks(text: str, dest: str) -> bool:
    words = set(re.findall(r'[^\W\d_]+', text.lower()))
    return bool(words & set(_MARKERS.get(dest, '').split())) and not words & _ENGLISH


def scan_script(path: str, source: str, dest: str, packages: Iterable[str] = (), done: Optional[ScriptDone] = None,
                texts: Optional[dict] = None) -> 'ms.ScanResult':
    """Il risultato di uno script. `texts` è la memoria dei testi dei package già letti in questa scansione.

    Nota: "script:<da confermare>:<già nei file di testi>:<come è stato riconosciuto>"."""
    try:
        entries = read_script(path).entries
        left = (done or ScriptDone()).left(path)
    except Exception as exc:
        return ms.ScanResult(path, ms.ERROR, note=str(exc) or exc.__class__.__name__)
    if not entries:
        return ms.ScanResult(path, ms.NO_TEXT)

    texts = {} if texts is None else texts
    known = set()
    for package in packages:
        if package not in texts:
            try:
                texts[package] = {t for _sid, t in texts_of(package, source, dest) or ()}
            except Exception:
                texts[package] = set()
        known |= texts[package]

    alone = [e for e in entries if _norm(e.text) not in known]
    copies = len(entries) - len(alone)
    sure = [e.text for e in alone if e.status == 'sure']
    doubtful = len(alone) - len(sure)
    how = ''
    if left is not None:                      # copia scritta da Lingo: si sa quante frasi sono rimaste
        total, todo, how = max(len(sure), left), left, 'lingo'
    else:
        translated = sum(_speaks(t, dest) for t in sure)
        english = sum(bool(set(re.findall(r'[a-z]+', t.lower())) & _ENGLISH) for t in sure)
        total, todo = len(sure), len(sure) - translated
        if sure and translated * 2 > len(sure) and translated > 3 * english:
            todo, how = 0, 'language'

    if not todo:
        status = ms.COMPLETE if total or doubtful or copies else ms.NO_TEXT
    else:
        status = ms.NOT_TRANSLATED if todo == total else ms.INCOMPLETE
    return ms.ScanResult(path, status, total, total - todo, todo, source_used=source,
                         note=f'script:{doubtful}:{copies}:{how}')
