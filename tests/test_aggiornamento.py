# -*- coding: utf-8 -*-
"""Aggiornamento automatico: versioni, release di GitHub, scarico verificato, estrazione sicura, script di sostituzione."""

import base64
import hashlib
import io
import os
import subprocess
import sys
import zipfile

import pytest
import requests

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from engines import signing, update_key, updater
from tools import signing as signing_tool
from utils.constants import PROJECT_REPO

URL = f'https://github.com/{PROJECT_REPO}/releases/download/v9.0.0/Lingo-9.0.0-windows.zip'


def release_json(**over):
    data = {'tag_name': 'v9.0.0', 'draft': False, 'prerelease': False, 'body': 'Novita',
            'html_url': f'https://github.com/{PROJECT_REPO}/releases/tag/v9.0.0',
            'assets': [{'name': 'Lingo-9.0.0-windows.zip', 'browser_download_url': URL, 'size': 10,
                        'digest': 'sha256:' + 'AB' * 32}]}
    data.update(over)
    return data


# --- versioni ---------------------------------------------------------------------------------------------------------

def test_confronto_versioni():
    assert updater.parse_version('v9.0.0') == (9, 0, 0)
    assert updater.parse_version('Lingo') is None
    assert updater.is_newer('9.0.0', '1.7.24')
    assert updater.is_newer('v1.7.10', '1.7.9')              # numeri, non testo
    assert not updater.is_newer('1.7.24', '1.7.24')
    assert not updater.is_newer('1.7', '1.7.0')
    assert updater.is_newer('2', '1.9.9')
    assert not updater.is_newer('boh', '1.0')


# --- release ----------------------------------------------------------------------------------------------------------

def test_release_valida():
    r = updater.release_from_json(release_json())
    assert r.version == '9.0.0' and r.url == URL and r.sha256 == 'ab' * 32 and r.notes == 'Novita'


@pytest.mark.parametrize('over', [
    {'draft': True}, {'prerelease': True}, {'tag_name': 'nightly'},
    {'assets': []},
    {'assets': [{'name': 'Lingo-9.0.0-windows.zip', 'browser_download_url': 'https://evil.example/Lingo-9.0.0-windows.zip'}]},
    {'assets': [{'name': 'Lingo-9.0.0-windows.zip',
                 'browser_download_url': 'https://github.com/altro/repo/releases/download/v1/Lingo-9.0.0-windows.zip'}]},
    {'assets': [{'name': 'qualcosa.exe', 'browser_download_url': URL}]},
])
def test_release_non_valida(over):
    assert updater.release_from_json(release_json(**over)) is None


class FakeResponse:
    def __init__(self, status=200, payload=None, content=b'', headers=None):
        self.status_code, self.payload, self.content, self.headers = status, payload, content, headers or {}

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def iter_content(self, chunk_size=1):
        for i in range(0, len(self.content), chunk_size):
            yield self.content[i:i + chunk_size]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def get(self, url, **kw):
        self.calls.append(url)
        if self.error:
            raise self.error
        return self.response


def test_controllo_nuova_versione_e_nessuna_novita():
    nuova = updater.check(current='1.7.24', session=FakeSession(FakeResponse(payload=release_json())))
    assert nuova.status == updater.NEWER and nuova.release.version == '9.0.0'
    uguale = updater.check(current='9.0.0', session=FakeSession(FakeResponse(payload=release_json())))
    assert uguale.status == updater.CURRENT


def test_controllo_senza_file_senza_release_e_senza_rete():
    senza = updater.check(current='1.7.24', session=FakeSession(FakeResponse(payload=release_json(assets=[]))))
    assert senza.status == updater.NO_FILE
    assert updater.check(session=FakeSession(FakeResponse(status=404))).status == updater.ERROR
    assert updater.check(session=FakeSession(error=requests.ConnectionError('giu'))).status == updater.ERROR
    assert updater.check(session=FakeSession(FakeResponse(payload={'tag_name': 'x'}))).status == updater.ERROR


def test_il_controllo_guarda_solo_il_repository_del_progetto():
    assert PROJECT_REPO in updater.RELEASE_API and PROJECT_REPO in updater.DOWNLOAD_PREFIX


