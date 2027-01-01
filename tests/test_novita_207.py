# -*- coding: utf-8 -*-
"""2.0.7: ricerca in tutte e due le colonne, pulsanti nuovi, chat di DeepSeek e guida al primo mod."""

import html
import re

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from singletons.config import config
from singletons.state import app_state
from storages.packages import PackagesStorage
from test_filtro_segnalate import aperto, aspetta  # noqa: F401
from utils import chat_file
from utils.constants import (FLAG_PROGRESS, FLAG_UNVALIDATED, FLAG_VALIDATED, SEARCH_IN_BOTH, SEARCH_IN_DESTINATION, SEARCH_IN_ID,
                             SEARCH_IN_SOURCE)


def visti(w):
    w.update_proxy()
    return sorted(i.id for i in app_state.packages_storage.model.filtered)


# --- ricerca ------------------------------------------------------------------------------------------------------------

def test_si_cerca_in_originale_e_in_traduzione(aperto):
    app, w = aperto
    box = w.toolbar
    assert box.cb_search.mode == SEARCH_IN_BOTH
    box.edt_search.setText('giorno')            # solo nella traduzione
    assert visti(w) == [1]
    box.edt_search.setText('one day')           # solo nell'originale
    assert visti(w) == [1]
    box.cb_search.setCurrentIndex(box.cb_search.findData(SEARCH_IN_SOURCE))
    box.edt_search.setText('giorno')
    assert visti(w) == []
    box.cb_search.setCurrentIndex(box.cb_search.findData(SEARCH_IN_DESTINATION))
    assert visti(w) == [1]
    box.cb_search.setCurrentIndex(box.cb_search.findData(SEARCH_IN_ID))
    box.edt_search.setText('4')
    assert visti(w) == [4]
    w.show_all_rows()
    assert box.cb_search.mode == SEARCH_IN_BOTH and visti(w) == [1, 2, 3, 4, 5]


def test_cambiare_colonna_rifa_la_ricerca(aperto):
    app, w = aperto
    w.toolbar.edt_search.setText('giorno')
    aspetta(app, w)
    w.toolbar.cb_search.setCurrentIndex(w.toolbar.cb_search.findData(SEARCH_IN_SOURCE))
    aspetta(app, w)
    assert app_state.packages_storage.model.filtered == []


# --- pulsanti -----------------------------------------------------------------------------------------------------------

def pulsante(w, action):
    return next(b for b, a in w.sidebar.buttons if a is action)


def test_chiudi_rosso_chiede_di_salvare(aperto, monkeypatch):
    app, w = aperto
    button = pulsante(w, w.action_close)
    assert button.isEnabled() and '#c62828' in button.styleSheet()
    app_state.packages_storage.packages[0].modify()
    risposte = [QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.No]
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: risposte.pop(0))
    button.click()
    assert app_state.packages_storage.enabled                      # annullato: il mod resta aperto
    button.click()
    assert not app_state.packages_storage.enabled and not risposte
    assert not button.isEnabled() and '#c62828' not in button.styleSheet()


def test_revisione_ai_nella_barra(aperto, monkeypatch):
    app, w = aperto
    aperte = []
    monkeypatch.setattr('windows.main_window.ReviewDialog', lambda parent: type('D', (), {
        'exec': lambda s: aperte.append(1), 'deleteLater': lambda s: None})())
    pulsante(w, w.action_ai_review).click()
    assert aperte == [1]
    assert pulsante(w, w.action_check_translations).isEnabled()


# --- chat ---------------------------------------------------------------------------------------------------------------

def rispondi(xml, traduci):
    """La risposta di una chat: riempie i Dest."""
    return re.sub(r'<Source>(.*?)</Source>(\s*)<Dest></Dest>',
                  lambda m: f'<Source>{m.group(1)}</Source>{m.group(2)}<Dest>{html.escape(traduci(html.unescape(m.group(1))), False)}</Dest>',
                  xml, flags=re.DOTALL)


def test_andata_e_ritorno(aperto, tmp_path):
    app, w = aperto
    items = app_state.packages_storage.items()
    paths = chat_file.write(chat_file.to_send(items), 'Il mio: mod?', folder=str(tmp_path / 'chat'))
    assert [p.rsplit('\\', 1)[-1].rsplit('/', 1)[-1] for p in paths] == ['Il mio_ mod_.xml']
    xml = open(paths[0], encoding='utf-8').read()
    rows = chat_file.read('Ecco il file:\n```xml\n' + rispondi(xml, lambda t: 'IT ' + t) + '\n```')
    found, strangers = chat_file.match(rows, items)
    assert strangers == 0 and found == {i.source: 'IT ' + i.source for i in items}
    assert PackagesStorage.read_xml(paths[0]) == {}                # non tradotto: l'importazione normale non svuota le righe


def test_risposta_disordinata():
    testo = ('<Table instance="0100000000000001" group="0">'
             '<String id="0000000a"><Source>a &lt;b&gt;x&lt;/b&gt;</Source><Dest>un <b>x</b></Dest></String>'          # tag non protetti
             '<String id="0000000b"><Source>q</Source><Dest>Q &amp;quot;a&amp;quot;\nb</Dest></String>'
             '<String id="0000000c"><Source>q</Source><Dest></Dest></String>'
             '<String id="0000000d"><Source>q</Source><Dest><![CDATA[<i>Z</i>]]></Dest></String>'
             '<String id="0000000e"><Source>rotta')
    assert [(r[1], r[3]) for r in chat_file.read(testo)] == [(10, 'un <b>x</b>'), (11, 'Q &quot;a&quot;\\nb'), (13, '<i>Z</i>')]
    assert chat_file.read(testo)[0][0] == 0x0100000000000001


