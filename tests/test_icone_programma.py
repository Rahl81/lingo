"""Le icone del programma: 4 disegni a scelta, Lingo di default, cambio immediato dalle Opzioni."""
import struct

import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from singletons.config import config
from utils import app_icons


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def test_le_quattro_icone_si_disegnano(app):
    assert app_icons.names() == ['lingo', 'bubbles', 'book', 'globe', 'xmas'] and app_icons.DEFAULT == 'lingo'
    visti = set()
    for name in app_icons.names():
        for size in (16, 32, 256):
            im = app_icons.image(name, size)
            assert im.width() == size
            assert im.pixelColor(size // 2, size // 2).alpha() == 255          # il centro e' pieno
            assert im.pixelColor(0, 0).alpha() == 0                            # gli angoli sono trasparenti
        visti.add(app_icons.image(name, 64).pixelColor(32, 10).name() + app_icons.image(name, 64).pixelColor(10, 32).name())
        assert not app_icons.icon(name).isNull()
    assert len(visti) == 5                                                       # sono davvero diverse tra loro


def test_nome_sconosciuto_torna_a_lingo():
    assert app_icons.valid('') == 'lingo' and app_icons.valid('xyz') == 'lingo' and app_icons.valid('globe') == 'globe'


def test_apply_imposta_l_icona_di_programma_e_finestra(app):
    from PySide6.QtWidgets import QWidget
    w = QWidget()
    app_icons.apply('book', w)
    assert not w.windowIcon().isNull()
    assert w.windowIcon().cacheKey() != QIcon().cacheKey()
    assert app.windowIcon().availableSizes()
    app_icons.apply('lingo')


def test_logo_ico_e_quello_di_lingo():
    d = open('resources/logo.ico', 'rb').read()
    n = struct.unpack('<H', d[4:6])[0]
    assert n == len(app_icons.SIZES)
    size, offset = struct.unpack('<II', d[6 + 16 * (n - 1) + 8:6 + 16 * (n - 1) + 16])
    from PySide6.QtGui import QImage
    ico = QImage.fromData(d[offset:offset + size])
    assert ico == app_icons.image('lingo', 256)


def test_scelta_nelle_opzioni_cambia_subito_e_si_salva(app, monkeypatch):
    from windows.options_dialog import OptionsDialog, icon_labels
    prima = config.value('interface', 'icon')
    chiamate = []
    monkeypatch.setattr(app_icons, 'apply', lambda name, window=None: chiamate.append(name))
    try:
        assert list(icon_labels()) == app_icons.names()
        dlg = OptionsDialog(None)
        assert dlg.cb_icon.count() == 5 and dlg.cb_icon.currentData() == 'lingo'
        dlg.cb_icon.setCurrentIndex(dlg.cb_icon.findData('globe'))
        assert config.value('interface', 'icon') == 'globe' and chiamate == ['globe']
        dlg.close()
    finally:
        config.set_value('interface', 'icon', prima)
