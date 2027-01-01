# -*- coding: utf-8 -*-
"""Aggiornamento automatico dalle Release del progetto su GitHub.

Regole di sicurezza:
- si guarda SOLO il repository del progetto (utils.constants.PROJECT_REPO) e si scarica SOLO da
  https://github.com/<repo>/releases/download/...;
- il file scaricato deve avere l'impronta SHA-256 pubblicata da GitHub per quel file, altrimenti non si usa;
- deve anche avere la firma del proprietario (file .sig, vedi engines/signing.py): senza firma giusta non si usa;
- prima di toccare qualcosa si estrae in una cartella temporanea e si controlla il contenuto (niente percorsi fuori
  cartella, deve esserci il programma completo);
- i dati dell'utente (impostazioni, glossario, dizionari, registri) non si toccano mai;
- chiede sempre conferma all'utente (vedi windows/update_glue.py): qui non si installa nulla da soli.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import requests

from engines import signing
from utils.constants import APP_EXE_NAME, APP_VERSION, PROJECT_REPO
from utils import winpaths

RELEASE_API = f'https://api.github.com/repos/{PROJECT_REPO}/releases/latest'
DOWNLOAD_PREFIX = f'https://github.com/{PROJECT_REPO}/releases/download/'
RELEASES_PAGE = f'https://github.com/{PROJECT_REPO}/releases'
ASSET_RE = re.compile(r'^Lingo-.*windows.*\.zip$', re.IGNORECASE)
EXE_NAME = APP_EXE_NAME + '.exe'

MAX_FILES = 20000
MAX_UNPACKED = 2 * 1024 ** 3

# Quello che e' dell'utente: l'aggiornamento non lo sostituisce e non lo cancella mai.
USER_DIRS = ('dictionary', 'stanze', 'assistenti', 'logs', 'backup_import', 'recupero')
USER_FILES = ('config.xml', 'scan_marks.json', 'scan_cache.json', 'scan_last.json', 'script_done.json', 'update_release.json', 'backup_dir.txt', 'glossario_utente.yaml', 'glossario_comunita.yaml',
              'scelte_traduzioni.yaml', 'regole_it.yaml', 'regole.yaml', 'regole_aggiunte.yaml')     # le regole proprie non si sovrascrivono mai

CURRENT, NEWER, ERROR, NO_FILE = 'current', 'newer', 'error', 'nofile'


@dataclass
class Release:
    version: str
    tag: str
    notes: str
    url: str
    name: str
    size: int
    sha256: str
    page: str = RELEASES_PAGE
    sig_url: str = ''


@dataclass
class CheckResult:
    status: str
    release: Optional[Release] = None
    message: str = ''


# --- versioni ---------------------------------------------------------------------------------------------------------

def parse_version(text: str) -> Optional[Tuple[int, ...]]:
    """'v1.8.0' -> (1, 8, 0); None se non e' un numero di versione."""
    m = re.match(r'^\s*[vV]?(\d+(?:\.\d+)*)', text or '')
    return tuple(int(p) for p in m.group(1).split('.')) if m else None


def is_newer(latest: str, current: str = APP_VERSION) -> bool:
    a, b = parse_version(latest), parse_version(current)
    if not a or not b:
        return False
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


# --- controllo --------------------------------------------------------------------------------------------------------

def _session() -> requests.Session:
    from engines.network import make_session           # rispetta il proxy scelto nelle Opzioni
    try:
        s = make_session()
    except Exception:
        s = requests.Session()
    s.headers['User-Agent'] = f'Lingo-Sims4Translator/{APP_VERSION}'
    return s


