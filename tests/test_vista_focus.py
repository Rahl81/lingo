# -*- coding: utf-8 -*-
"""Vista focus: una frase alla volta accanto all'elenco."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication

from singletons.config import config
from singletons.interface import interface
from singletons.rule_issues import rule_issues
from singletons.state import app_state
from storages.records import MainRecord
from utils.constants import FLAG_UNVALIDATED, FLAG_VALIDATED, FLAG_PROGRESS

from test_open_languages import crea


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def riga(source, translate, flag=FLAG_UNVALIDATED, id_=1):
    return MainRecord(0, id_, 7, 0, source, translate, flag, None, None, 'pkg', None, None, [], '')


def test_pannello_senza_riga_e_con_riga(app):
    from widgets.focus_panel import QFocusPanel
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    p = QFocusPanel()
    assert not p.btn_validate.isEnabled()
    assert p.lbl_status.text() == 'Scegli una riga per tradurla.'
    item = riga('Hello', 'Ciao')
    rule_issues.clear()
    p.set_item(item)
    assert p.btn_validate.isEnabled() and p.txt_original.toPlainText() == 'Hello' and p.txt_translate.toPlainText() == 'Ciao'
    assert not p.is_dirty()
    p.txt_translate.setPlainText('Salve')
    assert p.is_dirty() and p.text() == 'Salve'
    p.mark_clean()
    assert not p.is_dirty()
    p.set_item(None, '3 righe selezionate.')
    assert not p.btn_validate.isEnabled() and p.lbl_status.text() == '3 righe selezionate.'


def test_pulsanti_emettono_i_segnali(app):
    from widgets.focus_panel import QFocusPanel
    p = QFocusPanel()
    p.set_item(riga('Hello', 'Ciao'))
    visti = []
    p.validate_clicked.connect(lambda t, c: visti.append(('ok', t, c)))
    p.previous_clicked.connect(lambda: visti.append('prev'))
    p.skip_clicked.connect(lambda: visti.append('skip'))
    p.txt_translate.setPlainText('Salve')
    p.txt_comment.setText('nota')
    p.btn_validate.click(); p.btn_previous.click(); p.btn_skip.click()
    assert visti == [('ok', 'Salve', 'nota'), 'prev', 'skip']


def test_convalida_e_avanti_nella_finestra(app, tmp_path, monkeypatch):
    from storages.packages import PackagesStorage
    from storages.dictionaries import DictionariesStorage
    from windows.main_window import MainWindow

    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    path = crea(tmp_path / 'focus_ITA_IT.package', {'ENG_US': {101: 'One', 102: 'Two', 103: 'Three'}, 'ITA_IT': {}})
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')
    config.set_value('view', 'focus', True)

    w = MainWindow()
    app_state.dictionaries_storage.loaded = True
    app_state.packages_storage.load(path)
    app.processEvents()
    try:
        assert w.focus_enabled and not w.focuspanel.isHidden()
        w.tableview.selectRow(0)
        app.processEvents()
        primo = w.focuspanel.item
        assert primo is not None
        w.focuspanel.txt_translate.setPlainText('Uno')
        w.focuspanel.btn_validate.click()
        app.processEvents()
        assert primo.translate == 'Uno' and primo.flag == FLAG_VALIDATED
        secondo = w.focuspanel.item
        assert secondo is not None and secondo is not primo        # e' passato alla riga dopo

        # bozza: testo scritto e non convalidato resta come 'parziale' se si cambia riga
        w.focuspanel.txt_translate.setPlainText('Due (bozza)')
        w.focus_move(1)
        app.processEvents()
        assert secondo.translate == 'Due (bozza)' and secondo.flag == FLAG_PROGRESS

        # in fondo all'elenco non si esce
        w.focus_move(1)
        app.processEvents()
        assert w.focuspanel.lbl_status.text() == interface.text('FocusView', 'End of the list.')
    finally:
        w.deleteLater()
        config.set_value('view', 'focus', False)


def test_vista_focus_spenta_nasconde_il_pannello(app, monkeypatch):
    from storages.packages import PackagesStorage
    from storages.dictionaries import DictionariesStorage
    from windows.main_window import MainWindow
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    config.set_value('view', 'focus', False)
    w = MainWindow()
    try:
        assert not w.focus_enabled and w.focuspanel.isHidden() and not w.action_focus.isChecked()
        w.action_focus.setChecked(True)
        w.focus_toggle()
        assert config.value('view', 'focus') is True
        assert not w.focuspanel.isHidden()          # il pannello compare
        assert w.tableview.isColumnHidden(6)        # e l'elenco si restringe (colonna Traduzione nascosta)
        w.action_focus.setChecked(False)
        w.focus_toggle()
        assert w.focuspanel.isHidden() and not w.tableview.isColumnHidden(6)
    finally:
        config.set_value('view', 'focus', False)
        w.deleteLater()


def test_filtro_giallo_mostra_da_solo_le_righe_gialle(app, tmp_path):
    """Regressione (1.7.5): il filtro giallo si sommava ai filtri di stato e, con questi spenti, non mostrava nulla."""
    from storages.packages import PackagesStorage
    from storages.dictionaries import DictionariesStorage
    from windows.main_window import MainWindow

    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    path = crea(tmp_path / 'gialle_ITA_IT.package', {'ENG_US': {1: 'One', 2: 'Two', 3: 'Three'}, 'ITA_IT': {}})
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')
    config.set_value('view', 'focus', False)
    w = MainWindow()
    app_state.dictionaries_storage.loaded = True
    app_state.packages_storage.load(path)
    app.processEvents()
    try:
        items = app_state.packages_storage.model.items
        assert len(items) == 3
        items[1].translate_old = 'vecchia traduzione'
        items[1].flag = FLAG_VALIDATED               # gialla ma con stato "Convalidata"
        toolbar = w.toolbar
        for azione in (toolbar.filter_validate_0, toolbar.filter_validate_1,
                       toolbar.filter_validate_2, toolbar.filter_validate_3):
            azione.setChecked(False)                 # come nella schermata dell'utente: tutti gli stati spenti
        toolbar.filter_validate_4.setChecked(True)
        w.update_proxy()
        assert app_state.packages_storage.model.filtered == [items[1]]
        assert not toolbar.filter_validate_0.isEnabled()           # i filtri di stato sono disattivati

        toolbar.filter_validate_4.setChecked(False)
        w.update_proxy()
        assert toolbar.filter_validate_0.isEnabled()
        assert app_state.packages_storage.model.filtered == []     # senza il giallo valgono di nuovo i filtri di stato
        for azione in (toolbar.filter_validate_0, toolbar.filter_validate_1,
                       toolbar.filter_validate_2, toolbar.filter_validate_3):
            azione.setChecked(True)
        w.update_proxy()
        assert len(app_state.packages_storage.model.filtered) == 3
    finally:
        w.deleteLater()


def test_pulsante_chiudi_nell_intestazione(app, tmp_path):
    """Il pulsante rotondo con la X compare solo a file aperto e lo chiude."""
    from storages.packages import PackagesStorage
    from storages.dictionaries import DictionariesStorage
    from windows.main_window import MainWindow

    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    path = crea(tmp_path / 'chiudi_ITA_IT.package', {'ENG_US': {1: 'One'}, 'ITA_IT': {}})
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')
    w = MainWindow()
    app_state.dictionaries_storage.loaded = True
    w.show()
    app.processEvents()
    try:
        assert not w.headerbar.btn_close.isVisible()                   # nessun file: niente pulsante
        app_state.packages_storage.load(path)
        app.processEvents()
        assert app_state.packages_storage.enabled and w.headerbar.btn_close.isVisible()
        assert w.headerbar.btn_close.toolTip() == interface.text('MainWindow', 'Close')
        w.headerbar.btn_close.click()
        app.processEvents()
        assert not app_state.packages_storage.enabled and not w.headerbar.btn_close.isVisible()
    finally:
        w.deleteLater()
