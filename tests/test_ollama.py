# -*- coding: utf-8 -*-
"""Ollama assistito: scheda video, modelli consigliati, elenco e scaricamento (con un finto Ollama locale)."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from engines import ollama_tools as o
from singletons.config import config


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


# --- parti senza interfaccia ----------------------------------------------------------------------------------

def test_lettura_nvidia_smi():
    assert o.parse_nvidia_smi('NVIDIA GeForce RTX 3050, 8192\n') == ('NVIDIA GeForce RTX 3050', 8192)
    # piu' schede: prende quella con piu' memoria
    assert o.parse_nvidia_smi('Piccola, 4096\nGrande, 24576\n') == ('Grande', 24576)
    assert o.parse_nvidia_smi('') is None and o.parse_nvidia_smi('errore strano') is None


@pytest.mark.parametrize('vram,atteso', [(None, 'gemma3:4b'), (4, 'gemma3:4b'), (6, 'aya-expanse:8b'),
                                         (8, 'aya-expanse:8b'), (12, 'qwen3:14b'), (24, 'aya-expanse:32b')])
def test_modello_consigliato_per_la_memoria_video(vram, atteso):
    assert o.best_model(vram).tag == atteso


def test_nessun_modello_consigliato_supera_la_memoria():
    for vram in (3, 5, 8, 10, 16):
        assert o.fits(o.best_model(vram), vram) or vram < 3.5


def test_modello_installato_anche_senza_etichetta():
    assert o.is_installed('aya-expanse:8b', ['aya-expanse:8b'])
    assert o.is_installed('mistral', ['mistral:latest']) and o.is_installed('mistral:latest', ['mistral'])
    assert not o.is_installed('qwen3:8b', ['aya-expanse:8b']) and not o.is_installed('x', None)


def test_righe_dello_scaricamento():
    assert o.parse_pull_line('{"status":"pulling abc","total":1000,"completed":250}') == ('pulling abc', 25.0, None)
    assert o.parse_pull_line('{"status":"verifying sha256 digest"}') == ('verifying sha256 digest', None, None)
    assert o.parse_pull_line('{"error":"model not found"}')[2] == 'model not found'
    assert o.parse_pull_line('non json') == ('', None, None)


class FakeOllama(BaseHTTPRequestHandler):
    models = [{'name': 'aya-expanse:8b'}]
    pull_lines = [{'status': 'pulling manifest'}, {'status': 'pulling x', 'total': 100, 'completed': 40},
                  {'status': 'pulling x', 'total': 100, 'completed': 100}, {'status': 'success'}]
    pulled = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({'models': self.models}).encode()
        self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        FakeOllama.pulled.append(data['model'])
        self.send_response(200); self.end_headers()
        for line in self.pull_lines:
            self.wfile.write((json.dumps(line) + '\n').encode()); self.wfile.flush()


@pytest.fixture
def fake_url():
    FakeOllama.pulled = []
    server = HTTPServer(('127.0.0.1', 0), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown()


def test_elenco_modelli_e_ollama_spento(fake_url):
    assert o.installed_models(fake_url) == ['aya-expanse:8b']
    assert o.installed_models('http://127.0.0.1:9', timeout=0.5) is None          # nessuno in ascolto


def test_scaricamento_con_progresso(fake_url):
    visti = []
    ok, msg = o.pull_model('qwen3:8b', lambda s, p: visti.append((s, p)), base_url=fake_url)
    assert ok and FakeOllama.pulled == ['qwen3:8b']
    assert ('pulling x', 40.0) in visti and visti[-1][0] == 'success'


def test_scaricamento_interrotto_e_con_errore(fake_url):
    ok, msg = o.pull_model('qwen3:8b', lambda s, p: None, should_stop=lambda: True, base_url=fake_url)
    assert not ok and 'interrotto' in msg
    FakeOllama.pull_lines = [{'error': 'pull model manifest: file does not exist'}]
    try:
        ok, msg = o.pull_model('inesistente', lambda s, p: None, base_url=fake_url)
        assert not ok and 'does not exist' in msg
    finally:
        FakeOllama.pull_lines = [{'status': 'success'}]
    assert not o.pull_model('x', lambda s, p: None, base_url='http://127.0.0.1:9')[0]


# --- pannello nelle Opzioni -----------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def lingua_italiana():
    from singletons.interface import interface
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    yield

def test_pannello_mostra_scheda_modelli_e_consigliato(app):
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    p.apply_info(('NVIDIA GeForce RTX 3050', 8192), ['aya-expanse:8b'], r'C:\Ollama\ollama.exe')
    assert 'RTX 3050' in p.lbl_gpu.text() and '8 GB' in p.lbl_gpu.text()
    assert p.selected_tag() == 'aya-expanse:8b'                      # consigliato e preselezionato
    testi = [p.cb_models.itemText(i) for i in range(p.cb_models.count())]
    assert any('aya-expanse' in t.lower() or 'Aya Expanse 8B' in t for t in testi)
    assert 'installato' in p.cb_models.currentText()
    assert not p.btn_pull.isEnabled() and p.btn_use.isEnabled()      # gia' installato: si puo' solo usare
    pesante = [t for t in testi if 'Aya Expanse 32B' in t][0]
    assert 'troppo pesante' in pesante
    assert not p.btn_start.isVisibleTo(p) and not p.btn_install.isVisibleTo(p)


def test_pannello_ollama_non_installato_e_non_avviato(app):
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    p.apply_info(None, None, None)
    assert p.btn_install.isVisibleTo(p) and not p.btn_start.isVisibleTo(p) and not p.btn_pull.isEnabled()
    assert not hasattr(p, 'btn_get')                          # un solo pulsante per procurarsi Ollama
    assert 'non è installato' in p.lbl_status.text() and p.btn_install.isVisibleTo(p)
    p.apply_info(('X', None), None, r'C:\Ollama\ollama.exe')
    assert p.btn_start.isVisibleTo(p) and not p.btn_install.isVisibleTo(p)
    assert 'non è avviato' in p.lbl_status.text()


def test_scaricamento_chiede_conferma_e_se_si_dice_no_non_parte(app, monkeypatch, fake_url):
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    p.apply_info(('NVIDIA', 8192), [], 'x')
    p.cb_models.setCurrentIndex(p.cb_models.findData('qwen3:8b'))
    assert p.btn_pull.isEnabled()
    chieste = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: chieste.append(a[2]) or QMessageBox.StandardButton.No)
    p.pull_clicked()
    assert chieste and 'Qwen3 8B' in chieste[0] and '5.2' in chieste[0]
    assert FakeOllama.pulled == [] and not p.progress.isVisibleTo(p)          # niente e' stato scaricato


def test_usa_questo_modello_imposta_ollama_nelle_opzioni(app):
    from windows.ai_settings_tab import AiSettingsTab
    tab = AiSettingsTab()
    tab.ollama.apply_info(('NVIDIA', 8192), ['qwen3:8b'], 'x')
    tab.ollama.cb_models.setCurrentIndex(tab.ollama.cb_models.findData('qwen3:8b'))
    tab.ollama.btn_use.click()
    assert config.value('ai_openai', 'preset') == 'ollama'
    assert config.value('ai_openai', 'base_url') == 'http://localhost:11434/v1'
    assert config.value('ai_openai', 'model') == 'qwen3:8b'
    assert tab.txt_model.text() == 'qwen3:8b'


# --- installazione e aggiornamenti (tutto simulato: non si scarica ne' si installa nulla) --------------------------

def test_confronto_versioni_e_nomi_dei_modelli():
    assert o.is_newer('0.41.0', '0.40.25') and not o.is_newer('0.40.25', '0.40.25') and o.is_newer('v1.0.0', '0.9.9')
    assert o.split_tag('aya-expanse:8b') == ('library/aya-expanse', '8b')
    assert o.split_tag('mistral') == ('library/mistral', 'latest') and o.split_tag('utente/mod:q4') == ('utente/mod', 'q4')
    assert o.model_status('AB', 'ab') == o.UP_TO_DATE and o.model_status('ab', 'cd') == o.UPDATE_AVAILABLE
    assert o.model_status('ab', None) == o.UNKNOWN


class FakeResponse:
    def __init__(self, data=None, content=b'', status=200, headers=None):
        self._data, self.content, self.status_code, self.headers = data, content, status, headers or {}

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(str(self.status_code))

    def iter_content(self, chunk_size=1):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeSession:
    def __init__(self, routes):
        self.routes = routes

    def get(self, url, **kw):
        for key, response in self.routes.items():
            if url.startswith(key):
                return response
        raise AssertionError(url)


def test_ultima_versione_solo_dal_repository_ufficiale(monkeypatch):
    asset = {'name': 'OllamaSetup.exe', 'size': 2 * 1024 ** 3, 'digest': 'sha256:ABC',
             'browser_download_url': o.RELEASE_DOWNLOAD_PREFIX + 'v9.9.9/OllamaSetup.exe'}
    monkeypatch.setattr(o, '_external_session', lambda: FakeSession(
        {o.RELEASE_API: FakeResponse({'tag_name': 'v9.9.9', 'assets': [asset]})}))
    r = o.latest_release()
    assert r.version == '9.9.9' and r.sha256 == 'abc' and r.size == 2 * 1024 ** 3
    asset['browser_download_url'] = 'https://sito-strano.example/OllamaSetup.exe'      # da un altro sito: rifiutato
    assert o.latest_release() is None


def test_installer_con_impronta_sbagliata_o_senza_firma_non_si_esegue(monkeypatch):
    contenuto = b'finto installer'
    monkeypatch.setattr(o, '_external_session', lambda: FakeSession(
        {'https://github.com/': FakeResponse(content=contenuto, headers={'Content-Length': str(len(contenuto))})}))
    giusta = o.hashlib.sha256(contenuto).hexdigest()
    release = o.Release('1', o.RELEASE_DOWNLOAD_PREFIX + 'x', len(contenuto), giusta)
    visti = []

    monkeypatch.setattr(o, 'signature_ok', lambda p: True)
    path, msg = o.download_installer(release, visti.append)
    assert path and os.path.isfile(path) and visti[-1] == 100.0
    o.cleanup_installer(path)
    assert not os.path.exists(path)

    sbagliata = release._replace(sha256='0' * 64)
    path, msg = o.download_installer(sbagliata, lambda p: None)
    assert path is None and 'impronta' in msg

    monkeypatch.setattr(o, 'signature_ok', lambda p: False)
    path, msg = o.download_installer(release, lambda p: None)
    assert path is None and 'firma' in msg


def test_firma_digitale_vera_di_ollama_se_installato():
    exe = o.find_exe()
    if not exe or os.name != 'nt':
        pytest.skip('Ollama non e\' installato su questo PC')
    assert o.signature_ok(exe)                              # la firma letta da Windows e' valida e intestata a Ollama
    assert not o.signature_ok(os.path.abspath(__file__))    # un file qualunque non lo e'


def test_aggiornamenti_dei_modelli_senza_scaricare(monkeypatch):
    monkeypatch.setattr(o, 'local_version', lambda *a, **k: '0.40.25')
    monkeypatch.setattr(o, 'latest_release', lambda: o.Release('0.41.0', 'u', 1, ''))
    monkeypatch.setattr(o, 'installed_digests', lambda *a, **k: {'a:1': 'aa', 'b:1': 'bb', 'c:1': 'cc'})
    monkeypatch.setattr(o, 'remote_digest', lambda tag, **k: {'a:1': 'aa', 'b:1': 'XX', 'c:1': None}[tag])
    r = o.check_updates()
    assert r['models'] == {'a:1': o.UP_TO_DATE, 'b:1': o.UPDATE_AVAILABLE, 'c:1': o.UNKNOWN}
    assert o.is_newer(r['latest'].version, r['version'])


def _attendi(app, condizione, secondi=5):
    import time
    fine = time.time() + secondi
    while time.time() < fine and not condizione():
        app.processEvents()
        time.sleep(0.02)
    return condizione()


def test_scegliere_ollama_senza_averlo_chiede_di_installarlo(app, monkeypatch):
    from windows.ai_settings_tab import AiSettingsTab
    from windows import ollama_panel
    tab = AiSettingsTab()
    tab.ollama.apply_info(None, None, None)                                  # Ollama non c'e'
    chieste = []
    release = o.Release('9.9.9', o.RELEASE_DOWNLOAD_PREFIX + 'v9.9.9/OllamaSetup.exe', 2 * 1024 ** 3, '')
    monkeypatch.setattr(o, 'latest_release', lambda *a, **k: release)
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: chieste.append(a[2]) or QMessageBox.StandardButton.No)
    avviato = []
    monkeypatch.setattr(o, 'download_installer', lambda *a, **k: avviato.append(1) or (None, 'x'))

    tab.cb_preset.setCurrentIndex(tab.cb_preset.findData('ollama'))           # l'utente sceglie Ollama
    assert _attendi(app, lambda: bool(chieste))
    assert '9.9.9' in chieste[0] and '2.0 GB' in chieste[0] and 'firma digitale' in chieste[0]
    app.processEvents()
    assert avviato == []                                                      # ha detto no: non parte nulla


def test_installazione_confermata_fino_alla_fine(app, monkeypatch):
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    p.apply_info(None, None, None)
    release = o.Release('9.9.9', 'u', 2 * 1024 ** 3, '')
    passi = []
    monkeypatch.setattr(o, 'latest_release', lambda *a, **k: release)
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.StandardButton.Yes)
    avvisi = []
    monkeypatch.setattr(p, 'inform', lambda text: avvisi.append(text))
    monkeypatch.setattr(p, 'restart_app', lambda: passi.append('riavvio') or True)

    def finto_download(rel, on_progress, should_stop):
        passi.append('download'); on_progress(50.0)
        return r'C:\finto\OllamaSetup.exe', 'ok'
    monkeypatch.setattr(o, 'download_installer', finto_download)
    monkeypatch.setattr(o, 'run_installer', lambda path: passi.append('install') or (True, 'codice 0'))
    monkeypatch.setattr(o, 'wait_for_server', lambda *a, **k: passi.append('attesa') or True)
    monkeypatch.setattr(o, 'cleanup_installer', lambda path: passi.append('pulizia'))
    monkeypatch.setattr(o, 'installed_models', lambda *a, **k: [])
    monkeypatch.setattr(o, 'find_exe', lambda: r'C:\Ollama\ollama.exe')
    monkeypatch.setattr(o, 'gpu_info', lambda: ('NVIDIA', 8192))

    p.install_clicked()
    assert _attendi(app, lambda: 'riavvio' in passi, 8)
    assert _attendi(app, lambda: 'in funzione' in p.lbl_progress.text() and not p.busy)
    assert passi == ['download', 'install', 'attesa', 'pulizia', 'riavvio']      # alla fine il programma si riavvia
    assert avvisi and 'riavvia' in avvisi[0]
    assert _attendi(app, lambda: 'in funzione' in p.lbl_status.text())         # lo stato si aggiorna da solo
    assert not p.btn_install.isVisibleTo(p)


def test_pannello_aggiornamenti_e_aggiornare_i_modelli(app, monkeypatch):
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    p.apply_info(('NVIDIA', 8192), ['a:1', 'b:1'], 'x')
    p.apply_updates({'version': '0.40.25', 'latest': o.Release('0.41.0', 'u', 1, ''),
                     'models': {'a:1': o.UP_TO_DATE, 'b:1': o.UPDATE_AVAILABLE}})
    testo = p.lbl_updates.text()
    assert 'Hai Ollama 0.40.25' in testo and '0.41.0' in testo and 'a:1' in testo and 'b:1' in testo
    assert p.btn_install.isVisibleTo(p) and 'Aggiorna Ollama' in p.btn_install.text()
    assert p.btn_update_models.isVisibleTo(p)

    scaricati = []
    monkeypatch.setattr(o, 'pull_model', lambda tag, on_progress, should_stop: scaricati.append(tag) or (True, 'ok'))
    monkeypatch.setattr(o, 'installed_models', lambda *a, **k: ['a:1', 'b:1'])
    monkeypatch.setattr(o, 'find_exe', lambda: 'x')
    monkeypatch.setattr(o, 'gpu_info', lambda: None)
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.StandardButton.No)
    p.update_models_clicked()
    app.processEvents()
    assert scaricati == []                                                    # senza conferma non parte nulla
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.StandardButton.Yes)
    p.update_models_clicked()
    assert _attendi(app, lambda: scaricati == ['b:1'] and not p.busy and not p.btn_update_models.isVisibleTo(p))

    p.apply_updates({'version': '0.40.25', 'latest': o.Release('0.40.25', 'u', 1, ''), 'models': {'a:1': o.UP_TO_DATE}})
    assert 'aggiornato' in p.lbl_updates.text() and not p.btn_install.isVisibleTo(p)


def test_riavvio_dopo_l_installazione(app, monkeypatch):
    """Se una finestra non si chiude (l'utente annulla il salvataggio) il programma NON si riavvia."""
    from PySide6.QtWidgets import QWidget
    from windows import ollama_panel
    from windows.ollama_panel import OllamaPanel
    lanciati = []
    monkeypatch.setattr(ollama_panel.QProcess, 'startDetached', staticmethod(lambda prog, args: lanciati.append((prog, args)) or True))
    p = OllamaPanel()

    ostinata = QWidget()
    ostinata.closeEvent = lambda e: e.ignore()
    ostinata.show()
    assert p.restart_app() is False and lanciati == []
    ostinata.closeEvent = lambda e: e.accept()
    ostinata.close()

    uscite = []
    monkeypatch.setattr(QApplication, 'quit', staticmethod(lambda: uscite.append(1)))
    assert p.restart_app() is True and len(lanciati) == 1 and uscite == [1]


def test_senza_github_si_apre_la_pagina_di_download(app, monkeypatch):
    from windows import ollama_panel
    from windows.ollama_panel import OllamaPanel
    aperte = []
    monkeypatch.setattr(ollama_panel.webbrowser, 'open', lambda url: aperte.append(url))
    p = OllamaPanel()
    p.offer_release(None)
    assert aperte == [o.DOWNLOAD_PAGE]


def test_barra_di_avanzamento_moderna(app):
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    assert p.progress.objectName() == 'modernbar' and not p.progress.isTextVisible()


def test_ollama_non_si_avvia_dalla_cartella_del_programma(monkeypatch, tmp_path):
    """Ollama resta acceso a lungo: se partisse dalla cartella del programma la terrebbe occupata (niente piu'
    aggiornamenti ne' ricostruzioni). Successo vero: un 'llama-server' bloccava una DLL in dist."""
    usati = []

    class FintoPopen:
        def __init__(self, cmd, **kw):
            usati.append(('popen', kw.get('cwd')))
    monkeypatch.setattr(o.subprocess, 'Popen', FintoPopen)
    exe = tmp_path / 'Ollama' / 'ollama.exe'
    assert o.start_server(str(exe))
    assert usati == [('popen', str(tmp_path / 'Ollama'))]

    class Fatto:
        returncode = 0
    monkeypatch.setattr(o.subprocess, 'run', lambda cmd, **kw: usati.append(('run', kw.get('cwd'))) or Fatto())
    assert o.run_installer(str(tmp_path / 'Setup.exe'))[0]
    assert usati[-1] == ('run', os.path.expanduser('~'))
