# -*- coding: utf-8 -*-
"""Filtro delle righe segnalate da 'Controlla traduzioni' e messaggi quando un filtro non trova nulla."""

import glob
import os
import xml.etree.ElementTree as ET

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QMessageBox

from singletons.config import config
from singletons.interface import interface
from singletons.rule_issues import rule_issues
from singletons.state import app_state
from singletons.undo import undo
from utils.constants import FLAG_TRANSLATED, FLAG_UNVALIDATED, FLAG_VALIDATED

from test_open_languages import crea

TESTI = {1: 'One day', 2: 'Hi {0.SimFirstName}', 3: 'Bye {0.SimFirstName}', 4: 'Good night', 5: 'Not done'}
TRADOTTI = {1: 'Un giorno', 2: 'Ciao', 3: 'Addio', 4: 'Buonanotte'}          # la 2 e la 3 perdono il segnaposto


@pytest.fixture
def aperto(tmp_path):
    app = QApplication.instance() or QApplication([])
    from storages.dictionaries import DictionariesStorage
    from storages.packages import PackagesStorage
    from windows.main_window import MainWindow
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    app_state.dictionaries_storage.loaded = True
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')
    config.set_value('view', 'focus', False)
    config.set_value('dictionaries', 'dictpath', str(tmp_path))
    rule_issues.clear()
    undo.clean()
    w = MainWindow()
    app_state.packages_storage.load(crea(tmp_path / 'segnalate.package', {'ENG_US': TESTI, 'ITA_IT': TRADOTTI}))
    for item in app_state.packages_storage.items():
        if item.id != 5:
            item.flag = FLAG_VALIDATED if item.id == 3 else FLAG_TRANSLATED
    w.show()
    aspetta(app, w)
    yield app, w
    rule_issues.clear()
    undo.clean()
    w.hide()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def aspetta(app, w):
    """Lascia finire il conteggio in secondo piano e il ritardo del filtro."""
    from PySide6.QtTest import QTest
    QTest.qWait(160)


def viste():
    return [i.id for i in app_state.packages_storage.model.filtered]


def controlla(w, monkeypatch, premi=False):
    visti = []

    def finto(box):
        visti.append(box)
        if premi:
            [b for b in box.buttons() if b.text() == 'Mostra solo le righe segnalate'][0].click()
    monkeypatch.setattr(QMessageBox, 'exec', finto)
    w.check_translations()
    return visti[0]


def test_dal_messaggio_del_controllo_alle_sole_righe_segnalate_e_ritorno(aperto, monkeypatch):
    app, w = aperto
    controlla(w, monkeypatch, premi=True)
    assert viste() == [2, 3]                                       # anche se hanno stati diversi
    assert w.toolbar.filter_issues.isChecked() and w.toolbar.filter_issues.text() == 'Segnalate (2)'
    assert w.filterbar.isVisible() and w.filterbar.label.text() == 'Stai vedendo solo le righe segnalate: 2 di 5.'
    assert not w.toolbar.filter_validate_0.isEnabled()
    w.filterbar.button.click()
    assert viste() == [1, 2, 3, 4, 5] and not w.filterbar.isVisible()
    assert not w.toolbar.filter_issues.isChecked() and w.toolbar.filter_validate_0.isEnabled()


def test_pulsante_segnalate_sopra_la_tabella(aperto, monkeypatch):
    app, w = aperto
    controlla(w, monkeypatch)
    assert viste() == [1, 2, 3, 4, 5]                              # OK: resta tutto com'era
    w.toolbar.filter_issues.trigger()
    aspetta(app, w)
    assert viste() == [2, 3]
    w.toolbar.filter_issues.trigger()
    aspetta(app, w)
    assert viste() == [1, 2, 3, 4, 5]


