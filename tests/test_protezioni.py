# -*- coding: utf-8 -*-
"""Il lavoro non si perde: salvataggi sicuri, copia di recupero, tetto di spesa."""

import builtins
import json
import os

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication, QMessageBox

import engines
from engines import review, spending
from engines.ai_base import AiEngine, Completion
from packer.dbpf import DbpfPackage
from singletons.config import config
from singletons.state import app_state
from singletons.undo import undo
from storages import recovery as modulo
from storages.dictionaries import DictionariesStorage
from storages.packages import PackagesStorage
from storages.recovery import recovery
from test_assistente import distruggi, prepara_stato
from test_open_languages import crea
from utils import script_scan
from utils.constants import FLAG_TRANSLATED, FLAG_UNVALIDATED
from utils.safe_write import replacing

SI, NO = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No


@pytest.fixture
def mondo(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(modulo, 'FOLDER', str(tmp_path / 'recupero'))
    monkeypatch.setattr(config, 'save', lambda: None)
    monkeypatch.setattr(script_scan, 'DONE_FILE', str(tmp_path / 'script_done.json'))
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')
    config.set_value('update', 'check', False)
    recovery.restart()
    prepara_stato()
    app_state.dictionaries_storage.directory = str(tmp_path / 'dizionari')
    mod = crea(str(tmp_path / 'mod.package'), {'ENG_US': {1: 'Hello', 2: 'Bye', 3: 'Open'}})
    yield app, mod, tmp_path
    undo.clean()
    recovery.restart()
    app_state.set_current_package(None)                   # lo stato globale non deve restare per i test dopo
    app_state.set_current_instance(0)
    prepara_stato()


def apri(mod):
    s = app_state.packages_storage
    s.load([mod])
    app_state.set_current_package(s.packages[0].key)
    return s


def traduci(riga, testo):
    undo.wrap(riga)
    riga.translate, riga.flag = testo, FLAG_TRANSLATED
    undo.commit()


def disco_pieno(*a, **k):
    raise OSError(28, 'disco pieno')


def crollo():
    """Come un programma interrotto: il file resta, il blocco no."""
    r = recovery
    r._Recovery__file.close()
    r._Recovery__guard.unlock()
    r._Recovery__file = r._Recovery__guard = None
    r._Recovery__known = {}
    undo.clean()
    prepara_stato()


# --- salvataggi ---------------------------------------------------------------------------------------------------

def test_scrittura_interrotta_lascia_il_file_di_prima(tmp_path):
    p = tmp_path / 'a.txt'
    p.write_bytes(b'prima')
    with pytest.raises(OSError):
        with replacing(str(p)) as tmp:
            open(tmp, 'wb').write(b'met')
            disco_pieno()
    assert p.read_bytes() == b'prima' and os.listdir(tmp_path) == ['a.txt']


def test_dizionario_mai_a_zero_e_copia_di_prima(mondo, monkeypatch):
    _app, mod, tmp = mondo
    s, d = apri(mod), app_state.dictionaries_storage
    traduci(s.items()[0], 'Ciao')
    d.save()
    percorso = os.path.join(d.directory, 'mod.dct')
    prima = open(percorso, 'rb').read()
    assert os.listdir(d.directory) == ['mod.dct']

    from utils import safe_write
    with monkeypatch.context() as m:
        m.setattr(safe_write.os, 'fsync', disco_pieno)
        with pytest.raises(OSError):
            d.save(force=True)
    assert open(percorso, 'rb').read() == prima and os.listdir(d.directory) == ['mod.dct']

    traduci(s.items()[1], 'Addio')
    d.save()
    assert open(percorso + '.bak', 'rb').read() == prima
    assert [v[1:3] for v in d.read_file(percorso)[1]] == [['Hello', 'Ciao'], ['Bye', 'Addio']]

    open(percorso, 'wb').close()                                  # rovinato: non prende il posto della copia buona
    d.save(force=True)
    assert open(percorso + '.bak', 'rb').read() == prima and d.read_file(percorso)
    nuovo = DictionariesStorage()
    nuovo.directory = d.directory
    nuovo.load()                                                  # la copia non viene letta come un altro dizionario
    assert nuovo.damaged == [] and len(nuovo.search(sid=1)) == 1


@pytest.mark.parametrize('copia', [True, False])
def test_finalizzare_piu_volte_conserva_l_originale(mondo, copia):
    _app, mod, _tmp = mondo
    config.set_value('save', 'backup', copia)
    originale = open(mod, 'rb').read()
    s = apri(mod)
    versioni = []
    for testo in ('Uno', 'Due', 'Tre'):
        s.items()[0].translate = testo
        s.packages[0].finalize()
        versioni.append(open(mod, 'rb').read())
        assert s.read_package(mod)[1] == testo
    if copia:
        assert open(mod + '.backup', 'rb').read() == originale
        assert open(mod + '.previous.backup', 'rb').read() == versioni[1]
    else:
        assert not os.path.exists(mod + '.backup')
    assert not os.path.exists(mod + '.tmp')


@pytest.mark.parametrize('azione', ['finalize', 'save'])
def test_errore_a_meta_non_tocca_il_mod(mondo, monkeypatch, azione):
    _app, mod, _tmp = mondo
    s = apri(mod)
    prima = open(mod, 'rb').read()
    monkeypatch.setattr(DbpfPackage, 'put', disco_pieno)
    with pytest.raises(OSError):
        s.packages[0].finalize() if azione == 'finalize' else s.save(mod)
    assert open(mod, 'rb').read() == prima and not os.path.exists(mod + '.tmp')


# --- copia di recupero --------------------------------------------------------------------------------------------

@pytest.fixture
def finestra(mondo):
    from windows.main_window import MainWindow
    w = MainWindow()
    yield (w,) + mondo
    app_state.packages_storage.modify(False)
    distruggi(w)


def rispondi(monkeypatch, risposta):
    domande = []
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: domande.append(a[2]) or risposta))
    monkeypatch.setattr(QMessageBox, 'information', staticmethod(lambda *a, **k: domande.append(a[2])))
    return domande


