# -*- coding: utf-8 -*-

"""Aiuti per Ollama (il motore di traduzione locale e gratuito): scheda video, modelli consigliati,
modelli installati, scaricamento di un modello.

Parla solo con Ollama sul proprio PC (localhost). L'unico scaricamento e' quello del modello, che Ollama stesso
prende dal proprio sito, e parte solo dopo la conferma dell'utente (la chiede la finestra delle Opzioni).
"""

import json
import os
import shutil
import subprocess
import sys
from collections import namedtuple
from typing import Callable, List, Optional, Tuple

import requests
from singletons.messages import msg

BASE_URL = 'http://localhost:11434'
OPENAI_URL = BASE_URL + '/v1'
DOWNLOAD_PAGE = 'https://ollama.com/download'

# tag: nome per Ollama; size_gb: peso del download (circa); vram_gb: memoria video che serve per andare veloce
Model = namedtuple('Model', 'tag name size_gb vram_gb note')


def model_note(model: Model) -> str:
    """La nota nella lingua dell'interfaccia (elencate qui per esteso, così il controllo delle traduzioni le vede)."""
    notes = {
        'light, for small video cards or none': msg('light, for small video cards or none'),
        'light, good with languages': msg('light, good with languages'),
        'made for many languages, very good Italian': msg('made for many languages, very good Italian'),
        'balanced': msg('balanced'),
        'high quality': msg('high quality'),
        'high quality, few refusals': msg('high quality, few refusals'),
        'very good': msg('very good'),
        'the best, needs a large video card': msg('the best, needs a large video card'),
    }
    return notes.get(model.note, model.note)


# Modelli adatti a tradurre in italiano (multilingue). Dal piu' leggero al piu' pesante.
RECOMMENDED: List[Model] = [
    Model('qwen3:4b', 'Qwen3 4B', 2.6, 3.5, 'light, for small video cards or none'),
    Model('gemma3:4b', 'Gemma3 4B', 3.3, 4.0, 'light, good with languages'),
    Model('aya-expanse:8b', 'Aya Expanse 8B', 5.1, 6.0, 'made for many languages, very good Italian'),
    Model('qwen3:8b', 'Qwen3 8B', 5.2, 6.0, 'balanced'),
    Model('gemma3:12b', 'Gemma3 12B', 8.1, 9.5, 'high quality'),
    Model('mistral-nemo:12b', 'Mistral Nemo 12B', 7.1, 9.0, 'high quality, few refusals'),
    Model('qwen3:14b', 'Qwen3 14B', 9.3, 11.0, 'very good'),
    Model('aya-expanse:32b', 'Aya Expanse 32B', 20.0, 22.0, 'the best, needs a large video card'),
]


def _no_window() -> int:
    return getattr(subprocess, 'CREATE_NO_WINDOW', 0) if sys.platform == 'win32' else 0


def _run(command: List[str], timeout: float = 6.0) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                              creationflags=_no_window(), check=False)
        return done.stdout or ''
    except (OSError, subprocess.SubprocessError):
        return ''


def parse_nvidia_smi(text: str) -> Optional[Tuple[str, int]]:
    """Legge l'uscita di 'nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits'.
    Con piu' schede prende quella con piu' memoria. Restituisce (nome, MB) oppure None."""
    best = None
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(',')]
        if len(parts) < 2:
            continue
        try:
            mb = int(float(parts[-1]))
        except ValueError:
            continue
        name = ','.join(parts[:-1]).strip()
        if name and (best is None or mb > best[1]):
            best = (name, mb)
    return best


def gpu_info() -> Optional[Tuple[str, Optional[int]]]:
    """(nome scheda video, memoria in MB o None se non si sa), oppure None se non si trova niente."""
    smi = shutil.which('nvidia-smi')
    if not smi:
        for folder in (os.environ.get('SystemRoot', r'C:\Windows') + r'\System32',
                       os.environ.get('ProgramFiles', r'C:\Program Files') + r'\NVIDIA Corporation\NVSMI'):
            candidate = os.path.join(folder, 'nvidia-smi.exe')
            if os.path.isfile(candidate):
                smi = candidate
                break
    if smi:
        found = parse_nvidia_smi(_run([smi, '--query-gpu=name,memory.total', '--format=csv,noheader,nounits']))
        if found:
            return found
    if sys.platform == 'win32':
        text = _run([winpaths.powershell(), '-NoProfile', '-Command',
                     '(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join "|"'])
        names = [n.strip() for n in text.strip().split('|') if n.strip()]
        names = [n for n in names if 'basic' not in n.lower() and 'virtual' not in n.lower()]
        if names:
            return names[0], None            # la memoria di schede non NVIDIA non e' affidabile da qui
    return None