def release_from_json(data: dict) -> Optional[Release]:
    """La Release con il file da scaricare, oppure None se non e' valida o non ha il file giusto."""
    if not isinstance(data, dict) or data.get('draft') or data.get('prerelease'):
        return None
    tag = str(data.get('tag_name', ''))
    if not parse_version(tag):
        return None
    signatures = {str(a.get('name', '')): str(a.get('browser_download_url', '')) for a in data.get('assets') or []}
    for asset in data.get('assets') or []:
        name = str(asset.get('name', ''))
        url = str(asset.get('browser_download_url', ''))
        if ASSET_RE.match(name) and url.startswith(DOWNLOAD_PREFIX):             # solo dal repository del progetto
            digest = str(asset.get('digest') or '')
            sha = digest.split(':', 1)[1].lower() if digest.lower().startswith('sha256:') else ''
            return Release('.'.join(str(p) for p in parse_version(tag)), tag, str(data.get('body') or ''), url, name,
                           int(asset.get('size') or 0), sha, str(data.get('html_url') or RELEASES_PAGE),
                           signatures.get(name + '.sig', ''))
    return None


def check(timeout: float = 10.0, current: str = APP_VERSION, session: Optional[requests.Session] = None) -> CheckResult:
    """Chiede a GitHub l'ultima versione. Non scarica nulla e non solleva errori di rete."""
    try:
        r = (session or _session()).get(RELEASE_API, timeout=timeout, headers={'Accept': 'application/vnd.github+json'})
        if r.status_code == 404:
            return CheckResult(ERROR, message='not found')          # nessuna release (o repository ancora privato)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        return CheckResult(ERROR, message=str(e))
    tag = str(data.get('tag_name', '')) if isinstance(data, dict) else ''
    if not parse_version(tag):
        return CheckResult(ERROR, message='no version')
    if not is_newer(tag, current):
        return CheckResult(CURRENT, message=tag)
    release = release_from_json(data)
    if release is None:
        return CheckResult(NO_FILE, message=tag)
    return CheckResult(NEWER, release)


# --- download e controllo del contenuto -------------------------------------------------------------------------------

def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def download(release: Release, on_progress: Callable[[float], None] = lambda p: None,
             should_stop: Callable[[], bool] = lambda: False,
             session: Optional[requests.Session] = None) -> Tuple[Optional[str], str]:
    """Scarica lo zip in una cartella temporanea e ne controlla l'impronta. (percorso, messaggio): percorso None se
    qualcosa non va (e il file viene cancellato)."""
    if not release.url.startswith(DOWNLOAD_PREFIX):
        return None, 'address not allowed'
    if not release.sha256:
        return None, 'no checksum published'                       # senza impronta non si installa nulla
    if not signing.public_key():
        return None, 'this copy has no signing key'
    if not release.sig_url.startswith(DOWNLOAD_PREFIX):
        return None, 'no signature published'
    folder = tempfile.mkdtemp(prefix='lingo_update_')
    path = os.path.join(folder, release.name)
    try:
        with (session or _session()).get(release.url, stream=True, timeout=(10, 60)) as r:
            r.raise_for_status()
            total = int(r.headers.get('Content-Length') or release.size or 0)
            done = 0
            with open(path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=256 * 1024):
                    if should_stop():
                        raise InterruptedError('stopped')
                    f.write(chunk)
                    done += len(chunk)
                    on_progress(100.0 * done / total if total else -1.0)
        if file_sha256(path) != release.sha256:
            raise ValueError('checksum mismatch')
        with (session or _session()).get(release.sig_url, stream=True, timeout=(10, 30)) as r:
            r.raise_for_status()
            signature = next(r.iter_content(chunk_size=1024), b'')        # la firma e' di 90 byte: non si legge altro
        if not signing.verify(release.version, release.sha256, signature.decode('ascii', 'replace')):
            raise ValueError('bad signature')
        return path, 'ok'
    except InterruptedError as e:
        message = str(e)
    except (requests.RequestException, OSError, ValueError) as e:
        message = str(e)
    shutil.rmtree(folder, ignore_errors=True)
    return None, message


def _inside(base: str, target: str) -> bool:
    base, target = os.path.abspath(base), os.path.abspath(target)
    return target == base or target.startswith(base + os.sep)