def test_dopo_un_interruzione_si_riprende(finestra, monkeypatch):
    w, _app, mod, _tmp = finestra
    s = apri(mod)
    traduci(s.items()[0], 'Sbagliato')
    traduci(s.items()[0], 'Ciao è')
    traduci(s.items()[1], 'Addio')
    undo.restore()                                                # annullata: nemmeno il recupero la rimette
    crollo()
    with open(os.path.join(modulo.FOLDER, os.listdir(modulo.FOLDER)[0]), 'a', encoding='utf-8') as fp:
        fp.write('{"key": "mezza ri')                             # l'ultima riga spezzata si salta
    app_state.packages_storage.signals.loaded.connect(lambda k: app_state.set_current_package(k[0]))
    domande = rispondi(monkeypatch, SI)
    w.offer_recovery()
    s = app_state.packages_storage
    assert 'mod.package' in domande[0] and len(domande) == 2
    assert [i.translate for i in s.items()] == ['Ciao è', 'Bye', 'Open']
    assert s.items()[0].flag == FLAG_TRANSLATED and s.items()[1].flag == FLAG_UNVALIDATED and s.modified
    crollo()                                                      # si interrompe di nuovo: c'e' ancora tutto
    assert [r.translate for r in modulo.orphans()[0].files[mod]][0] == 'Ciao è'


def test_se_dico_no_la_copia_resta_da_parte(finestra, monkeypatch):
    w, _app, mod, _tmp = finestra
    traduci(apri(mod).items()[0], 'Ciao')
    crollo()
    rispondi(monkeypatch, NO)
    w.offer_recovery()
    da_parte = [f for f in os.listdir(modulo.FOLDER) if f.endswith('.old')]
    assert len(da_parte) == 1 and app_state.packages_storage.packages == [] and modulo.orphans() == []
    vecchio = os.path.join(modulo.FOLDER, da_parte[0])
    os.utime(vecchio, (1, 1))
    modulo.orphans()
    assert not os.path.exists(vecchio)