# --- scarico ----------------------------------------------------------------------------------------------------------

def _release(content: bytes, sha=None, url=URL):
    return updater.Release('9.0.0', 'v9.0.0', '', url, 'Lingo-9.0.0-windows.zip', len(content),
                           hashlib.sha256(content).hexdigest() if sha is None else sha, sig_url=url + '.sig')


def test_scarico_rifiutato_senza_firma_giusta(monkeypatch):
    dati = b'programma'
    assert updater.download(_release(dati), session=Firmato(dati, key=Ed25519PrivateKey.generate()))[0] is None
    assert updater.download(_release(dati), session=Firmato(dati, version='1.7.0'))[1] == 'bad signature'
    senza = _release(dati)
    senza.sig_url = ''
    assert updater.download(senza, session=Firmato(dati))[1] == 'no signature published'
    estranea = _release(dati)
    estranea.sig_url = 'https://evil.example/a.sig'
    assert updater.download(estranea, session=Firmato(dati))[0] is None
    monkeypatch.setattr(update_key, 'PUBLIC_KEY', '')
    assert updater.download(_release(dati), session=Firmato(dati))[1] == 'this copy has no signing key'
    assert not updater.can_apply()


def test_la_firma_si_prende_dalla_release():
    nome = 'Lingo-9.0.0-windows.zip'
    dati = release_json(assets=[{'name': nome, 'browser_download_url': URL, 'digest': 'sha256:ab', 'size': 1},
                                {'name': nome + '.sig', 'browser_download_url': URL + '.sig'}])
    assert updater.release_from_json(dati).sig_url == URL + '.sig'


def test_chiave_creata_e_usata_per_firmare(tmp_path, monkeypatch):
    chiave, pubblica = tmp_path / 'k.pem', tmp_path / 'update_key.py'
    pubblica.write_text("PUBLIC_KEY = ''\n", encoding='utf-8')
    with pytest.raises(SystemExit):
        signing_tool.create('corta', chiave, pubblica)
    esadecimale = signing_tool.create('una frase lunga di prova', chiave, pubblica)
    assert esadecimale in pubblica.read_text() and b'ENCRYPTED' in chiave.read_bytes()
    with pytest.raises(SystemExit):
        signing_tool.create('una frase lunga di prova', chiave, pubblica)       # non sovrascrive
    zip_path = tmp_path / 'a.zip'
    zip_path.write_bytes(b'zip')
    with pytest.raises(SystemExit):
        signing_tool.sign(str(zip_path), 'frase sbagliata!!', '9.0.0', chiave, esadecimale)
    out = signing_tool.sign(str(zip_path), 'una frase lunga di prova', '9.0.0', chiave, esadecimale)
    assert signing.verify('9.0.0', updater.file_sha256(str(zip_path)), open(out).read(), esadecimale)


CHIAVE = Ed25519PrivateKey.generate()


@pytest.fixture(autouse=True)
def chiave_di_prova(monkeypatch):
    pubblica = CHIAVE.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    monkeypatch.setattr(update_key, 'PUBLIC_KEY', pubblica)


class Firmato(FakeSession):
    """Risponde allo zip con il contenuto e all'indirizzo .sig con la firma."""

    def __init__(self, content, version='9.0.0', key=CHIAVE):
        super().__init__(FakeResponse(content=content))
        message = signing.message(version, hashlib.sha256(content).hexdigest())
        self.sig = FakeResponse(content=base64.b64encode(key.sign(message)))

    def get(self, url, **kw):
        risposta = super().get(url, **kw)
        return self.sig if url.endswith('.sig') else risposta


def test_scarico_con_impronta_giusta(tmp_path):
    dati = b'contenuto' * 1000
    progressi = []
    path, msg = updater.download(_release(dati), progressi.append, session=Firmato(dati))
    try:
        assert msg == 'ok' and open(path, 'rb').read() == dati and progressi and progressi[-1] == 100.0
    finally:
        import shutil
        shutil.rmtree(os.path.dirname(path), ignore_errors=True)


