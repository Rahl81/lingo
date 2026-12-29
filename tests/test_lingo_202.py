# -*- coding: utf-8 -*-

"""Correzioni della 2.0.2: Ollama che sembra fermo, regole con errori, regole predefinite per lingua."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import engines
from engines import ai_config, casing, default_rules, glossary, http, ollama_chat, prompt, rules
from engines.ai_base import SLOW_ITEMS
from finestra_traduzione_aiuto import apri_finestra, aspetta, nuova_riga
from singletons.config import config
from singletons.interface import interface
from singletons.languages import languages

LINGUE = ('CHS_CN CHT_CN CZE_CZ DAN_DK DUT_NL FIN_FI FRE_FR GER_DE ITA_IT JPN_JP KOR_KR NOR_NO POL_PL POR_BR RUS_RU '
          'SPA_ES SWE_SE').split()


class OllamaFinto:
    """Imita /api/chat: manda la risposta una voce alla volta, con una pausa prima di ognuna."""

    def __init__(self, attesa=0.0, pausa=0.0, codice=200, errore=''):
        self.richieste, self.interrotte = [], 0
        finto = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                finto.richieste.append((self.path, corpo))
                time.sleep(attesa)
                self.send_response(codice)
                self.end_headers()
                if codice != 200:
                    self.wfile.write(json.dumps({'error': errore}).encode())
                    return
                voci = json.loads(corpo['messages'][1]['content'])
                pezzi = ['{'] + [f'"{k}": {json.dumps("T:" + v)}' + (', ' if i < len(voci) - 1 else '')
                                 for i, (k, v) in enumerate(voci.items())] + ['}']
                try:
                    for p in pezzi:
                        time.sleep(pausa)
                        self.wfile.write((json.dumps({'message': {'content': p}, 'done': False}) + '\n').encode())
                        self.wfile.flush()
                    self.wfile.write((json.dumps({'done': True, 'done_reason': 'stop', 'prompt_eval_count': 5,
                                                  'eval_count': 7}) + '\n').encode())
                except OSError:
                    finto.interrotte += 1

            def log_message(self, *a):
                pass

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True).start()
        config.set_value('ai_openai', 'preset', 'ollama')
        config.set_value('ai_openai', 'base_url', f'http://127.0.0.1:{self.httpd.server_port}/v1')
        config.set_value('ai_openai', 'model', 'qwen3:8b')
        config.set_value('api', 'engine', 'OpenAI-compatibile')


@pytest.fixture
def ollama():
    aperti = []

    def crea(**k):
        aperti.append(OllamaFinto(**k))
        return aperti[-1]
    http.cancel_event.clear()
    yield crea
    http.cancel_event.clear()
    for o in aperti:
        o.httpd.shutdown()


def motore():
    return engines.get_engine('OpenAI-compatibile')


# --- Ollama -----------------------------------------------------------------------------------------------------------

def test_ollama_senza_ragionamento_e_con_avanzamento_riga_per_riga(ollama):
    o = ollama(pausa=0.01)
    visti = []
    r = motore().translate_texts(['a1', 'b2', 'c3'], on_progress=lambda fatti, tutti: visti.append(fatti))
    assert r.translations == {'a1': 'T:a1', 'b2': 'T:b2', 'c3': 'T:c3'} and (r.input_tokens, r.output_tokens) == (5, 7)
    percorso, corpo = o.richieste[0]
    assert percorso == '/api/chat' and corpo['think'] is False and corpo['stream'] is True
    assert corpo['options']['num_ctx'] >= 4096
    assert {0, 1, 2, 3} <= set(visti) and visti == sorted(visti)       # si muove prima che la risposta sia finita


def test_ollama_gruppi_piccoli_gli_altri_no(ollama):
    ollama()
    assert motore().slow and motore().group_items == SLOW_ITEMS
    config.set_value('ai_openai', 'preset', 'deepseek')
    config.set_value('ai_openai', 'base_url', 'https://api.deepseek.com')
    assert not motore().slow and motore().group_items == 80


def test_memoria_di_lavoro_cresce_con_le_regole():
    assert ollama_chat.context_size('x' * 3000, 'y' * 1500) == 4096
    assert ollama_chat.context_size('x' * 12000, 'y' * 1500) == 8192
    assert ollama_chat.native_url('http://localhost:11434/v1/') == 'http://localhost:11434/api/chat'


@pytest.mark.parametrize('codice, errore, atteso', [
    (404, "model 'qwen3:4b' not found", 'Use this model'),
    (500, 'model requires more system memory (9 GiB) than is available', 'choose a smaller one'),
    (500, 'boh', 'error 500')])
def test_errori_di_ollama_dicono_che_cosa_fare(ollama, codice, errore, atteso):
    ollama(codice=codice, errore=errore)
    inizio = time.monotonic()
    r = motore().translate_texts(['a'])
    assert atteso in r.error and time.monotonic() - inizio < 3         # niente tentativi a vuoto


def test_ollama_spento(ollama):
    ollama()
    config.set_value('ai_openai', 'base_url', 'http://127.0.0.1:9/v1')
    assert 'Ollama does not answer' in motore().translate_texts(['a']).error


def test_stop_immediato_anche_mentre_il_modello_si_carica(ollama):
    ollama(attesa=5)
    threading.Timer(0.3, http.cancel_event.set).start()
    inizio = time.monotonic()
    r = motore().translate_texts(['a'])
    assert r.stopped and not r.error and time.monotonic() - inizio < 1.5


def test_stop_a_meta_risposta_chiude_il_collegamento(ollama):
    o = ollama(pausa=0.15)
    threading.Timer(0.4, http.cancel_event.set).start()
    r = motore().translate_texts([f'riga {i}' for i in range(10)])
    assert r.stopped
    for _ in range(60):
        if o.interrotte:
            break
        time.sleep(0.05)
    assert o.interrotte == 1                    # Ollama smette di lavorare per niente


def test_finestra_stop_non_si_blocca_e_tiene_le_righe_fatte(ollama, monkeypatch):
    ollama(pausa=0.03)
    righe = [nuova_riga(i, f'testo {i}') for i in range(1, 41)]
    td, d = apri_finestra(monkeypatch, righe)
    d.showEvent(None)
    assert d.cb_api.currentText() == 'Ollama' and d.engine_name() == 'OpenAI-compatibile'
    assert config.value('api', 'engine') == 'OpenAI-compatibile'        # nelle impostazioni resta il nome di sempre
    d.rb_all.setChecked(True)
    d.translate(from_scratch=True)
    from PySide6.QtWidgets import QApplication
    fine = time.monotonic() + 10
    while d.progress.value() < 10 and time.monotonic() < fine:
        QApplication.processEvents()
        time.sleep(0.005)
    assert 'of 40 rows' in d.lbl_progress.text() and d.progress.value() >= 10
    inizio = time.monotonic()
    d.stop_translate()
    assert time.monotonic() - inizio < 0.2                               # la finestra risponde subito
    aspetta(d, 3)
    fatte = [r for r in righe if r.translate.startswith('T:')]
    assert 10 <= len(fatte) < 40 and 'rows already done are kept' in d.edt_log.toPlainText()
    assert d.btn_translate.isEnabled() and d.cb_api.isEnabled() and not http.cancel_event.is_set()
    d.translate(from_scratch=True)                                       # e si può ripartire
    aspetta(d)
    assert all(r.translate.startswith('T:') for r in righe)


def test_errore_detto_una_volta_sola(ollama, monkeypatch):
    ollama(codice=404, errore='model not found')
    righe = [nuova_riga(i, f'testo {i}') for i in range(1, 31)]
    _td, d = apri_finestra(monkeypatch, righe)
    d.showEvent(None)
    d.rb_all.setChecked(True)
    d.translate(from_scratch=True)
    aspetta(d)
    assert d.edt_log.toPlainText().count('is not on this computer') == 1
    assert all(r.translate == r.source for r in righe)


def test_usa_questo_modello_solo_se_c_e_davvero():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from windows.ollama_panel import OllamaPanel
    p = OllamaPanel()
    assert not p.btn_use.isEnabled()                                     # ricerca non ancora fatta
    p.apply_info(('NVIDIA', 12282), None, 'x')
    assert not p.btn_use.isEnabled()                                     # Ollama spento
    p.apply_info(('NVIDIA', 12282), ['qwen3:14b'], 'x')
    assert p.selected_tag() == 'qwen3:14b' and p.btn_use.isEnabled()
    p.cb_models.setCurrentIndex(p.cb_models.findData('qwen3:4b'))
    assert not p.btn_use.isEnabled() and p.btn_pull.isEnabled()


def test_nome_del_servizio_negli_elenchi():
    for preset, nome in (('ollama', 'Ollama'), ('deepseek', 'DeepSeek'), ('other', 'OpenAI-compatible')):
        config.set_value('ai_openai', 'preset', preset)
        assert engines.engine_label('OpenAI-compatibile') == nome
    assert ai_config.preset_label(ai_config.preset_by_id('ollama')) == 'Ollama (local)'


# --- regole predefinite -----------------------------------------------------------------------------------------------

def senza_file(monkeypatch, tmp_path):
    monkeypatch.setattr(prompt, 'RULES_FILE', str(tmp_path / 'regole_it.yaml'))
    monkeypatch.setattr(prompt, 'USER_RULES_FILE', str(tmp_path / 'regole.yaml'))


def test_ogni_lingua_del_gioco_ha_regole_ed_esempi_sani(monkeypatch, tmp_path):
    senza_file(monkeypatch, tmp_path)
    modello = open('regole_modello.yaml', encoding='utf-8').read()
    for codice in LINGUE:
        assert codice in modello
        regole = default_rules.for_language(codice)
        testo = prompt.build_system_prompt(source='ENG_US', destination=codice)
        assert regole and regole.instructions[0] in testo and 'HOW TO WRITE IN' in testo
        assert ('Title Case stays Title Case' in testo) == (codice == 'ITA_IT')
        for en, tradotto in regole.examples:
            assert not [i for i in rules.check_text(en, tradotto, destination=codice)], (codice, tradotto)
            assert casing.match_case(en, tradotto, destination=codice) == tradotto, (codice, tradotto)


def test_le_lingue_della_scelta_sono_tutte_coperte():
    mancano = [x.locale for x in languages.items if not default_rules.for_language(x.locale)] if hasattr(languages, 'items') else []
    assert [m for m in mancano if not m.startswith('ENG')] == []


def test_tedesco_maiuscole_e_parole_composte(monkeypatch, tmp_path):
    senza_file(monkeypatch, tmp_path)
    assert casing.match_case('Sex with Sim', 'Sex mit Sim', destination='GER_DE') == 'Sex mit Sim'
    assert casing.match_case('WARNING', 'Warnung', destination='GER_DE') == 'WARNUNG'
    assert casing.match_case('Mod Settings', 'mod-Einstellungen', destination='GER_DE') == 'Mod-Einstellungen'
    assert not rules.check_text('Sex with Sim', 'Sex mit Sim', destination='GER_DE')
    fix = lambda en, de: rules.fix_text(en, de, destination='GER_DE')
    assert fix('Relationship Settings', 'Beziehungs-Einstellungen') == 'Beziehungseinstellungen'
    assert fix('Woohoo Options', 'Woohoo-Optionen') == 'Woohoo-Optionen'
    assert fix('Relationship Sim', 'Beziehungs-Sim') == 'Beziehungs-Sim'
    assert fix('Post-Relationship', 'Nach-Beziehungs-Phase') == 'Nach-Beziehungs-Phase'      # il trattino c'era già
    assert rules.fix_text('x', 'Beziehungs-Einstellungen', destination='SWE_SE') == 'Beziehungs-Einstellungen'


def test_italiano_resta_con_le_iniziali_maiuscole():
    assert casing.match_case('Mod Settings Menu', 'menu delle impostazioni del mod', destination='ITA_IT') \
        == 'Menu delle Impostazioni del Mod'


def test_le_regole_dell_utente_si_aggiungono_e_vincono(monkeypatch, tmp_path):
    senza_file(monkeypatch, tmp_path)
    f = tmp_path / 'regole.yaml'
    f.write_text('lingua_destinazione: GER_DE\nistruzioni:\n  - "Use Sie."\n', encoding='utf-8')
    testo = prompt.build_system_prompt(source='ENG_US', destination='GER_DE')
    assert 'HOW TO WRITE IN GERMAN' in testo and 'they win over every rule above' in testo
    assert testo.index('HOW TO WRITE') < testo.index('Use Sie.')
    f.write_text('lingua_destinazione: GER_DE\nregole_predefinite: no\nistruzioni:\n  - "Use Sie."\n', encoding='utf-8')
    testo = prompt.build_system_prompt(source='ENG_US', destination='GER_DE')
    assert 'HOW TO WRITE' not in testo and 'Use Sie.' in testo


def test_regole_it_completo_non_viene_toccato(monkeypatch, tmp_path):
    f = tmp_path / 'regole_it.yaml'
    f.write_text('istruzioni:\n  - "Regola mia."\n', encoding='utf-8')
    monkeypatch.setattr(prompt, 'RULES_FILE', 'regole_it.yaml')
    testo = prompt.build_system_prompt(str(f), 'ENG_US', 'ITA_IT')
    assert 'Regola mia.' in testo and 'HOW TO WRITE' not in testo


# --- errori nei file --------------------------------------------------------------------------------------------------

def test_errore_nelle_regole_con_la_riga(monkeypatch, tmp_path):
    senza_file(monkeypatch, tmp_path)
    assert prompt.problems('GER_DE') == []                               # nessun file: niente da dire
    f = tmp_path / 'regole.yaml'
    f.write_text('lingua_destinazione: GER_DE\nistruzioni:\n  - "ok"\n\t- "tab"\n', encoding='utf-8')
    (p,) = prompt.problems('GER_DE')
    assert 'regole.yaml has an error at line 4' in p and 'default rules' in p
    f.write_text('lingua_destinazione: POR_BR\nistruzioni: "una sola"\nerrori:\n  - {nome: x, cerca: "("}\n', encoding='utf-8')
    problemi = '\n'.join(prompt.problems('GER_DE'))
    assert '"istruzioni" is not a list' in problemi and 'pattern "("' in problemi
    assert 'written for POR_BR, but you are translating into GER_DE' in problemi


def test_errore_nel_glossario_con_la_riga_e_niente_salvataggio(monkeypatch, tmp_path):
    senza_file(monkeypatch, tmp_path)
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from windows.glossary_dialog import GlossaryDialog
    f = tmp_path / 'glossario_utente.yaml'
    f.write_text('glossario:\n  - {en: Whim, it: Laune\n', encoding='utf-8')
    config.set_value('glossary', 'file', str(f))
    assert any('glossario_utente.yaml has an error at line' in p for p in prompt.problems('GER_DE'))
    d = GlossaryDialog()
    assert not d.btn_save.isEnabled() and 'has an error at line' in d.lbl_problem.text()
    f.write_text('glossario:\n  - {en: Whim, it: Laune}\n', encoding='utf-8')
    assert GlossaryDialog().btn_save.isEnabled() and glossary.user_problem() is None


def test_avviso_nella_finestra_di_traduzione(ollama, monkeypatch, tmp_path):
    senza_file(monkeypatch, tmp_path)
    ollama()
    (tmp_path / 'regole.yaml').write_text('a: [\n', encoding='utf-8')
    _td, d = apri_finestra(monkeypatch, [nuova_riga(1, 'x y')])
    d.showEvent(None)
    d.rb_all.setChecked(True)
    d.translate(from_scratch=True)
    aspetta(d)
    assert 'regole.yaml has an error at line' in d.edt_log.toPlainText()


def test_creare_le_regole_dal_modello(monkeypatch, tmp_path):
    modello = os.path.abspath('regole_modello.yaml')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(prompt, 'TEMPLATE_FILE', modello)
    f = prompt.create_user_rules('GER_DE')
    assert os.path.basename(f) == 'regole.yaml' and prompt.load_rules(f)['lingua_destinazione'] == 'GER_DE'
    open(f, 'w', encoding='utf-8').write('mio: 1\n')
    prompt.create_user_rules('GER_DE')
    assert open(f, encoding='utf-8').read() == 'mio: 1\n'                # mai riscritto


# --- interfaccia ------------------------------------------------------------------------------------------------------

def test_i_messaggi_dei_motori_seguono_la_lingua():
    from singletons.messages import msg
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    assert msg('Translation stopped.') == 'Traduzione interrotta.' and msg('error {}', 5) == 'errore 5'


def test_interfaccia_completa_in_tutte_le_lingue():
    """Ogni frase usata nel codice ha la traduzione in tutte le lingue, con gli stessi segnaposto {}."""
    import glob
    from engines import translation_file as tf
    from test_italian_coverage import phrases_in_code
    usate = set(phrases_in_code())
    for percorso in glob.glob(os.path.join('prefs', 'interface', '*.xml')):
        lingua = os.path.basename(percorso)
        if lingua == 'english.xml':
            continue
        righe = tf.read_file(percorso)[1]
        assert usate - {(r.context, r.source) for r in righe if r.translation.strip()} == set(), lingua
        assert [r.source for r in righe if tf.has_problem(r)] == [], lingua


def test_un_pulsante_spento_non_sembra_acceso():
    """Nel tema scuro i pulsanti spenti erano quasi bianchi: "Usa questo modello" sembrava da premere."""
    from PySide6.QtGui import QColor
    from themes import palettes
    provati = 0
    for tema in palettes.PALETTES.values():
        luce = lambda c: QColor(c).lightness()
        assert abs(luce(tema.BUTTON_DISABLED) - luce(tema.WINDOW)) < 40, tema.NAME
        provati += 1
    assert provati >= 6