def test_la_riga_corretta_esce_dall_elenco_e_annulla_la_riporta(aperto, monkeypatch):
    from windows.edit_dialog import commit_translation
    app, w = aperto
    controlla(w, monkeypatch, premi=True)
    w.tableview.selectRow(0)
    due, tre = app_state.packages_storage.model.filtered
    commit_translation(due, 'Ciao {0.SimFirstName}', '', due.translate)
    aspetta(app, w)
    assert viste() == [3] and w.toolbar.filter_issues.text() == 'Segnalate (1)'
    assert w.tableview.selected_item() is tre                      # resta scelta la riga che ne ha preso il posto
    undo.restore()
    aspetta(app, w)
    assert viste() == [2, 3] and w.tableview.selected_item() is tre

    w.tableview.selectAll()
    w.validate_selected(FLAG_VALIDATED)                            # vanno bene cosi': non c'e' piu' nulla da vedere
    aspetta(app, w)
    assert viste() == [1, 2, 3, 4, 5] and not w.toolbar.filter_issues.isChecked()
    assert w.filterbar.isVisible() and w.filterbar.label.text().startswith('Nessuna riga segnalata rimasta')
    w.filterbar.button.click()
    assert not w.filterbar.isVisible()


def test_riga_azzerata_non_resta_segnalata(aperto, monkeypatch):
    app, w = aperto
    controlla(w, monkeypatch, premi=True)
    w.tableview.selectRow(0)
    w.validate_selected(FLAG_UNVALIDATED)
    aspetta(app, w)
    assert viste() == [3]


def test_segnalate_senza_controllo_spiega_cosa_fare(aperto):
    app, w = aperto
    w.toolbar.filter_issues.trigger()
    aspetta(app, w)
    assert viste() == [1, 2, 3, 4, 5] and not w.toolbar.filter_issues.isChecked()
    assert w.filterbar.label.text() == 'Non ci sono righe segnalate. Usa "Controlla traduzioni" per cercare i problemi.'


def test_stringhe_diverse(aperto, monkeypatch):
    app, w = aperto
    controlla(w, monkeypatch, premi=True)
    diverse = w.toolbar.filter_validate_4
    diverse.trigger()
    aspetta(app, w)
    assert viste() == [1, 2, 3, 4, 5] and not diverse.isChecked() and not w.toolbar.filter_issues.isChecked()
    assert w.filterbar.isVisible() and w.filterbar.label.text().startswith('Non ci sono stringhe diverse')

    app_state.packages_storage.items()[3].source_old = 'Night'      # l'originale e' cambiato rispetto al dizionario
    diverse.trigger()
    aspetta(app, w)
    assert viste() == [4] and w.filterbar.label.text() == 'Stai vedendo solo le stringhe diverse: 1 di 5.'
    w.toolbar.filter_issues.trigger()                              # uno alla volta
    aspetta(app, w)
    assert viste() == [2, 3] and not diverse.isChecked()


def test_nessuna_riga_con_i_filtri_attivi(aperto):
    app, w = aperto
    w.toolbar.edt_search.setText('zzz')
    w.update_proxy()
    assert viste() == [] and w.filterbar.label.text() == 'Nessuna riga corrisponde ai filtri attivi.'
    w.filterbar.button.click()
    assert viste() == [1, 2, 3, 4, 5] and w.toolbar.edt_search.text() == ''


def test_vista_focus_scorre_solo_le_segnalate(aperto, monkeypatch):
    app, w = aperto
    controlla(w, monkeypatch, premi=True)
    config.set_value('view', 'focus', True)
    w.focus_apply()
    w.tableview.selectRow(0)
    assert w.focuspanel.item.id == 2
    w.focuspanel.txt_translate.setPlainText('Ciao {0.SimFirstName}')
    w.focuspanel.btn_validate.click()
    aspetta(app, w)
    assert viste() == [3] and w.focuspanel.item.id == 3 and w.focuspanel.txt_translate.toPlainText() == 'Addio'


def test_chiudendo_il_file_le_segnalazioni_spariscono(aperto, monkeypatch):
    app, w = aperto
    controlla(w, monkeypatch, premi=True)
    app_state.packages_storage.close()
    aspetta(app, w)
    assert w.toolbar.filter_issues.text() == 'Segnalate (0)' and not w.filterbar.isVisible()


def test_testi_nuovi_in_ogni_lingua():
    for path in glob.glob('prefs/interface/*.xml'):
        testi = {(c.get('name'), s.findtext('source')): s.findtext('translation')
                 for c in ET.parse(path).getroot() for s in c}
        nuovi = [k for k in testi if k[0] == 'FilterBar'] + [('ToolBar', 'Flagged ({})'),
                                                             ('Messages', 'Show only the flagged rows')]
        assert len(nuovi) == 9
        for k in nuovi:
            assert path.endswith('english.xml') or (testi[k] and testi[k].count('{}') == k[1].count('{}')), (path, k)
