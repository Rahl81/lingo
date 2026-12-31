# -*- coding: utf-8 -*-

"""Crea il file di installazione (release/Lingo-<versione>-setup.exe) dalla cartella compilata del programma.

Passano solo i file che andrebbero anche nello zip pubblico: mai dizionari, regole, glossario o impostazioni nostre.
Uso: python tools/make_installer.py [cartella del programma compilato]     Serve Inno Setup 6.
"""

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))

from make_release import included                  # noqa: E402
from utils.constants import APP_VERSION            # noqa: E402

DOCS = ('LICENSE', 'README.md', 'GUIDA.md', 'GUIDE.md', 'NEWS.md', 'NOVITA.md', 'PRIVACY.md', 'regole_modello.yaml')


def compiler() -> str:
    for base in (os.environ.get('LOCALAPPDATA', '') + r'\Programs', os.environ.get('ProgramFiles(x86)', ''),
                 os.environ.get('ProgramFiles', '')):
        path = os.path.join(base, 'Inno Setup 6', 'ISCC.exe')
        if os.path.isfile(path):
            return path
    raise SystemExit('Inno Setup 6 non trovato.')


def stage(source: str, target: str) -> None:
    for folder, _dirs, files in os.walk(source):
        for name in files:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, source)
            if included(rel):
                os.makedirs(os.path.dirname(os.path.join(target, rel)) or target, exist_ok=True)
                shutil.copy2(path, os.path.join(target, rel))
    for name in DOCS:
        shutil.copy2(os.path.join(ROOT, name), os.path.join(target, name))
    shutil.copytree(os.path.join(ROOT, 'fonts'), os.path.join(target, 'fonts'), dirs_exist_ok=True)     # i caratteri del programma


def main() -> None:
    source = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'dist', 'Lingo')
    if not os.path.isfile(os.path.join(source, 'Lingo.exe')):
        raise SystemExit(f'Programma non trovato in {source}')
    output = os.path.join(ROOT, 'release')
    with tempfile.TemporaryDirectory() as folder:
        stage(source, folder)
        subprocess.run([compiler(), f'/DVersion={APP_VERSION}', f'/DSource={folder}', f'/DOutput={output}',
                        os.path.join(ROOT, 'installer', 'Lingo.iss')], check=True)


if __name__ == '__main__':
    main()