def test_mod_cambiato_o_sparito_lo_dice(finestra, monkeypatch):
    w, _app, mod, tmp = finestra
    s = apri(mod)
    for riga in list(s.items())[:2]:
        traduci(riga, 'X')
    crollo()
    crea(mod, {'ENG_US': {1: 'Hello', 2: 'Bye bye'}})
    domande = rispondi(monkeypatch, SI)
    w.offer_recovery()
    assert domande[-1].startswith('1 rows recovered') and '1 rows could not' in domande[-1]
    assert any(f.endswith('.old') for f in os.listdir(modulo.FOLDER))


def test_un_altro_lingo_aperto_non_si_tocca(mondo):
    _app, mod, _tmp = mondo
    traduci(apri(mod).items()[0], 'Ciao')
    assert modulo.orphans() == [] and len(os.listdir(modulo.FOLDER)) == 2


def test_salvato_o_chiuso_bene_non_propone_niente(finestra, monkeypatch):
    w, _app, mod, _tmp = finestra
    s = apri(mod)
    traduci(s.items()[0], 'Ciao')
    app_state.dictionaries_storage.save()
    crollo()
    assert modulo.orphans() == [] and os.listdir(modulo.FOLDER) == []
    s = apri(mod)
    traduci(s.items()[0], 'Ciao')
    domande = rispondi(monkeypatch, NO)
    w.action_exit.trigger()                                       # File > Esci chiede, come la X
    assert len(domande) == 1 and os.listdir(modulo.FOLDER) == []


def test_aprire_un_altro_file_chiede_prima(finestra, monkeypatch):
    import windows.main_window as mw
    w, _app, mod, _tmp = finestra
    s = apri(mod)
    traduci(s.items()[0], 'Ciao')
    monkeypatch.setattr(mw, 'open_supported', lambda *a: mod)
    domande = rispondi(monkeypatch, QMessageBox.StandardButton.Cancel)
    w.load_file()
    assert len(domande) == 1 and s.items()[0].translate == 'Ciao'


def test_cartella_non_scrivibile_non_ferma_il_lavoro(mondo, monkeypatch):
    _app, mod, _tmp = mondo
    monkeypatch.setattr(modulo.os, 'makedirs', disco_pieno)
    riga = apri(mod).items()[0]
    traduci(riga, 'Ciao')
    assert riga.translate == 'Ciao' and app_state.packages_storage.modified


# --- tetto di spesa -----------------------------------------------------------------------------------------------

class Costoso(AiEngine):
    name = 'Costoso'
    paid = True
    price = spending.Price(0, 1000)              # mille token di risposta = 1 dollaro
    group_items = 1

    def __init__(self):
        self.chiamate = 0

    def complete(self, system_prompt, user_message):
        self.chiamate += 1
        return Completion(200, json.dumps({k: 'IT ' + str(v) for k, v in json.loads(user_message).items()}), 10, 1000, 'stop')


def finestra_traduzione(mod, motore, monkeypatch):
    from windows.translate_dialog import TranslateDialog
    s = apri(mod)
    monkeypatch.setattr(engines, 'get_engine', lambda nome: motore)
    monkeypatch.setattr(app_state, 'tableview', type('T', (), {'refresh': lambda s: None})(), raising=False)
    d = TranslateDialog()
    d.rb_all.setChecked(True)
    d.translate(from_scratch=True)
    d._TranslateDialog__pool.waitForDone(10000)
    for _ in range(3):
        QCoreApplication.processEvents()
    return s, d


def test_si_ferma_prima_del_tetto_e_tiene_le_righe_fatte(mondo, monkeypatch):
    from engines import http
    config.set_value('ai', 'budget', '2.50')
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: SI))
    motore = Costoso()
    s, d = finestra_traduzione(mondo[1], motore, monkeypatch)
    assert motore.chiamate == 2 and [i.translate for i in s.items()] == ['IT Hello', 'IT Bye', 'Open']
    testo = d.edt_log.toPlainText()
    assert 'Spending limit reached' in testo and 'Spent: about 2.00 $' in testo
    assert not d.busy and not http.cancel_event.is_set() and spending._active == []
    crollo()                                                      # le righe del gruppo erano gia' nella copia di recupero
    assert len(modulo.orphans()[0].files[mondo[1]]) == 2


