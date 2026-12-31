"""I cappelli delle feste: le immagini ci sono, si disegnano in testa e non coprono gli occhi del Lingo di base."""

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

import resource_rc  # noqa: F401
from widgets import hats
from widgets.assistant import BASE_ROOM, QAssistant


@pytest.fixture(scope='module')
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize('name', ['newyear', 'christmas'])
def test_il_cappello_si_disegna_senza_scendere_sugli_occhi(qapp, name):
    canvas = QImage(600, 600, QImage.Format.Format_ARGB32)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    assert hats.draw(painter, name, 'base', QPointF(300, 300), 1.0)
    painter.end()
    lowest = max(y for y in range(600) for x in range(0, 600, 2) if canvas.pixelColor(x, y).alpha() > 40)
    assert 300 < lowest < 300 + 55          # gli occhi stanno oltre 55 punti sotto la cima della testa


def test_una_festa_senza_cappello_non_disegna_niente(qapp):
    canvas = QImage(10, 10, QImage.Format.Format_ARGB32)
    painter = QPainter(canvas)
    assert not hats.draw(painter, 'easter', 'base', QPointF(5, 5), 1.0)
    painter.end()


def test_col_cappello_il_lingo_di_base_ha_piu_spazio_sopra(qapp):
    window = QWidget()
    window.resize(800, 600)
    lingo = QAssistant(window)
    lingo.set_hat('newyear')
    assert lingo.height() == lingo.HEIGHT + BASE_ROOM
    lingo.set_hat('')
    assert lingo.height() == lingo.HEIGHT
