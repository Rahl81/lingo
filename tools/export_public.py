# -*- coding: utf-8 -*-
"""Crea la copia PULITA del codice per il repository pubblico: senza regole e glossario nostri, dizionari, note interne.

Uso:  .venv\\Scripts\\python tools\\export_public.py <cartella di destinazione>

La destinazione deve essere vuota (o non esistere), oppure essere una copia creata in precedenza da questo comando:
in quel caso viene rifatta lasciando la cartella .git.
"""

import fnmatch
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = '.copia_pubblica'
# restano solo nella nostra versione
PRIVATE = ('regole_it.yaml', 'regole.yaml', 'regole_aggiunte.yaml', 'stanze/*', 'assistenti/*', 'recupero/*', 'CLAUDE.md', 'PIANO_*.md', 'glossario_utente.yaml', 'glossario_comunita.yaml', 'scelte_traduzioni.yaml', '*.dct', '*.pem',
           'prefs/config.xml*', 'prefs/scan_*.json', 'prefs/script_done.json', 'prefs/update_release.json', 'prefs/backup_dir.txt', 'backup_folder.txt', 'docs/*',
           'tools/passa_lingo.ps1')


def is_private(rel: str) -> bool:
    name = rel.rsplit('/', 1)[-1]
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(name, p) for p in PRIVATE)


def personal_traces(folder: Path) -> list:
    """File che contengono il nome utente di questo PC: non devono uscire."""
    user = Path.home().name.lower()
    found = []
    for path in folder.rglob('*'):
        if path.is_file() and '.git' not in path.parts and len(user) >= 4:
            if user in path.read_bytes().decode('utf-8', 'ignore').lower():
                found.append(str(path.relative_to(folder)))
    return found


def export(target: Path) -> int:
    target = target.resolve()
    if target == ROOT or ROOT in target.parents:
        raise SystemExit('La destinazione deve stare fuori dalla cartella del progetto.')
    if target.exists() and any(target.iterdir()):
        if not (target / MARKER).is_file():
            raise SystemExit(f'{target} non è vuota e non è una copia creata da questo comando: non tocco niente.')
        for child in target.iterdir():
            if child.name != '.git':
                shutil.rmtree(child) if child.is_dir() else child.unlink()
    target.mkdir(parents=True, exist_ok=True)

    listed = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout.decode('utf-8')
    count = 0
    for rel in filter(None, listed.split('\0')):
        if is_private(rel):
            continue
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target / rel)
        count += 1
    (target / MARKER).write_text('Copia creata da tools/export_public.py\n', encoding='utf-8')

    traces = personal_traces(target)
    if traces:
        raise SystemExit('ATTENZIONE, dati personali in: ' + ', '.join(traces))
    return count


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(f'Copiati {export(Path(sys.argv[1]))} file.')
