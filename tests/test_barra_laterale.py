# -*- coding: utf-8 -*-
"""Barra laterale a icone, intestazione con il nome del file e icone vettoriali."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QWidget

from themes import palettes


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_ogni_icona_si_disegna_in_ogni_tema(app):
    from utils import icons
    for palette in palettes.PALETTES.values():
        for name in icons.ICONS:
            ic = icons.icon(name, palette=palette)
            image = ic.pixmap(22, 22).toImage()
            assert not ic.isNull()
            assert any(image.pixelColor(x, y).alpha() > 0 for x in range(image.width()) for y in range(image.height())), \
                f'{palette.NAME}/{name} vuota'


def test_pulsante_segue_l_azione(app):
    from widgets.sidebar import QSideBar
    parent = QWidget()
    action = QAction('Salva...', parent)
    action.setShortcut('Ctrl+S')
    bar = QSideBar(parent)
    button = bar.add_action(action, 'save')
    clicked = []
    action.triggered.connect(lambda: clicked.append(1))

    assert button.isEnabled() and button.toolTip() == 'Salva (Ctrl+S)'
    action.setEnabled(False)
    assert not button.isEnabled()
    action.setEnabled(True)
    action.setText('Salva come...')
    assert button.toolTip().startswith('Salva come')
    button.click()
    assert clicked == [1]


def test_barra_laterale_della_finestra_ha_le_azioni_giuste(app):
    from PySide6.QtWidgets import QMainWindow
    from windows.ui.main_window import Ui_MainWindow
    w = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(w)
    azioni = [a for _b, a in ui.sidebar.buttons]
    assert [m for _b, m in ui.sidebar.menu_buttons] == [ui.menu_all, ui.menu_help]
    assert azioni == [ui.action_load_file, ui.action_save, ui.action_translate, ui.action_check_translations,
                      ui.action_scan_mods, ui.action_glossary, ui.action_focus, ui.action_options,
                      ui.action_check_updates, ui.action_donate]
    # le azioni disattivate (nessun file) lo sono anche nella barra
    stati = {a: b.isEnabled() for b, a in ui.sidebar.buttons}
    assert stati[ui.action_save] is False and stati[ui.action_load_file] is True
    w.deleteLater()


def test_intestazione(app):
    from singletons.config import config
    from singletons.interface import interface
    from widgets.headerbar import QHeaderBar
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    header = QHeaderBar()
    assert header.lbl_title.text() == 'Nessun file aperto' and header.lbl_counts.text() == ''
    header.set_title('Mod_ITA_IT.package')
    header.set_counts(60, 20, 10, 10)
    assert header.lbl_title.text() == 'Mod_ITA_IT.package'
    assert header.lbl_counts.text() == '80 di 100 stringhe (80%)'
    assert header.progress.value() == 800
    header.set_title('x', 3)
    assert header.lbl_title.text() == '3 file aperti'
    header.set_counts(0, 0, 0, 0)
    assert header.progress.value() == 0           # nessuna divisione per zero


def test_nome_pulito_senza_prefisso():
    from windows.main_window import clean_name
    assert clean_name('[f146ce9a] DeviousDesires_ITA_IT.package') == 'DeviousDesires_ITA_IT.package'
    assert clean_name('C:/mods/Altro.package') == 'Altro.package'
    assert clean_name(None) == ''


@pytest.mark.parametrize('altezza', [640, 900])
def test_intestazione_non_si_prende_lo_spazio_della_tabella(app, altezza):
    """Regressione (1.7.3): con la finestra alta l'intestazione si allargava e la tabella restava schiacciata."""
    from storages.packages import PackagesStorage
    from storages.dictionaries import DictionariesStorage
    from singletons.state import app_state
    from windows.main_window import MainWindow
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    w = MainWindow()
    try:
        w.resize(1125, altezza)
        w.show()
        app.processEvents()
        assert w.headerbar.height() <= 60, w.headerbar.height()
        assert w.splitter.height() >= altezza - 300, (w.splitter.height(), altezza)
    finally:
        w.close()
        w.deleteLater()


def test_barra_compatta_ed_estesa(app):
    from PySide6.QtWidgets import QMainWindow
    from windows.ui.main_window import Ui_MainWindow
    from widgets.sidebar import WIDTH_COMPACT, WIDTH_WIDE
    w = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(w)
    bar = ui.sidebar
    ui.action_load_file.setText('Apri file...')
    bar.set_wide(False)
    cambi = []
    bar.wide_toggled.connect(cambi.append)
    assert bar.width() == WIDTH_COMPACT
    assert all(b.text() == '' for b, _a in bar.buttons)
    bar.toggle_button.click()                         # il pulsante in alto la allarga
    assert bar.wide and bar.width() == WIDTH_WIDE and cambi == [True]
    assert bar.buttons[0][0].text().strip() == 'Apri File'
    bar.toggle_button.click()
    assert not bar.wide and cambi == [True, False] and bar.buttons[0][0].text() == ''
    assert bar.buttons[0][0].toolTip().startswith('Apri file')      # compatta: la scritta resta nel suggerimento