def test_scarico_rifiutato_se_impronta_sbagliata_mancante_o_indirizzo_estraneo():
    dati = b'abc'
    s = FakeSession(FakeResponse(content=dati))
    assert updater.download(_release(dati, sha='00' * 32), session=s)[0] is None
    assert updater.download(_release(dati, sha=''), session=s)[0] is None
    assert updater.download(_release(dati, url='https://evil.example/x.zip'), session=s)[0] is None
    assert s.calls == [URL]                                  # solo il primo e' arrivato a fare la richiesta


def test_scarico_interrotto_cancella_il_file():
    dati = b'x' * 600000
    path, msg = updater.download(_release(dati), should_stop=lambda: True, session=FakeSession(FakeResponse(content=dati)))
    assert path is None and msg == 'stopped'


# --- estrazione -------------------------------------------------------------------------------------------------------

def _zip(tmp_path, files: dict, name='a.zip') -> str:
    p = tmp_path / name
    with zipfile.ZipFile(p, 'w') as z:
        for k, v in files.items():
            z.writestr(k, v)
    return str(p)


COMPLETO = {'Lingo.exe': 'exe', '_internal/x.dll': 'x', 'prefs/interface/english.xml': '<ts/>'}


def test_estrazione_programma_completo_e_dentro_una_cartella(tmp_path):
    root, msg = updater.stage(_zip(tmp_path, COMPLETO))
    assert msg == 'ok' and os.path.exists(os.path.join(root, 'Lingo.exe'))
    annidato = {f'Lingo/{k}': v for k, v in COMPLETO.items()}
    root2, msg2 = updater.stage(_zip(tmp_path / '..', annidato, 'b.zip'))
    assert msg2 == 'ok' and os.path.basename(root2) == 'Lingo'


def test_estrazione_rifiuta_percorsi_pericolosi_e_pacchetti_incompleti(tmp_path):
    assert updater.stage(_zip(tmp_path, {**COMPLETO, '../fuori.txt': 'x'}))[0] is None
    assert not (tmp_path.parent / 'fuori.txt').exists()
    assert updater.stage(_zip(tmp_path, {'Lingo.exe': 'x'}, 'c.zip'))[0] is None
    (tmp_path / 'rotto.zip').write_bytes(b'non e uno zip')
    assert updater.stage(str(tmp_path / 'rotto.zip'))[0] is None


# --- script di sostituzione (eseguito davvero) ------------------------------------------------------------------------

def _scrivi(base, files: dict):
    for k, v in files.items():
        p = os.path.join(base, k)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(v)


