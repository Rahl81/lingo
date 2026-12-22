# -*- coding: utf-8 -*-
"""La chat di Lingo con Ollama (locale): motore, frasi di errore, pulsante dell'azione, casella di domanda."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest

from engines import assistant_chat as chat
from engines import ollama_tools
from singletons.config import config

from test_assistente import app, distruggi, finestra, prepara_stato  # noqa: F401  (le prove sulla finestra vera)


# --- motore ---------------------------------------------------------------------------------------------------

def test_pulizia_della_risposta():
    t = chat.parse_reply('<think>ragiono...</think>**Ciao!** Apri `Carica File`. [[action:scan_mods]]  \n\n Fine.')
    assert t == 'Ciao! Apri Carica File. Fine.'
    lunga = ('Questa e una frase abbastanza lunga. ' * 30)
    out = chat.parse_reply(lunga)
    assert len(out) <= chat.MAX_ANSWER_CHARS and out.endswith('.')                  # tagliata a fine frase
    assert chat.parse_reply('') == '' and chat.parse_reply('[[action:guide]]') == ''


@pytest.mark.parametrize('domanda,atteso', [
    ('Apri la scansione delle mod', 'scan_mods'), ('Voglio aprire un file', 'load_file'),
    ('dov\'e il glossario?', 'glossary'), ('Controlla le traduzioni', 'check_translations'),
    ('Dove sono le opzioni di Ollama?', 'options'), ('Mi serve la guida', 'guide'),
    ('Ciao, cosa sai fare?', None), ('cosa significa {M0.o}{F0.a}?', None), ('', None)])
def test_il_pulsante_lo_propone_il_programma_non_il_modello(domanda, atteso):
    assert chat.suggest_action(domanda) == atteso


def test_modello_scelto():
    assert chat.pick_model(None) is None and chat.pick_model([]) is None
    assert chat.pick_model(['qwen3:8b', 'aya-expanse:8b'], 'aya-expanse:8b') == 'aya-expanse:8b'      # quello scelto nelle Opzioni
    assert chat.pick_model(['qwen3:4b', 'aya-expanse:8b']) == 'aya-expanse:8b'                       # altrimenti il piu' capace
    assert chat.pick_model(['strano:1b']) == 'strano:1b'
    assert chat.pick_model(['qwen3:8b'], 'non-installato:7b') == 'qwen3:8b'


def test_istruzioni_senza_dati_personali_e_senza_codici():
    assert '\"Glossario\"' in chat.system_prompt('Italian', False, ['\"Glossario\"'])
    p = chat.system_prompt('Italian', True)
    assert 'Italian' in p and 'A file is open' in p and 'No file is open' in chat.system_prompt('Italian', False)
    for vietato in ('[[action', 'load_file', 'scan_mods', os.path.expanduser('~'), os.environ.get('USERNAME') or 'utente-finto'):
        assert vietato not in p


class FakeChat(BaseHTTPRequestHandler):
    richieste = []
    risposta = {'message': {'role': 'assistant', 'content': 'Certo! Premi Carica File.'}}
    stato = 200

    def log_message(self, *a):
        pass

    def do_POST(self):
        FakeChat.richieste.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
        body = json.dumps(FakeChat.risposta).encode()
        self.send_response(FakeChat.stato); self.send_header('Content-Length', str(len(body))); self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def fake_url():
    FakeChat.richieste, FakeChat.stato = [], 200
    server = HTTPServer(('127.0.0.1', 0), FakeChat)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown()


def test_la_domanda_parte_come_deve(fake_url):
    storia = [(f'd{i}', f'r{i}') for i in range(6)]
    testo, azione = chat.ask('Voglio aprire un file', storia, 'qwen3:8b', 'Italian', True, base_url=fake_url)
    assert testo == 'Certo! Premi Carica File.' and azione == 'load_file'
    path, body = FakeChat.richieste[-1]
    assert path == '/api/chat' and body['model'] == 'qwen3:8b' and body['stream'] is False and body['think'] is False
    ruoli = [m['role'] for m in body['messages']]
    assert ruoli[0] == 'system' and ruoli[-1] == 'user' and body['messages'][-1]['content'] == 'Voglio aprire un file'
    assert len(body['messages']) == 1 + 2 * chat.HISTORY_TURNS + 1                 # solo le ultime domande si ricordano


def test_errori_della_chat(fake_url):
    FakeChat.stato = 500
    with pytest.raises(RuntimeError) as e:
        chat.ask('ciao', [], 'm', base_url=fake_url)
    assert str(e.value) == chat.FAILED
    FakeChat.stato, FakeChat.risposta = 200, {'message': {'content': '<think>solo pensieri</think>'}}
    try:
        with pytest.raises(RuntimeError):
            chat.ask('ciao', [], 'm', base_url=fake_url)
    finally:
        FakeChat.risposta = {'message': {'role': 'assistant', 'content': 'Certo! Premi Carica File.'}}
    with pytest.raises(RuntimeError) as e:
        chat.ask('ciao', [], 'm', base_url='http://127.0.0.1:9', timeout=1)
    assert str(e.value) == chat.NO_OLLAMA


def test_riscaldamento_del_modello(fake_url):
    assert chat.warm_up('qwen3:8b', base_url=fake_url)
    path, body = FakeChat.richieste[-1]
    assert path == '/api/generate' and body['model'] == 'qwen3:8b' and body['keep_alive'] == '10m'
    assert not chat.warm_up('qwen3:8b', base_url='http://127.0.0.1:9', timeout=1)


# --- Lingo nella finestra -------------------------------------------------------------------------------------

def attendi(app, condizione, secondi=6):
    import time
    fine = time.time() + secondi
    while time.time() < fine and not condizione():
        app.processEvents()
        time.sleep(0.02)
    return condizione()


def test_menu_con_chiedi_a_lingo_e_casella(finestra, app):
    voci = [e[1] for e in finestra.assistant_menu() if e]
    assert voci[0] == 'Chiedi a Lingo...'
    finestra.assistant_chosen('ask')
    box = finestra.assistant.ask_box
    assert box.isVisible() and 'Invio' in box.edit.placeholderText()
    assert finestra.centralWidget().rect().contains(box.geometry())
    QTest.keyClick(box.edit, Qt.Key.Key_Escape)
    assert not box.isVisible()


def test_scrivere_una_domanda_e_invio(finestra, app, monkeypatch):
    visti = []
    finestra.assistant_question = visti.append                      # niente chat vera in questa prova
    finestra.assistant.question_asked.disconnect()
    finestra.assistant.question_asked.connect(visti.append)
    finestra.assistant_chosen('ask')
    QTest.keyClicks(finestra.assistant.ask_box.edit, '  Come salvo?  ')
    QTest.keyClick(finestra.assistant.ask_box.edit, Qt.Key.Key_Return)
    assert visti == ['Come salvo?'] and not finestra.assistant.ask_box.isVisible()
    finestra.assistant_chosen('ask')                                      # invio a vuoto: non manda niente
    QTest.keyClick(finestra.assistant.ask_box.edit, Qt.Key.Key_Return)
    assert visti == ['Come salvo?']


def finto_ollama(monkeypatch, modelli, risposta=None, errore=None):
    monkeypatch.setattr(ollama_tools, 'installed_models', lambda *a, **k: modelli)
    chiamate = []

    def finto_ask(domanda, storia, modello, lingua, file_aperto, nomi=None, **k):
        chiamate.append((domanda, list(storia), modello, lingua, file_aperto, nomi))
        if errore:
            raise RuntimeError(errore)
        return risposta
    monkeypatch.setattr(chat, 'ask', finto_ask)
    return chiamate


def test_risposta_con_pulsante_che_apre_l_azione(finestra, app, monkeypatch):
    chiamate = finto_ollama(monkeypatch, ['qwen3:8b'], ('Clicca su Scansione cartella mod.', 'scan_mods'))
    lanciate = []
    finta = QAction(finestra)
    finta.setText('Scansiona cartella mod...')
    finta.triggered.connect(lambda *_: lanciate.append('scan'))
    finestra.action_scan_mods = finta
    finestra.assistant_question('Apri la scansione delle mod')
    assert 'pensare' in finestra.assistant.bubble.text                    # intanto dice che ci pensa
    assert attendi(app, lambda: finestra.assistant.bubble.text.startswith('Clicca'))
    assert chiamate[0][0] == 'Apri la scansione delle mod' and chiamate[0][2] == 'qwen3:8b' and chiamate[0][3] == 'Italian'
    assert any('Glossario' in n for n in chiamate[0][5])                   # i nomi dei pulsanti sono quelli in italiano
    bolla = finestra.assistant.bubble
    bolla.grab()                                                          # disegna: calcola dove sta il pulsante
    pillola = bolla._QBubble__pill
    assert pillola.width() > 40
    QTest.mouseClick(bolla, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))   # un clic fuori dal pulsante chiude e basta
    assert not bolla.isVisible() and lanciate == []
    finestra.assistant_question('di nuovo')
    assert attendi(app, lambda: finestra.assistant.bubble.text.startswith('Clicca'))
    bolla.grab()
    QTest.mouseClick(bolla, Qt.MouseButton.LeftButton, pos=bolla._QBubble__pill.center())
    assert attendi(app, lambda: lanciate == ['scan'])


def test_ricorda_le_ultime_domande(finestra, app, monkeypatch):
    chiamate = finto_ollama(monkeypatch, ['qwen3:8b'], ('Risposta.', None))
    for i in range(5):
        finestra.assistant_question(f'domanda {i}')
        assert attendi(app, lambda: finestra.assistant.bubble.text == 'Risposta.')
        finestra.assistant.shut_up()
        assert attendi(app, lambda: not finestra._AssistantMixin__chat_busy)
    assert [len(c[1]) for c in chiamate] == [0, 1, 2, 3, 3]                  # mai piu' di tre scambi


def test_mentre_pensa_non_accetta_un_altra_domanda(finestra, app, monkeypatch):
    import time
    monkeypatch.setattr(ollama_tools, 'installed_models', lambda *a, **k: ['qwen3:8b'])
    prime = []

    def lento(domanda, *a, **k):
        prime.append(domanda); time.sleep(0.6)
        return 'Fatto.', None
    monkeypatch.setattr(chat, 'ask', lento)
    finestra.assistant_question('uno')
    finestra.assistant_question('due')
    assert 'ancora' in finestra.assistant.bubble.text
    assert attendi(app, lambda: finestra.assistant.bubble.text == 'Fatto.')
    assert prime == ['uno']


def test_senza_ollama_dice_dove_installarlo(finestra, app, monkeypatch):
    finto_ollama(monkeypatch, None)
    finestra.assistant_question('ciao')
    assert attendi(app, lambda: 'mi serve Ollama' in finestra.assistant.bubble.text)
    finestra.assistant.bubble.grab()
    assert finestra.assistant.bubble._QBubble__pill_text.startswith('Apri: ')        # con il pulsante per le Opzioni


def test_senza_modelli_e_con_errore(finestra, app, monkeypatch):
    finto_ollama(monkeypatch, [])
    finestra.assistant_question('ciao')
    assert attendi(app, lambda: 'nessun modello' in finestra.assistant.bubble.text)
    finestra.assistant.shut_up()
    assert attendi(app, lambda: not finestra._AssistantMixin__chat_busy)
    finto_ollama(monkeypatch, ['qwen3:8b'], errore=chat.FAILED)
    finestra.assistant_question('ciao')
    assert attendi(app, lambda: 'non sono riuscito' in finestra.assistant.bubble.text)


def test_usa_il_modello_scelto_nelle_opzioni_solo_se_e_ollama(finestra, app):
    antichi = (config.value('ai_openai', 'preset'), config.value('ai_openai', 'model'))
    try:
        config.set_value('ai_openai', 'preset', 'ollama'); config.set_value('ai_openai', 'model', 'aya-expanse:8b')
        assert finestra.assistant_configured_model() == 'aya-expanse:8b'
        config.set_value('ai_openai', 'preset', 'deepseek')                 # un servizio a pagamento non si usa mai per la chat
        assert finestra.assistant_configured_model() == ''
    finally:
        config.set_value('ai_openai', 'preset', antichi[0]); config.set_value('ai_openai', 'model', antichi[1])


def test_chiudere_la_finestra_mentre_lingo_pensa_non_blocca_il_programma(finestra, app, monkeypatch):
    """Il lavoro in secondo piano non e' legato alla finestra: prima, chiuderla a meta' faceva abortire Qt."""
    import time
    from PySide6.QtCore import QCoreApplication
    from windows import assistant_glue
    monkeypatch.setattr(ollama_tools, 'installed_models', lambda *a, **k: ['qwen3:8b'])
    monkeypatch.setattr(chat, 'ask', lambda *a, **k: (time.sleep(0.8) or ('Fatto.', None)))
    prima = list(assistant_glue._threads)
    finestra.assistant_question('ciao')
    mio = [t for t in assistant_glue._threads if t not in prima]
    assert len(mio) == 1 and mio[0].isRunning()
    distruggi(finestra)                                                  # finestra distrutta con la chat in corso
    assert attendi(app, lambda: mio[0] not in assistant_glue._threads, 6)    # il lavoro finisce senza far danni