def vram_gb(info) -> Optional[float]:
    if not info or not info[1]:
        return None
    return info[1] / 1024.0


def fits(model: Model, vram: Optional[float]) -> bool:
    """True se il modello sta nella memoria video (se la memoria non si sa, si considerano solo i leggeri)."""
    if vram is None:
        return model.vram_gb <= 4.5
    return model.vram_gb <= vram + 0.25


def best_model(vram: Optional[float]) -> Model:
    """Il modello migliore che sta nella memoria video, preferendo quelli pensati per molte lingue."""
    candidates = [m for m in RECOMMENDED if fits(m, vram)] or [RECOMMENDED[0]]
    top = max(candidates, key=lambda m: m.vram_gb)
    preferred = [m for m in candidates if m.tag.startswith('aya-expanse') and m.vram_gb >= top.vram_gb - 4.0]
    return preferred[-1] if preferred else top


def model_by_tag(tag: str) -> Optional[Model]:
    for m in RECOMMENDED:
        if m.tag == tag:
            return m
    return None


def find_exe() -> Optional[str]:
    """Percorso di ollama.exe se e' installato, altrimenti None."""
    found = shutil.which('ollama')
    # su Windows which() cerca anche nella cartella di lavoro: un file messo li' non deve contare
    if found and os.path.dirname(os.path.abspath(found)) != os.getcwd():
        return found
    local = os.environ.get('LOCALAPPDATA', '')
    for candidate in (os.path.join(local, 'Programs', 'Ollama', 'ollama.exe'),
                      os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), 'Ollama', 'ollama.exe')):
        if os.path.isfile(candidate):
            return candidate
    return None


def _session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False                 # e' il PC stesso: mai passare da un proxy
    return s


def installed_models(base_url: str = BASE_URL, timeout: float = 2.0) -> Optional[List[str]]:
    """Nomi dei modelli gia' scaricati, oppure None se Ollama non risponde."""
    try:
        r = _session().get(base_url + '/api/tags', timeout=timeout)
        r.raise_for_status()
        return [m.get('name', '') for m in r.json().get('models', []) if m.get('name')]
    except (requests.RequestException, ValueError):
        return None


def is_installed(tag: str, names: Optional[List[str]]) -> bool:
    """Ollama chiama 'nome:latest' i modelli senza etichetta: i due nomi vanno considerati uguali."""
    if not names:
        return False
    wanted = tag if ':' in tag else tag + ':latest'
    return any((n if ':' in n else n + ':latest') == wanted for n in names)