def stage(zip_path: str) -> Tuple[Optional[str], str]:
    """Estrae lo zip accanto a se' e controlla che contenga il programma completo. (cartella del programma, messaggio)."""
    target = os.path.join(os.path.dirname(zip_path), 'new')
    try:
        with zipfile.ZipFile(zip_path) as z:
            members = z.infolist()
            if len(members) > MAX_FILES or sum(m.file_size for m in members) > MAX_UNPACKED:
                return None, 'archive too big'
            for m in members:
                name = m.filename
                if name.startswith(('/', '\\')) or re.match(r'^[A-Za-z]:', name) or not _inside(target, os.path.join(target, name)):
                    return None, f'unsafe path: {name}'
            z.extractall(target)
    except (zipfile.BadZipFile, OSError) as e:
        shutil.rmtree(target, ignore_errors=True)
        return None, str(e)
    root = target
    entries = os.listdir(target)
    if EXE_NAME not in entries and len(entries) == 1 and os.path.isdir(os.path.join(target, entries[0])):
        root = os.path.join(target, entries[0])                    # tutto dentro una cartella
    missing = [p for p in (EXE_NAME, '_internal', os.path.join('prefs', 'interface', 'english.xml'))
               if not os.path.exists(os.path.join(root, p))]
    if missing:
        shutil.rmtree(target, ignore_errors=True)
        return None, 'incomplete package: ' + ', '.join(missing)
    return root, 'ok'


# --- applicazione -----------------------------------------------------------------------------------------------------

def can_apply() -> bool:
    """Si puo' sostituire il programma solo se e' l'eseguibile (da codice sorgente si aggiorna con git)."""
    return bool(getattr(sys, 'frozen', False)) and sys.platform == 'win32' and bool(signing.public_key())


def app_dir() -> str:
    return os.path.dirname(os.path.abspath(sys.executable))