def test_senza_tetto_traduce_tutto(mondo, monkeypatch):
    config.set_value('ai', 'budget', '0')
    monkeypatch.setattr(QMessageBox, 'question', staticmethod(lambda *a, **k: SI))
    motore = Costoso()
    finestra_traduzione(mondo[1], motore, monkeypatch)
    assert motore.chiamate == 3


def test_se_dico_no_non_cambia_niente(mondo, monkeypatch):
    domande = rispondi(monkeypatch, NO)
    motore = Costoso()
    s, _d = finestra_traduzione(mondo[1], motore, monkeypatch)
    assert motore.chiamate == 0 and not s.modified and len(domande) == 1
    assert 'Estimated cost' in domande[0] and '5.00 $' in domande[0]


def test_gratuito_non_chiede_e_prezzo_ignoto_lo_dice(mondo, monkeypatch):
    from windows.spending_question import agree
    domande = rispondi(monkeypatch, SI)
    motore = Costoso()
    motore.paid = False
    assert agree(None, motore, ['a'] * 100) == (True, 0.0) and domande == []
    motore.paid, motore.price = True, None
    assert agree(None, motore, ['a'] * 3)[0] and domande == []
    assert agree(None, motore, ['a'] * 100)[0] and 'does not know the price' in domande[0]
    motore.by_characters = True
    assert agree(None, motore, ['abc'] * 100)[0] and '300 characters' in domande[1]


def test_riserva_a_pagamento_senza_prezzo_avvisa(mondo, monkeypatch):
    from windows.spending_question import agree
    domande = rispondi(monkeypatch, NO)
    locale, riserva = Costoso(), Costoso()
    locale.paid, riserva.price = False, None
    assert agree(None, locale, ['a'] * 100, reserve=riserva) == (False, 0.0)
    assert 'fallback engine Costoso' in domande[0] and 'rows will be sent' not in domande[0]
    assert agree(None, locale, ['a'] * 3, reserve=riserva)[0] and len(domande) == 1      # poche righe: non disturba
    riserva.price = spending.Price(1, 1)                                                 # prezzo noto: ci pensa il tetto
    assert agree(None, locale, ['a'] * 100, reserve=riserva)[0] and len(domande) == 1
    riserva.by_characters = True                                                         # DeepL a pagamento
    assert not agree(None, locale, ['a'] * 100, reserve=riserva)[0]


def test_la_traduzione_guarda_anche_la_riserva(mondo, monkeypatch):
    from windows import translate_dialog
    domande = rispondi(monkeypatch, NO)
    monkeypatch.setattr('windows.spending_question.ASK_ROWS', 2)
    motore, riserva = Costoso(), Costoso()
    motore.paid, riserva.price = False, None
    monkeypatch.setattr(translate_dialog.fallback, 'usable_engine', lambda nome: riserva)
    s, _d = finestra_traduzione(mondo[1], motore, monkeypatch)
    assert len(domande) == 1 and motore.chiamate == 0 and not s.modified


def test_impostazioni_mai_perse(tmp_path, monkeypatch):
    from singletons.config import ConfigManager
    from utils import safe_write
    (tmp_path / 'prefs').mkdir()
    monkeypatch.chdir(tmp_path)
    c = ConfigManager()
    c.set_value('translation', 'destination', 'ITA_IT')
    c.save()
    prima = (tmp_path / 'prefs' / 'config.xml').read_bytes()
    c.set_value('translation', 'destination', 'FRE_FR')
    with monkeypatch.context() as m:
        m.setattr(safe_write.os, 'fsync', disco_pieno)
        with pytest.raises(OSError):
            c.save()
    assert (tmp_path / 'prefs' / 'config.xml').read_bytes() == prima and os.listdir(tmp_path / 'prefs') == ['config.xml']
    c.save()
    assert ConfigManager().value('translation', 'destination') == 'FRE_FR'


def test_anche_la_revisione_si_ferma(mondo):
    config.set_value('ai', 'budget', '1.50')
    conto = spending.start()
    try:
        motore = Costoso()
        r = review.review_pairs(motore, [('a b', 'c'), ('d e', 'f'), ('g h', 'i')], 'x', max_pairs=1)
        assert motore.chiamate == 1 and 'Spending limit' in r.stopped
    finally:
        spending.finish(conto)