def test_finestra_barra_dei_menu_nascondibile_e_senza_pulsante_scansione(app):
    from storages.packages import PackagesStorage
    from storages.dictionaries import DictionariesStorage
    from singletons.config import config
    from singletons.state import app_state
    from windows.main_window import MainWindow
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    config.set_value('view', 'menubar_shown', True)
    config.set_value('view', 'sidebar_wide', False)
    w = MainWindow()
    assert config.DEFAULTS['view']['menubar_shown'] is False          # di partenza nascosta
    try:
        assert not hasattr(w, 'btn_scan_corner')                   # il pulsante in alto a destra non c'e' piu'
        w.show()
        assert w.menubar.isVisible() and w.action_menubar.isChecked()
        w.action_menubar.setChecked(False)
        w.menubar_toggle()
        assert not w.menubar.isVisible() and config.value('view', 'menubar_shown') is False
        # senza barra dei menu le scorciatoie restano valide (le azioni sono agganciate alla finestra)
        assert w.action_focus in w.actions() and w.action_save in w.actions()
        w.sidebar.toggle_button.click()
        assert config.value('view', 'sidebar_wide') is True
        # menu Aiuto e menu generale sono raggiungibili dalla barra
        assert len(w.menu_all.actions()) == 7 and w.action_menubar in w.menu_all.actions()
    finally:
        config.set_value('view', 'menubar_shown', False)
        config.set_value('view', 'sidebar_wide', False)
        w.close()
        w.deleteLater()


def test_barra_estesa_a_finestra_aperta_ha_i_pulsanti_larghi(app):
    """Regressione (1.7.6): allargando la barra con la finestra gia' visibile i pulsanti restavano stretti e i testi tagliati."""
    from PySide6.QtWidgets import QMainWindow
    from windows.ui.main_window import Ui_MainWindow
    from widgets.sidebar import WIDTH_WIDE
    w = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(w)
    ui.action_load_file.setText('Carica File')
    w.resize(900, 600)
    w.show()
    app.processEvents()
    bar = ui.sidebar
    assert bar.buttons[0][0].width() < 60
    bar.toggle_button.click()
    app.processEvents()
    assert bar.width() == WIDTH_WIDE
    assert bar.buttons[0][0].width() > 150, bar.buttons[0][0].width()
    bar.toggle_button.click()
    app.processEvents()
    assert bar.buttons[0][0].width() < 60
    w.close()


def test_icone_dei_filtri_in_ogni_tema(app):
    """Ogni icona dei filtri si disegna, spenta e accesa, in ogni tema; accesa e' piu' marcata di spenta."""
    from PySide6.QtGui import QIcon
    from utils import icons
    for palette in palettes.PALETTES.values():
        for name, chip in (('flag_0', 'CHIP_UNVALIDATED'), ('flag_1', 'CHIP_PROGRESS'), ('flag_2', 'CHIP_VALIDATED'),
                           ('flag_3', 'CHIP_TRANSLATED'), ('flag_diff', 'DIFFERENT')):
            ic = icons.filter_icon(name, chip, palette=palette)
            off = ic.pixmap(18, 18, QIcon.Mode.Normal, QIcon.State.Off).toImage()
            on = ic.pixmap(18, 18, QIcon.Mode.Normal, QIcon.State.On).toImage()
            alpha = lambda im: max(im.pixelColor(x, y).alpha() for x in range(im.width()) for y in range(im.height()))
            assert 0 < alpha(off) < alpha(on), f'{palette.NAME}/{name}'
        for name in ('search_source', 'search_dest', 'search_id'):
            assert not icons.icon(name, 18, palette=palette).isNull()


def test_icona_del_programma_valida():
    import struct
    d = open('resources/logo.ico', 'rb').read()
    assert d[:4] == b'\x00\x00\x01\x00'
    n = struct.unpack('<H', d[4:6])[0]
    assert n >= 4
    for i in range(n):                        # ogni immagine incorporata e' un PNG
        size, offset = struct.unpack('<II', d[6 + 16 * i + 8:6 + 16 * i + 16])
        assert d[offset:offset + 8] == b'\x89PNG\r\n\x1a\n'


def test_scritte_della_barra_con_maiuscola_a_ogni_parola(app):
    from widgets.sidebar import capitalize_words, QSideBar
    assert capitalize_words('Controlla traduzioni') == 'Controlla Traduzioni'
    assert capitalize_words('Riduci la barra laterale') == 'Riduci La Barra Laterale'
    assert capitalize_words('Vista focus') == 'Vista Focus' and capitalize_words('') == ''
    parent = QWidget()
    action = QAction('Scansiona cartella mod...', parent)
    bar = QSideBar(parent)
    button = bar.add_action(action, 'scan')
    bar.set_wide(True)
    assert button.text().strip() == 'Scansiona Cartella Mod'
