# -*- coding: utf-8 -*-
"""Crea il file da pubblicare nelle Release di GitHub: release/Lingo-<versione>-windows.zip (+ impronta SHA-256).

Uso:  .venv\\Scripts\\python tools\\make_release.py [cartella del programma, di solito dist\\Lingo]

Nello zip NON entrano i dati dell'utente (impostazioni, dizionari, registri, glossario personale, scansioni)
né le nostre regole di traduzione (regole_it.yaml).
Il programma si aggiorna scaricando questo file (vedi engines/updater.py): il nome deve restare Lingo-*-windows.zip.
"""

import hashlib
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
START = os.getcwd()
os.chdir(ROOT)          # il programma cerca prefs/ rispetto alla cartella di lavoro

from engines import updater                      # noqa: E402
from utils.constants import APP_EXE_NAME, APP_VERSION   # noqa: E402

EXCLUDED_DIRS = {'dictionary', 'stanze', 'assistenti', 'logs', 'backup_import', 'recupero', 'chat', '__pycache__'}
EXCLUDED_FILES = {'config.xml', 'config.xml.tmp', 'scan_marks.json', 'scan_cache.json', 'scan_last.json', 'script_done.json', 'update_release.json', 'backup_dir.txt', 'backup_folder.txt', 'glossario_utente.yaml', 'glossario_comunita.yaml',
                  'scelte_traduzioni.yaml', 'selftest_out.txt', 'selftest.txt',
                  'regole_it.yaml', 'regole.yaml', 'regole_aggiunte.yaml'}          # le regole di traduzione sono nostre: ognuno si fa le sue
EXCLUDED_TOP = {os.path.join('prefs', 'interface.bak')}


def included(rel: str) -> bool:
    parts = rel.split(os.sep)
    if any(p in EXCLUDED_DIRS for p in parts[:-1]) or parts[-1] in EXCLUDED_FILES or parts[-1].endswith('.old'):
        return False
    return not any(rel.startswith(top + os.sep) for top in EXCLUDED_TOP)


def make_zip(src: str, out: str) -> str:
    """Crea lo zip e restituisce la sua impronta SHA-256."""
    if not os.path.exists(os.path.join(src, APP_EXE_NAME + '.exe')):
        raise SystemExit(f'In {src} manca {APP_EXE_NAME}.exe: costruisci prima il programma (build.ps1).')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for folder, dirs, files in os.walk(src):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(folder, name)
                rel = os.path.relpath(full, src)
                if included(rel):
                    z.write(full, rel.replace(os.sep, '/'))
    return updater.file_sha256(out)


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = os.path.abspath(os.path.join(START, sys.argv[1])) if len(sys.argv) > 1 else os.path.join(root, 'dist', APP_EXE_NAME)
    out = os.path.join(root, 'release', f'{APP_EXE_NAME}-{APP_VERSION}-windows.zip')
    digest = make_zip(src, out)
    folder, msg = updater.stage(out)               # prova di fiducia: lo zip deve passare gli stessi controlli del programma
    if not folder:
        raise SystemExit(f'Lo zip non supera i controlli del programma: {msg}')
    import shutil
    shutil.rmtree(os.path.join(os.path.dirname(out), 'new'), ignore_errors=True)       # cartella di prova creata da stage()
    print(f'Creato: {out}')
    print(f'Dimensione: {os.path.getsize(out) / 1024 / 1024:.1f} MB')
    print(f'SHA-256: {digest}')
    print('Ora firmalo:  .venv\\Scripts\\python tools\\signing.py firma')
    print('Nella Release carica lo zip e il file .sig: senza firma il programma non lo installa.')


if __name__ == '__main__':
    main()