def test_quali_servizi_sono_a_pagamento():
    from engines import credentials
    ia, claude, deepl = (engines.ENGINES[n] for n in ('openai-compatibile', 'claude', 'deepl'))
    assert ia.paid and ia.price == spending.Price(0.30, 1.20)     # deepseek-flash, il modello predefinito
    config.set_value('ai_openai', 'model', 'sconosciuto')
    assert ia.price is None
    config.set_value('ai_openai', 'price_in', '1,5')
    assert ia.price == spending.Price(1.5, 0)
    config.set_value('ai_openai', 'model', 'qualcosa:free')
    assert not ia.paid
    config.set_value('ai_openai', 'base_url', 'http://localhost:11434/v1')
    config.set_value('ai_openai', 'model', 'gemma')
    assert not ia.paid
    assert claude.paid and claude.price == spending.Price(2, 10)
    assert spending.list_price('claude-haiku-4-5-20251001') == spending.Price(1, 5) and spending.list_price('claude-opus-9') is None
    assert not engines.ENGINES['google'].paid and not deepl.paid
    credentials.set_key(credentials.KEY_DEEPL, 'abc')
    assert deepl.paid
    credentials.set_key(credentials.KEY_DEEPL, 'abc:fx')
    assert not deepl.paid


def test_le_frasi_nuove_ci_sono_in_tutte_le_lingue():
    from engines import translation_file as tf
    import glob
    import re
    nuove = set()
    for f in ('windows/spending_question.py', 'windows/main_window.py', 'windows/ai_settings_tab.py', 'engines/spending.py'):
        for pezzi in re.findall(r"\b(?:t|msg)\(\s*((?:'[^'\n]*'\s*)+)[,)]", open(f, encoding='utf-8').read()):
            nuove.add(''.join(re.findall(r"'([^'\n]*)'", pezzi)))
    nuove = {n for n in nuove if re.search('recover|harges by|Estimated cost|spending limit|Spending limit reached|per million', n)}
    assert len(nuove) >= 8
    for f in glob.glob('prefs/interface/*.xml'):
        righe = {r.source: r for r in tf.read_file(f)[1]}
        for n in nuove:
            assert n in righe and not tf.has_problem(righe[n]), (f, n)
            assert righe[n].translation.strip() or f.endswith('english.xml'), (f, n)


def test_deepseek_nome_nuovo_e_ragionamento_spento(mondo, monkeypatch):
    from engines import ai_config, credentials, openai_compat
    from windows.ai_settings_tab import AiSettingsTab
    inviati = []

    class Risposta:
        status_code = 200

        def json(self):
            return {'choices': [{'message': {'content': '{}'}, 'finish_reason': 'stop'}], 'usage': {}}

    monkeypatch.setattr(openai_compat, 'post_json_with_retry', lambda url, body, *a, **k: inviati.append(body) or (Risposta(), None))
    credentials.set_key(credentials.KEY_OPENAI, 'k')
    motore = engines.ENGINES['openai-compatibile']
    assert ai_config.openai_settings()['model'] == ai_config.preset_by_id('deepseek').model == 'deepseek-flash'

    config.set_value('ai_openai', 'model', 'deepseek-chat')                  # salvato da una versione di prima
    assert AiSettingsTab().txt_model.text() == 'deepseek-flash'
    motore.complete('S', '{}')
    config.set_value('ai_openai', 'model', 'deepseek-v4-pro')                # scelto dall'utente: non si tocca
    motore.complete('S', '{}')
    config.set_value('ai_openai', 'base_url', 'https://altro.example/v1')    # un altro servizio puo' averlo ancora
    config.set_value('ai_openai', 'model', 'deepseek-chat')
    motore.complete('S', '{}')
    assert [(b['model'], b.get('thinking')) for b in inviati] == [
        ('deepseek-flash', {'type': 'disabled'}), ('deepseek-v4-pro', None), ('deepseek-chat', None)]