def apply_script(app: str, new: str, pid: int, restart: bool = True, log: Optional[str] = None,
                 cleanup: Optional[str] = None, wait_seconds: int = 120) -> str:
    """Testo dello script (.cmd) che, quando il programma e' chiuso, sostituisce i file e lo riavvia.

    Va in una cartella temporanea e parte con la cartella di lavoro FUORI dal programma. Passi:
    1) aspetta che il programma si chiuda (al massimo wait_seconds, poi rinuncia senza toccare nulla);
    2) copia di sicurezza delle traduzioni dell'interfaccia (prefs\\interface.bak);
    3) mette da parte l'eseguibile e _internal come .old, copia i nuovi file lasciando stare i dati dell'utente;
    4) se qualcosa va storto rimette tutto com'era; se va bene toglie i .old e riavvia."""
    log = log or os.path.join(app, 'logs', 'update.log')
    xd = ' '.join(f'"{d}"' for d in ('_internal',) + USER_DIRS)
    xf = ' '.join(f'"{f}"' for f in USER_FILES)
    exe = EXE_NAME
    lines = [
        '@echo off',
        'chcp 65001 >nul',
        'setlocal',
        f'set "APP={app}"',
        f'set "NEW={new}"',
        f'set "LOG={log}"',
        'if not exist "%APP%\\logs" mkdir "%APP%\\logs"',
        'echo [%date% %time%] Aggiornamento: attendo la chiusura del programma >> "%LOG%"',
        'set /a N=0',
        ':wait',
        f'"%SystemRoot%\\System32\\tasklist.exe" /FI "PID eq {pid}" 2>nul | "%SystemRoot%\\System32\\find.exe" "{pid}" >nul',
        'if errorlevel 1 goto closed',
        'set /a N+=1',
        f'if %N% GTR {wait_seconds} goto timeout',
        '"%SystemRoot%\\System32\\ping.exe" -n 2 127.0.0.1 >nul',
        'goto wait',
        ':closed',
        'echo [%date% %time%] Programma chiuso: sostituisco i file >> "%LOG%"',
        # copia di sicurezza delle traduzioni (potrebbero contenere modifiche non ancora inviate al progetto)
        'if exist "%APP%\\prefs\\interface" robocopy "%APP%\\prefs\\interface" "%APP%\\prefs\\interface.bak" /E /NFL /NDL /NJH /NJS /NP >nul',
        # pulizia di un tentativo precedente interrotto
        'if exist "%APP%\\_internal.old" rd /s /q "%APP%\\_internal.old"',
        f'if exist "%APP%\\{exe}.old" del /f /q "%APP%\\{exe}.old"',
        # mette da parte il vecchio
        'ren "%APP%\\_internal" "_internal.old"',
        'if errorlevel 1 goto untouched',
        f'ren "%APP%\\{exe}" "{exe}.old"',
        'if errorlevel 1 goto rollback',
        # copia il nuovo
        'robocopy "%NEW%\\_internal" "%APP%\\_internal" /E /R:5 /W:2 /NFL /NDL /NJH /NJS /NP >nul',
        'if errorlevel 8 goto rollback',
        f'robocopy "%NEW%" "%APP%" /E /R:5 /W:2 /XD {xd} /XF {xf} /NFL /NDL /NJH /NJS /NP >nul',
        'if errorlevel 8 goto rollback',
        f'if not exist "%APP%\\{exe}" goto rollback',
        'rd /s /q "%APP%\\_internal.old"',
        f'del /f /q "%APP%\\{exe}.old"',
        'echo [%date% %time%] Aggiornamento riuscito >> "%LOG%"',
        'goto finish',
        ':rollback',
        'echo [%date% %time%] ERRORE: rimetto la versione precedente >> "%LOG%"',
        'if exist "%APP%\\_internal" rd /s /q "%APP%\\_internal"',
        f'if exist "%APP%\\{exe}.old" (if exist "%APP%\\{exe}" del /f /q "%APP%\\{exe}")',
        'if exist "%APP%\\_internal.old" ren "%APP%\\_internal.old" "_internal"',
        f'if exist "%APP%\\{exe}.old" ren "%APP%\\{exe}.old" "{exe}"',
        'goto finish',
        ':untouched',
        "echo [%date% %time%] Non sono riuscito a sostituire i file: non e' cambiato niente >> \"%LOG%\"",
        'goto finish',
        ':timeout',
        "echo [%date% %time%] Il programma non si e' chiuso: aggiornamento annullato >> \"%LOG%\"",
        ':finish',
    ]
    if cleanup:
        lines.append(f'rd /s /q "{cleanup}" 2>nul')
    if restart:
        lines.append(f'start "" "%APP%\\{exe}"')
    lines.append('endlocal')
    return '\r\n'.join(lines) + '\r\n'


def temp_folder(path: str) -> str:
    """La cartella temporanea di lavoro (lingo_update_...) a cui appartiene il percorso."""
    p = os.path.abspath(path)
    while p and not os.path.basename(p).startswith('lingo_update_'):
        parent = os.path.dirname(p)
        if parent == p:
            return os.path.abspath(path)
        p = parent
    return p


def launch(app: str, new: str, cleanup: Optional[str] = None) -> str:
    """Scrive lo script e lo fa partire in background; poi il programma deve chiudersi. Restituisce il percorso dello script."""
    folder = tempfile.mkdtemp(prefix='lingo_apply_')
    script = os.path.join(folder, 'apply_update.cmd')
    with open(script, 'w', encoding='utf-8', newline='') as f:
        f.write(apply_script(app, new, os.getpid(), cleanup=cleanup or temp_folder(new)))
    # console nascosta (che i comandi dello script ereditano). NON aggiungere DETACHED_PROCESS: senza console ogni
    # comando apre una finestra sua, "tasklist | find" si spezza e l'attesa non finisce mai
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    subprocess.Popen([winpaths.system32('cmd'), '/c', script], cwd=folder, creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return script
