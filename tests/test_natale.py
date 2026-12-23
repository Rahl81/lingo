"""Tema Natale: palette, cappello di Lingo, ghirlanda e neve."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget

from singletons.config import config
from themes import palettes
from widgets import festive
from widgets.assistant import Pose, draw_robot


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def disegna(pose):
    im = QImage(166, 200, QImage.Format.Format_ARGB32)
    im.fill(QColor(0, 0, 0, 0))
    p = QPainter(im)
    draw_robot(p, pose)
    p.end()
    return im


def test_palette_natale_esiste_ed_e_chiara_con_rosso_e_verde():
    c = palettes.PALETTES['xmas']
    assert 'xmas' in palettes.ORDER and c.NAME == 'xmas' and not c.IS_DARK
    assert QColor(c.BUTTON_DEFAULT).red() > 150 and QColor(c.BUTTON_DEFAULT).green() < 60      # rosso
    assert QColor(c.BORDER_FOCUS).green() > QColor(c.BORDER_FOCUS).red()                         # verde


def test_cappello_di_babbo_natale_su_lingo(app):
    senza, con = Pose(), Pose()
    con.hat = True
    a, b = disegna(senza), disegna(con)
    assert a != b

    def rossi(im):                                                # solo la fascia sopra le cuffie e gli occhi
        return [(x, y) for x in range(166) for y in range(0, 55)
                if im.pixelColor(x, y).red() > 180 and im.pixelColor(x, y).green() < 90 and im.pixelColor(x, y).alpha() > 200]
    assert len(rossi(b)) > 150                                    # il cappello rosso sta in cima alla testa
    assert not rossi(a)


def test_il_cappello_sta_in_cima_e_non_esce_dal_riquadro(app):
    con = Pose()
    con.hat = True
    im = disegna(con)
    assert any(im.pixelColor(x, y).alpha() > 0 for x in range(166) for y in range(12, 26))
    assert not any(im.pixelColor(x, 0).alpha() for x in range(166))


def test_ghirlanda_e_neve_si_muovono_e_non_bloccano_il_mouse(app):
    w = QWidget()
    w.resize(600, 400)
    w.show()
    o = festive.decorate(w)
    assert festive.decorate(w) is o                                # una sola volta
    assert o.testAttribute(festive.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert o.geometry() == w.rect() and len(o.flakes) >= 12
    prima = [(f.x, f.y) for f in o.flakes]
    for _ in range(5):
        o.tick()
    assert [(f.x, f.y) for f in o.flakes] != prima
    assert all(-30 <= f.y <= o.height() for f in o.flakes)
    img = o.grab().toImage()
    assert any(img.pixelColor(x, 10).alpha() > 0 for x in range(0, 600, 5))          # la ghirlanda e' disegnata in alto
    w.resize(300, 200)
    app.processEvents()
    assert o.geometry() == w.rect()                                # segue il ridimensionamento
    w.close()


def test_il_tema_natale_decora_anche_le_finestre_di_dialogo_ma_non_i_messaggi(app):
    class Grande(QDialog):
        pass
    inst = festive.FestiveInstaller(app)
    app.installEventFilter(inst)
    try:
        d = Grande()
        d.resize(500, 300)
        d.show()
        assert any(isinstance(c, festive.FestiveOverlay) for c in d.children())
        m = QMessageBox()
        m.resize(500, 200)
        m.show()
        assert not any(isinstance(c, festive.FestiveOverlay) for c in m.children())
        d.close()
        m.close()
    finally:
        app.removeEventFilter(inst)


def test_le_decorazioni_si_fermano_se_nascoste(app):
    w = QWidget()
    w.resize(300, 200)
    w.show()
    o = festive.decorate(w)
    assert o.isVisible()
    o.hide()
    t = o.t
    o.tick()
    assert o.t == t
    w.close()


def test_lingo_mette_il_cappello_solo_con_il_tema_natale(app):
    from windows.assistant_glue import AssistantMixin
    prima = config.value('interface', 'theme')
    try:
        config.set_value('interface', 'theme', 'xmas')
        assert AssistantMixin.xmas_theme() is True
        config.set_value('interface', 'theme', 'light')
        assert AssistantMixin.xmas_theme() is False
    finally:
        config.set_value('interface', 'theme', prima)


def test_icona_natalizia_diversa_dalle_altre(app):
    from utils import app_icons
    a, b = app_icons.image('lingo', 128), app_icons.image('xmas', 128)
    assert a != b
    rosso = sum(1 for x in range(128) for y in range(128)
                if b.pixelColor(x, y).red() > 200 and b.pixelColor(x, y).green() < 90)
    assert rosso > 300