def test_regole_da_incollare():
    config.set_value('translation', 'destination', 'ITA_IT')
    testo = chat_file.rules_text()
    assert 'KEEP EXACTLY AS IN THE ORIGINAL' in testo and '<Dest>' in testo
    assert 'OUTPUT FORMAT' not in testo and 'JSON' not in testo


def test_divisione_in_parti():
    class Riga:
        def __init__(self, n):
            self.source = 'x' * n
    righe = [Riga(5000) for _ in range(5)]
    assert [len(p) for p in chat_file.parts(righe, True)] == [2, 2, 1]
    assert [len(p) for p in chat_file.parts(righe)] == [5]
    assert chat_file.parts([], True) == []


@pytest.fixture
def finestra(aperto, monkeypatch, tmp_path):
    from windows import chat_dialog
    app, w = aperto
    aperti = []
    monkeypatch.setattr(chat_dialog, 'reveal_in_explorer', aperti.append)
    monkeypatch.setattr(chat_dialog.QDesktopServices, 'openUrl', lambda url: aperti.append(url.toString()))
    monkeypatch.setattr(chat_file, 'FOLDER', str(tmp_path / 'chat'))
    d = chat_dialog.ChatDialog(w)
    yield w, d, aperti
    d.close()
    d.deleteLater()


def test_finestra_chat(finestra):
    w, d, aperti = finestra
    items = {i.id: i for i in app_state.packages_storage.items()}
    assert d.rb_missing.isChecked() and len(d.rows()) == 1          # solo la 5 non e' tradotta
    d.rb_all.setChecked(True)
    d.prepare()
    assert len(d.paths) == 1 and aperti == [d.paths[0], 'https://chat.deepseek.com/']
    assert '<Dest>' in QApplication.clipboard().text()
    xml = open(d.paths[0], encoding='utf-8').read()
    traduzioni = {'One day': 'Un bel giorno', 'Hi {0.SimFirstName}': 'Il/La {0.SimFirstName}, ciao', 'Good night': 'Buona simName',
                  'Bye {0.SimFirstName}': 'Ciao {0.SimFirstName}', 'Not done': 'Non fatto'}
    d.bring_back([rispondi(xml, traduzioni.get)])
    assert items[1].translate == 'Un bel giorno' and items[1].flag == FLAG_VALIDATED
    assert items[2].translate == '{0.SimFirstName}, ciao'          # l'articolo doppio se ne va
    assert items[4].flag == FLAG_PROGRESS                          # parola inventata: da rivedere
    assert items[5].translate == 'Non fatto'
    assert items[3].translate == 'Addio'                           # gia' convalidata: non si tocca
    d.cb_validated.setChecked(True)
    d.bring_back([rispondi(xml, traduzioni.get)])
    assert items[3].translate == 'Ciao {0.SimFirstName}'
    w.undo_restore()
    assert items[3].translate == 'Addio'


def test_finestra_chat_file_sbagliato(finestra):
    w, d, _ = finestra
    prima = [i.translate for i in app_state.packages_storage.items()]
    d.bring_back(['ciao'])
    d.bring_back(['<Table instance="0000000000000009" group="0"><String id="00000001"><Source>Altro mod</Source><Dest>x</Dest></String>'])
    assert [i.translate for i in app_state.packages_storage.items()] == prima


# --- guida --------------------------------------------------------------------------------------------------------------

def test_guida_dall_inizio_alla_fine(aperto, tmp_path, monkeypatch):
    from windows import first_mod as fm
    app, w = aperto
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: QMessageBox.StandardButton.No)
    w.first_mod_end()
    w.action_close.trigger()
    w.action_first_mod.trigger()
    assert w.first_mod_step == fm.OPEN and w.guidebar.isVisible() and w.sidebar.alerted(w.action_load_file)
    premuti = []
    w.action_scan_mods.triggered.disconnect()
    w.action_scan_mods.triggered.connect(lambda: premuti.append('scan'))
    w.guidebar.buttons[1].click()
    assert premuti == ['scan']
    app_state.packages_storage.load(str(tmp_path / 'segnalate.package'))
    aspetta(app, w)
    assert w.first_mod_step == fm.TRANSLATE and w.sidebar.alerted(w.action_translate)
    assert not w.sidebar.alerted(w.action_load_file)
    item = next(i for i in app_state.packages_storage.items() if i.flag == FLAG_UNVALIDATED)
    item.translate, item.flag = 'Non fatto', FLAG_VALIDATED
    w.colorbar.resfesh()
    aspetta(app, w)
    assert w.first_mod_step == fm.SAVE
    w.guarded_write(str(tmp_path / 'x.package'), lambda: None)
    assert w.first_mod_step == fm.DONE and config.value('assistant', 'first_mod')
    w.guidebar.buttons[0].click()
    assert w.first_mod_step == fm.OFF and not w.guidebar.isVisible() and not w.sidebar.alerted(w.action_put_in_game)


@pytest.mark.parametrize('fatta, conosciuto, parte', [(False, False, True), (True, False, False), (False, True, False)])
def test_guida_solo_al_primo_avvio(aperto, fatta, conosciuto, parte):
    app, w = aperto
    w.first_mod_end()
    config.set_value('assistant', 'first_mod', fatta)
    config.set_value('assistant', 'met', conosciuto)
    w._FirstModMixin__checked = False
    w.first_mod_start()
    assert w.guidebar.isVisible() is parte
    w.guidebar.btn_skip.click()
    assert not w.guidebar.isVisible() and config.value('assistant', 'first_mod')
