# -*- coding: utf-8 -*-
"""Temi selezionabili: ogni palette e' completa, leggibile e produce un foglio di stile valido."""

import re

import pytest

from themes import palettes
import themes.light as light
import themes.dark as dark


def luminance(hex_color):
    h = hex_color.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


NAMES = [n for n in palettes.ORDER if n != 'auto']


def test_tutte_le_palette_registrate():
    assert set(NAMES) == set(palettes.PALETTES)


@pytest.mark.parametrize('name', NAMES)
def test_palette_completa(name):
    palette = palettes.PALETTES[name]
    for base in (light, dark):
        for key in (k for k in vars(base) if k.isupper()):
            assert hasattr(palette, key), f'{name}: manca {key}'
    for key in ('CHIP_UNVALIDATED', 'CHIP_PROGRESS', 'CHIP_VALIDATED', 'CHIP_TRANSLATED', 'CHIP_REPLACED',
                'BUTTON_DEFAULT_TEXT', 'BASE', 'IS_DARK', 'NAME'):
        assert hasattr(palette, key), f'{name}: manca {key}'
    assert palette.BASE in ('light', 'dark')
    assert palette.IS_DARK == (palette.BASE == 'dark')


@pytest.mark.parametrize('name', NAMES)
def test_testo_leggibile(name):
    p = palettes.PALETTES[name]
    assert contrast(p.TEXT, p.WINDOW) >= 7, name
    assert contrast(p.TEXT, p.PLAIN_EDIT) >= 7, name
    assert contrast(p.TEXT, p.TRANSLATED_TABLEVIEW_ODD) >= 7, name
    assert contrast(p.SELECTION_TEXT, p.SELECTION) >= 4.5, name
    # i due temi originali hanno il pulsante azzurro di sempre: soglia piu' bassa
    minimo = 3 if name in ('light', 'dark') else 4.5
    assert contrast(p.BUTTON_DEFAULT_TEXT, p.BUTTON_DEFAULT) >= minimo, name
    assert contrast(p.TEXT, p.BUTTON) >= 4.5, name
    assert contrast(p.TEXT_MUTED, p.WINDOW) >= 3, name


@pytest.mark.parametrize('name', NAMES)
def test_etichette_leggibili(name):
    p = palettes.PALETTES[name]
    for key in ('CHIP_UNVALIDATED', 'CHIP_PROGRESS', 'CHIP_VALIDATED', 'CHIP_TRANSLATED', 'CHIP_REPLACED'):
        background, text = getattr(p, key)
        assert contrast(background, text) >= 4.5, f'{name} {key}'


def test_resolve_auto_segue_windows():
    assert palettes.resolve('auto', windows_is_dark=True).NAME == 'dark'
    assert palettes.resolve('auto', windows_is_dark=False).NAME == 'light'
    assert palettes.resolve('nome-sconosciuto', windows_is_dark=True).NAME == 'dark'
    assert palettes.resolve('plumbob').NAME == 'plumbob'


@pytest.mark.parametrize('name', NAMES + ['auto'])
def test_foglio_di_stile_senza_segnaposto(name, monkeypatch):
    from singletons.config import config
    import resource_rc  # noqa: F401  (il foglio di stile sta nelle risorse compilate)
    from themes.stylesheet import stylesheet
    monkeypatch.setattr(config, 'value', lambda s, k, *a: name if (s, k) == ('interface', 'theme') else '')
    css = stylesheet()
    assert css.strip()
    assert not re.findall(r'__[A-Z_]+__', css), re.findall(r'__[A-Z_]+__', css)
    base = palettes.resolve(name).BASE
    assert f'images/{base}/' in css


def test_menu_opzioni_elenca_tutti_i_temi():
    from windows.options_dialog import theme_labels
    labels = theme_labels()
    assert list(labels) == palettes.ORDER
    assert all(labels.values())


def test_etichette_di_stato_tradotte():
    from widgets.delegate import chip_labels
    labels = chip_labels()
    assert len(labels) == 5 and all(labels.values())


def test_risorse_compilate_aggiornate():
    """resource_rc.py e' un file generato: se si cambia theme.qss va rigenerato con pyside6-rcc."""
    import resource_rc  # noqa: F401
    from PySide6.QtCore import QFile, QIODevice
    f = QFile(':/theme.qss')
    assert f.open(QIODevice.OpenModeFlag.ReadOnly)
    compilato = bytes(f.readAll()).decode('utf-8').replace('\r\n', '\n')
    f.close()
    with open('resources/theme.qss', encoding='utf-8', newline='') as g:
        sorgente = g.read().replace('\r\n', '\n')
    assert compilato == sorgente, 'rigenera: .venv/Scripts/pyside6-rcc resources/resource.qrc -o resource_rc.py'


@pytest.mark.parametrize('controllo', ['QSpinBox', 'QDoubleSpinBox', 'QScrollArea', 'QTextBrowser', 'QComboBox',
                                       'QLineEdit', 'QPushButton', 'QTableView'])
def test_il_foglio_di_stile_copre_i_controlli(controllo):
    """Un controllo senza regola prende i colori di Windows e con un tema chiaro/scuro diverso diventa illeggibile."""
    with open('resources/theme.qss', encoding='utf-8') as f:
        assert controllo in f.read()


def test_tutti_i_controlli_usati_nelle_finestre_hanno_una_regola():
    import glob
    import re
    with open('resources/theme.qss', encoding='utf-8') as f:
        qss = f.read()
    usati = set()
    for path in glob.glob('windows/**/*.py', recursive=True) + glob.glob('widgets/*.py'):
        with open(path, encoding='utf-8') as f:
            usati |= set(re.findall(r'\b(QSpinBox|QDoubleSpinBox|QScrollArea|QTextBrowser|QListWidget|QListView|'
                                    r'QTreeWidget|QTreeView|QSlider|QDateEdit|QCalendarWidget)\(', f.read()))
    mancanti = sorted(c for c in usati if c not in qss)
    assert not mancanti, f'controlli senza regola nel tema: {mancanti}'


def test_tavolozza_qt_segue_il_tema():
    """Gli elementi non coperti dal foglio di stile (caselle, griglie) devono avere i colori del tema, non quelli di Windows."""
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from themes.stylesheet import qt_palette
    from singletons.config import config
    for name in palettes.ORDER:
        if name == 'auto':
            continue
        config.set_value('interface', 'theme', name)
        p = qt_palette()
        c = palettes.current()
        assert p.color(QPalette.ColorRole.Window) == QColor(c.WINDOW), name
        assert p.color(QPalette.ColorRole.Base) == QColor(c.PLAIN_EDIT), name
        assert p.color(QPalette.ColorRole.Highlight) == QColor(c.SELECTION), name