def _esegui(tmp_path, nuovo: dict, pid=2147483000):
    app, new = str(tmp_path / 'app'), str(tmp_path / 'new')
    _scrivi(app, {'Lingo.exe': 'VECCHIO', '_internal/vecchio.dll': 'v', '_internal/resta.dll': 'v',
                  'prefs/config.xml': 'MIE-IMPOSTAZIONI', 'prefs/interface/english.xml': 'inglese vecchio',
                  'prefs/interface/brasil.xml': 'MIO PORTOGHESE', 'dictionary/a.dct': 'DIZ', 'logs/s.log': 'LOG',
                  'glossario_utente.yaml': 'MIO GLOSSARIO'})
    _scrivi(new, nuovo)
    script = tmp_path / 'apply.cmd'
    script.write_text(updater.apply_script(app, new, pid, restart=False, wait_seconds=5), encoding='utf-8', newline='')
    subprocess.run(['cmd.exe', '/c', str(script)], cwd=str(tmp_path), check=True, timeout=120,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return app


def _leggi(app, rel):
    p = os.path.join(app, rel)
    return open(p, encoding='utf-8').read() if os.path.exists(p) else None


@pytest.mark.skipif(sys.platform != 'win32', reason='script di Windows')
def test_script_sostituisce_il_programma_e_lascia_i_dati(tmp_path):
    app = _esegui(tmp_path, {'Lingo.exe': 'NUOVO', '_internal/nuovo.dll': 'n', 'prefs/interface/english.xml': 'inglese nuovo',
                             'prefs/interface/italian.xml': 'italiano nuovo', 'prefs/config.xml': 'NON DEVE ARRIVARE',
                             'dictionary/b.dct': 'NON DEVE ARRIVARE', 'LICENSE': 'lic'})
    assert _leggi(app, 'Lingo.exe') == 'NUOVO'
    assert _leggi(app, '_internal/nuovo.dll') == 'n' and _leggi(app, '_internal/vecchio.dll') is None
    assert _leggi(app, 'prefs/interface/english.xml') == 'inglese nuovo'
    assert _leggi(app, 'prefs/interface/italian.xml') == 'italiano nuovo'
    assert _leggi(app, 'prefs/interface/brasil.xml') == 'MIO PORTOGHESE'        # lingua non toccata dal pacchetto
    assert _leggi(app, 'prefs/config.xml') == 'MIE-IMPOSTAZIONI'
    assert _leggi(app, 'dictionary/a.dct') == 'DIZ' and _leggi(app, 'dictionary/b.dct') is None
    assert _leggi(app, 'logs/s.log') == 'LOG' and _leggi(app, 'glossario_utente.yaml') == 'MIO GLOSSARIO'
    assert _leggi(app, 'LICENSE') == 'lic'
    assert not os.path.exists(os.path.join(app, '_internal.old')) and not os.path.exists(os.path.join(app, 'Lingo.exe.old'))
    assert os.path.exists(os.path.join(app, 'prefs', 'interface.bak', 'brasil.xml'))   # copia di sicurezza delle traduzioni


@pytest.mark.skipif(sys.platform != 'win32', reason='script di Windows')
def test_script_rimette_tutto_se_manca_il_nuovo_programma(tmp_path):
    app = _esegui(tmp_path, {'README.md': 'senza exe e senza _internal'})
    assert _leggi(app, 'Lingo.exe') == 'VECCHIO'
    assert _leggi(app, '_internal/vecchio.dll') == 'v' and _leggi(app, '_internal/resta.dll') == 'v'
    assert _leggi(app, 'prefs/config.xml') == 'MIE-IMPOSTAZIONI'


@pytest.mark.skipif(sys.platform != 'win32', reason='script di Windows')
def test_script_non_tocca_niente_se_il_programma_resta_aperto(tmp_path):
    app = _esegui(tmp_path, {'Lingo.exe': 'NUOVO', '_internal/nuovo.dll': 'n'}, pid=os.getpid())
    assert _leggi(app, 'Lingo.exe') == 'VECCHIO' and _leggi(app, '_internal/vecchio.dll') == 'v'


def test_temp_folder():
    assert updater.temp_folder(os.path.join('x', 'lingo_update_ab', 'new', 'Lingo')).endswith('lingo_update_ab')
    assert os.path.basename(updater.temp_folder(os.path.join('x', 'y'))) == 'y'


# --- creazione dello zip della release --------------------------------------------------------------------------------

def test_make_release_esclude_i_dati_dell_utente_e_passa_i_controlli(tmp_path):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
    import make_release
    src = tmp_path / 'Lingo'
    _scrivi(str(src), {'Lingo.exe': 'e', '_internal/x.dll': 'x', 'prefs/interface/english.xml': '<ts/>',
                       'prefs/interface/brasil.xml': 'pt', 'prefs/config.xml': 'SEGRETO', 'prefs/scan_cache.json': '{}',
                       'prefs/interface.bak/brasil.xml': 'bak', 'dictionary/a.dct': 'D', 'logs/a.log': 'L',
                       'glossario_utente.yaml': 'G', 'Lingo.exe.old': 'vecchio', 'LICENSE': 'lic'})
    out = tmp_path / 'release' / 'Lingo-9.9.9-windows.zip'
    digest = make_release.make_zip(str(src), str(out))
    assert digest == hashlib.sha256(out.read_bytes()).hexdigest()
    with zipfile.ZipFile(out) as z:
        nomi = set(z.namelist())
    assert nomi == {'Lingo.exe', '_internal/x.dll', 'prefs/interface/english.xml', 'prefs/interface/brasil.xml', 'LICENSE'}
    assert updater.ASSET_RE.match(out.name)
    root, msg = updater.stage(str(out))
    assert msg == 'ok' and root


def test_make_release_rifiuta_una_cartella_senza_exe(tmp_path):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
    import make_release
    with pytest.raises(SystemExit):
        make_release.make_zip(str(tmp_path), str(tmp_path / 'o.zip'))