def start_server(exe: Optional[str] = None) -> bool:
    """Avvia 'ollama serve' in secondo piano (senza finestra). True se il comando e' partito."""
    exe = exe or find_exe()
    if not exe:
        return False
    try:
        # La cartella di lavoro e' quella di Ollama, MAI quella del programma: Ollama resta acceso a lungo e, dalla
        # nostra cartella, terrebbe occupati i file (non si potrebbe piu' aggiornare o ricostruire il programma).
        # console nascosta, senza DETACHED_PROCESS: altrimenti i programmi che Ollama avvia aprono finestre
        subprocess.Popen([exe, 'serve'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, cwd=os.path.dirname(exe) or None,
                         creationflags=_no_window())
        return True
    except OSError:
        return False


def parse_pull_line(line: str) -> Tuple[str, Optional[float], Optional[str]]:
    """Una riga dello scaricamento -> (stato, percentuale 0-100 oppure None, errore oppure None)."""
    try:
        data = json.loads(line)
    except ValueError:
        return '', None, None
    if data.get('error'):
        return '', None, str(data['error'])
    status = str(data.get('status', ''))
    total, done = data.get('total'), data.get('completed')
    percent = (100.0 * done / total) if total and done is not None else None
    return status, percent, None


def pull_model(tag: str, on_progress: Callable[[str, Optional[float]], None],
               should_stop: Callable[[], bool] = lambda: False, base_url: str = BASE_URL) -> Tuple[bool, str]:
    """Scarica un modello con Ollama. Restituisce (riuscito, messaggio)."""
    try:
        with _session().post(base_url + '/api/pull', json={'model': tag, 'stream': True}, stream=True,
                             timeout=(5, 120)) as r:
            if r.status_code != 200:
                return False, msg('Ollama answered with error {}.', r.status_code)
            for raw in r.iter_lines(decode_unicode=True):
                if should_stop():
                    return False, msg('Download stopped.')
                if not raw:
                    continue
                status, percent, error = parse_pull_line(raw)
                if error:
                    return False, error
                on_progress(status, percent)
                if status == 'success':
                    return True, msg('Model downloaded.')
        return False, msg('The download stopped before the end.')
    except requests.RequestException as e:
        return False, msg('Ollama does not answer: {}', e)


# ---------------------------------------------------------------------------------------------------------------
# Aggiornamenti e installazione
# ---------------------------------------------------------------------------------------------------------------

import hashlib
import tempfile
from utils import winpaths

RELEASE_API = 'https://api.github.com/repos/ollama/ollama/releases/latest'
RELEASE_DOWNLOAD_PREFIX = 'https://github.com/ollama/ollama/releases/download/'
REGISTRY = 'https://registry.ollama.ai'
SIGNER_NAME = 'ollama'                      # nome che deve comparire nel certificato dell'installer


def _external_session() -> requests.Session:
    """Sessione per i siti esterni (GitHub, registro Ollama): rispetta il proxy scelto nelle Opzioni."""
    from engines.network import make_session
    try:
        return make_session()
    except Exception:
        return requests.Session()


def local_version(base_url: str = BASE_URL, timeout: float = 2.0) -> Optional[str]:
    try:
        r = _session().get(base_url + '/api/version', timeout=timeout)
        r.raise_for_status()
        return str(r.json().get('version', '')) or None
    except (requests.RequestException, ValueError):
        return None


def version_tuple(text: str) -> Tuple[int, ...]:
    parts = []
    for piece in (text or '').lstrip('vV').split('.'):
        digits = ''.join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def is_newer(latest: str, current: str) -> bool:
    return version_tuple(latest) > version_tuple(current)


Release = namedtuple('Release', 'version url size sha256')


def latest_release(timeout: float = 10.0) -> Optional[Release]:
    """Ultima versione di Ollama pubblicata su GitHub, con l'installer per Windows."""
    try:
        r = _external_session().get(RELEASE_API, timeout=timeout, headers={'Accept': 'application/vnd.github+json'})
        r.raise_for_status()
        data = r.json()
        for asset in data.get('assets', []):
            if asset.get('name') == 'OllamaSetup.exe':
                url = asset.get('browser_download_url', '')
                if not url.startswith(RELEASE_DOWNLOAD_PREFIX):
                    return None                                  # solo dal repository ufficiale di Ollama
                digest = str(asset.get('digest') or '')
                sha = digest.split(':', 1)[1].lower() if digest.startswith('sha256:') else ''
                return Release(str(data.get('tag_name', '')).lstrip('vV'), url, int(asset.get('size') or 0), sha)
    except (requests.RequestException, ValueError):
        pass
    return None


def installed_digests(base_url: str = BASE_URL, timeout: float = 2.0) -> Optional[dict]:
    """{nome del modello: impronta} dei modelli gia' scaricati, oppure None se Ollama non risponde."""
    try:
        r = _session().get(base_url + '/api/tags', timeout=timeout)
        r.raise_for_status()
        return {m.get('name', ''): str(m.get('digest', '')) for m in r.json().get('models', []) if m.get('name')}
    except (requests.RequestException, ValueError):
        return None


def split_tag(tag: str) -> Tuple[str, str]:
    """'aya-expanse:8b' -> ('library/aya-expanse', '8b'); 'utente/modello' resta com'e'."""
    name, _, ref = tag.partition(':')
    if '/' not in name:
        name = 'library/' + name
    return name, ref or 'latest'


def remote_digest(tag: str, timeout: float = 10.0) -> Optional[str]:
    """Impronta della versione piu' recente del modello nel registro di Ollama (senza scaricarlo)."""
    name, ref = split_tag(tag)
    try:
        r = _external_session().get(f'{REGISTRY}/v2/{name}/manifests/{ref}', timeout=timeout,
                                    headers={'Accept': 'application/vnd.docker.distribution.manifest.v2+json'})
        if r.status_code != 200:
            return None
        return hashlib.sha256(r.content).hexdigest()
    except requests.RequestException:
        return None


UP_TO_DATE, UPDATE_AVAILABLE, UNKNOWN = 'ok', 'update', 'unknown'


def model_status(local: str, remote: Optional[str]) -> str:
    if not remote or not local:
        return UNKNOWN
    return UP_TO_DATE if local.lower() == remote.lower() else UPDATE_AVAILABLE


def check_updates(base_url: str = BASE_URL) -> dict:
    """Controlla Ollama e i modelli installati. Non scarica nulla.
    Restituisce {'version': str|None, 'latest': Release|None, 'models': {tag: stato}}."""
    out = {'version': local_version(base_url), 'latest': latest_release(), 'models': {}}
    digests = installed_digests(base_url) or {}
    for tag, digest in digests.items():
        out['models'][tag] = model_status(digest, remote_digest(tag))
    return out


def installer_signature(path: str) -> Tuple[str, str]:
    """(stato, firmatario) della firma digitale di un file, letta da Windows. ('', '') se non si riesce a leggere."""
    if sys.platform != 'win32':
        return '', ''
    escaped = path.replace("'", "''")
    text = _run([winpaths.powershell(), '-NoProfile', '-Command',
                 f"$s = Get-AuthenticodeSignature -LiteralPath '{escaped}'; "
                 "$s.Status.ToString() + '|' + $(if ($s.SignerCertificate) { $s.SignerCertificate.Subject } else { '' })"],
                timeout=30.0)
    status, _, subject = text.strip().partition('|')
    return status.strip(), subject.strip()


def signature_ok(path: str) -> bool:
    """Firma valida e intestata a Ollama."""
    status, subject = installer_signature(path)
    return status == 'Valid' and SIGNER_NAME in subject.lower()


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def download_installer(release: Release, on_progress: Callable[[float], None],
                       should_stop: Callable[[], bool] = lambda: False) -> Tuple[Optional[str], str]:
    """Scarica l'installer in una cartella temporanea e lo controlla (impronta e firma digitale).
    Restituisce (percorso, messaggio); percorso None se qualcosa non va (il file viene cancellato)."""
    folder = tempfile.mkdtemp(prefix='ollama_setup_')
    path = os.path.join(folder, 'OllamaSetup.exe')
    try:
        with _external_session().get(release.url, stream=True, timeout=(10, 60)) as r:
            r.raise_for_status()
            total = int(r.headers.get('Content-Length') or release.size or 0)
            done = 0
            with open(path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=256 * 1024):
                    if should_stop():
                        raise InterruptedError(msg('Download stopped.'))
                    f.write(chunk)
                    done += len(chunk)
                    on_progress(100.0 * done / total if total else -1.0)
        if release.sha256 and file_sha256(path) != release.sha256:
            raise ValueError(msg('The downloaded file does not match the fingerprint published by Ollama: it will not be installed.'))
        if not signature_ok(path):
            raise ValueError(msg('The downloaded file has no valid Ollama digital signature: it will not be installed.'))
        return path, 'ok'
    except InterruptedError as e:
        message = str(e)
    except (requests.RequestException, OSError, ValueError) as e:
        message = str(e)
    shutil.rmtree(folder, ignore_errors=True)
    return None, message


def run_installer(path: str, timeout: float = 900.0) -> Tuple[bool, str]:
    """Esegue l'installer di Ollama senza finestre (si installa nel profilo dell'utente) e aspetta che finisca."""
    try:
        # cwd = cartella dell'utente: l'installer avvia Ollama a fine lavoro e questo erediterebbe la nostra cartella
        # (o quella temporanea, che poi si cancella) tenendola occupata
        done = subprocess.run([path, '/VERYSILENT', '/NORESTART', '/SUPPRESSMSGBOXES'], timeout=timeout,
                              cwd=os.path.expanduser('~'), creationflags=_no_window(), check=False)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return done.returncode == 0, msg('code {}', done.returncode)


def wait_for_server(seconds: float = 40.0, base_url: str = BASE_URL) -> bool:
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if installed_models(base_url, timeout=1.0) is not None:
            return True
        time.sleep(1.0)
    return False


def cleanup_installer(path: Optional[str]) -> None:
    if path:
        shutil.rmtree(os.path.dirname(path), ignore_errors=True)
