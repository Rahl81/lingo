# -*- coding: utf-8 -*-
"""Lingo, il robot assistente: disegno, fumetto, movimento, menu, mostra/nascondi."""

import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from storages.dictionaries import DictionariesStorage
from storages.packages import PackagesStorage
from widgets.assistant import Pose, QAssistant, QBubble, draw_robot


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


def prepara_stato():
    app_state.set_packages_storage(PackagesStorage())
    app_state.set_dictionaries_storage(DictionariesStorage())
    app_state.dictionaries_storage.loaded = True


def distruggi(finestra):
    """Elimina subito la finestra di prova: con deleteLater() resterebbe collegata ai segnali globali e
    disturberebbe i test successivi."""
    import shiboken6
    if not shiboken6.isValid(finestra):
        return
    finestra.hide()
    shiboken6.delete(finestra)
    app_state.set_current_package(None)                    # lo stato globale 'file corrente' non deve restare
    app_state.set_current_instance(0)


class _NoThread:
    """Finto lavoro che non fa niente (compatibile con _keep)."""

    class _Sig:
        def connect(self, *a):
            pass

    finished = _Sig()

    def start(self):
        pass


@pytest.fixture
def finestra(app, monkeypatch):
    """La finestra principale vera, con Lingo, e le impostazioni dell'assistente rimesse a posto alla fine."""
    from windows.main_window import MainWindow
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    from windows import assistant_glue
    from PySide6.QtCore import QThread
    monkeypatch.setattr(assistant_glue, 'WarmWorker', lambda *a, **k: _NoThread())
    prepara_stato()
    antichi = {k: config.value('assistant', k) for k in ('shown', 'still', 'quiet', 'met', 'x', 'y')}
    config.set_value('assistant', 'shown', True)
    config.set_value('assistant', 'met', True)
    w = MainWindow()
    w.resize(1000, 700)
    w.show()
    app.processEvents()
    try:
        yield w
    finally:
        import shiboken6
        if shiboken6.isValid(w):
            w.assistant.setVisible(False)
        distruggi(w)
        for k, v in antichi.items():
            config.set_value('assistant', k, v)


def pixel_colorati(img: QImage) -> int:
    return sum(1 for x in range(0, img.width(), 2) for y in range(0, img.height(), 2) if img.pixelColor(x, y).alpha() > 0)


def test_il_robot_si_disegna_in_ogni_posa(app):
    pose = []
    a = Pose(); pose.append(a)
    b = Pose(); b.happy = True; b.wave = -140; pose.append(b)
    c = Pose(); c.mouth = 1.0; c.blink = 0.0; c.look = -1; pose.append(c)
    d = Pose(); d.walking = True; d.step = 2.0; d.bob = 1.6; pose.append(d)
    for p in pose:
        img = QImage(200, 260, QImage.Format.Format_ARGB32)
        img.fill(0)
        painter = QPainter(img)
        painter.scale(2, 2)
        draw_robot(painter, p)
        painter.end()
        assert pixel_colorati(img) > 2000                     # qualcosa e' stato disegnato davvero


def test_con_gli_occhi_chiusi_il_disegno_cambia(app):
    def disegna(blink):
        pose = Pose(); pose.blink = blink
        img = QImage(200, 260, QImage.Format.Format_ARGB32); img.fill(0)
        painter = QPainter(img); painter.scale(2, 2); draw_robot(painter, pose); painter.end()
        return img
    assert disegna(1.0) != disegna(0.0)


def test_lingo_compare_di_default_e_si_vede_nella_finestra(finestra):
    a = finestra.assistant
    assert a.isVisible() and finestra.action_assistant.isChecked()
    box = a.parentWidget().rect()
    assert box.contains(a.geometry())                                    # sta tutto dentro la finestra
    assert 'assistente' in finestra.action_assistant.text().lower()      # la voce nel menu Visualizzazione


def test_il_fumetto_sta_dentro_la_finestra_e_sparisce_da_solo(finestra, app):
    a = finestra.assistant
    a.say('Ciao! ' * 20, 300)
    assert a.bubble.isVisible() and a.bubble.text.startswith('Ciao')
    assert finestra.centralWidget().rect().contains(a.bubble.geometry())
    QTest.qWait(500)
    assert not a.bubble.isVisible()


def test_il_fumetto_si_chiude_con_un_clic(finestra):
    a = finestra.assistant
    a.say('Ciao', 20000)
    QTest.mouseClick(a.bubble, Qt.MouseButton.LeftButton)
    assert not a.bubble.isVisible()


def test_cammina_fino_al_punto_e_poi_si_ferma(finestra, app):
    a = finestra.assistant
    a.move(200, a.y())
    a.walk_to(100)
    assert a.walking
    QTest.qWait(2500)
    assert not a.walking and a.x() == 100


def test_se_la_finestra_si_rimpicciolisce_resta_dentro(finestra, app):
    a = finestra.assistant
    a.move(a.limits().width(), a.limits().height())
    finestra.resize(600, 500)
    app.processEvents()
    assert a.parentWidget().rect().contains(a.geometry())


def test_trascinarlo_lo_sposta_e_ricorda_dove(finestra, app):
    a = finestra.assistant
    a.walk_to(a.x())                       # fermo
    a.move(500, 300)
    visti = []
    a.moved.connect(lambda: visti.append(1))
    QTest.mousePress(a, Qt.MouseButton.LeftButton, pos=QPoint(40, 60))
    QTest.mouseMove(a, QPoint(80, 90))
    QTest.mouseRelease(a, Qt.MouseButton.LeftButton, pos=QPoint(80, 90))
    assert visti                                                         # e' stato spostato, non cliccato
    assert (a.x(), a.y()) != (500, 300)
    assert config.value('assistant', 'x') == a.x() and config.value('assistant', 'y') == a.y()


def test_il_clic_apre_il_menu_con_le_azioni(finestra, monkeypatch):
    a = finestra.assistant
    voci = []
    monkeypatch.setattr(QAssistant, 'run_menu', staticmethod(lambda menu, pos: voci.extend(x.text() for x in menu.actions()) or None))
    QTest.mouseClick(a, Qt.MouseButton.LeftButton, pos=QPoint(40, 60))
    testo = ' | '.join(voci)
    for atteso in ('Carica File', 'Scansiona cartella mod', 'Glossario', 'Dammi un consiglio',
                   'Resta fermo', 'Non parlare da solo', 'Nascondi'):
        assert atteso in testo, atteso
    assert 'Traduzione Automatica' not in testo        # senza un file aperto non c'e' niente da tradurre: non la propone


def test_dal_menu_si_lancia_un_azione(finestra, app):
    from PySide6.QtGui import QAction
    lanciate = []
    finta = QAction(finestra)                                    # al posto di quella vera, che aprirebbe una finestra
    finta.triggered.connect(lambda *_: lanciate.append('glossario'))
    finestra.action_glossary = finta
    finestra.assistant_chosen('glossary')
    QTest.qWait(80)
    assert lanciate == ['glossario']


def test_resta_fermo_e_non_parlare_si_ricordano(finestra):
    finestra.assistant_chosen('still')
    finestra.assistant_chosen('quiet')
    assert finestra.assistant.still and finestra.assistant.quiet
    assert config.value('assistant', 'still') is True and config.value('assistant', 'quiet') is True
    finestra.assistant_chosen('still')
    assert not finestra.assistant.still and config.value('assistant', 'still') is False


def test_in_silenzio_non_dice_consigli_da_solo_ma_li_da_se_richiesti(finestra):
    a = finestra.assistant
    a.shut_up()
    a.quiet = True
    finestra.assistant_tip()                                             # da solo: tace
    assert not a.bubble.isVisible()
    finestra.assistant_chosen('tip')                                     # chiesto dall'utente: risponde
    assert a.bubble.isVisible() and a.bubble.text


def test_nascondere_e_rimostrare(finestra, app):
    a = finestra.assistant
    finestra.assistant_chosen('hide')
    assert not finestra.action_assistant.isChecked() and config.value('assistant', 'shown') is False
    QTest.qWait(2600)
    assert not a.isVisible()
    finestra.action_assistant.setChecked(True)
    finestra.assistant_toggle()
    assert a.isVisible() and config.value('assistant', 'shown') is True


def test_se_nascosto_all_avvio_non_compare(app):
    from windows.main_window import MainWindow
    prepara_stato()
    antico = config.value('assistant', 'shown')
    config.set_value('assistant', 'shown', False)
    try:
        w = MainWindow(); w.resize(900, 600); w.show(); app.processEvents(); QTest.qWait(1500)
        assert not w.assistant.isVisible() and not w.action_assistant.isChecked()
        distruggi(w)
    finally:
        config.set_value('assistant', 'shown', antico)


def test_dopo_aver_aperto_un_file_lo_commenta(finestra, tmp_path, app):
    from test_open_languages import crea
    path = crea(str(tmp_path / 'X_ITA_IT.package'), {'ENG_US': {1: 'Hello', 2: 'Bye'}, 'ITA_IT': {1: 'Ciao'}})
    antichi = (config.value('translation', 'source'), config.value('translation', 'destination'))
    config.set_value('translation', 'source', 'ENG_US')
    config.set_value('translation', 'destination', 'ITA_IT')
    try:
        finestra.assistant.quiet = False
        finestra.assistant.shut_up()
        app_state.packages_storage.load(path)
        for _ in range(60):                                       # fino a 6 secondi
            QTest.qWait(100)
            if 'frasi' in finestra.assistant.bubble.text:
                break
        assert finestra.assistant.bubble.isVisible() and 'frasi' in finestra.assistant.bubble.text
    finally:
        from PySide6.QtCore import QThreadPool
        QThreadPool.globalInstance().waitForDone(5000)            # i lavori in secondo piano dell'apertura finiscono qui
        app.processEvents()
        config.set_value('translation', 'source', antichi[0])
        config.set_value('translation', 'destination', antichi[1])




def test_invito_alla_donazione_solo_quando_e_ora_e_permesso(finestra):
    import time
    from windows import assistant_glue as ag
    w, ora = finestra, time.monotonic()
    w.assistant.setVisible(True)
    w.assistant.bubble.stop()
    assert not w.donate_tick(ora)                                  # troppo presto
    dopo = ora + ag.DONATE_FIRST + 1
    config.set_value('assistant', 'donations', False)
    assert not w.donate_tick(dopo)
    config.set_value('assistant', 'donations', True)
    w.assistant.quiet = True
    assert not w.donate_tick(dopo)
    w.assistant.quiet = False
    assert w.donate_tick(dopo)
    w.assistant.bubble.stop()
    assert not w.donate_tick(dopo + 60)                            # non insiste
    assert w.donate_tick(dopo + ag.DONATE_EVERY + 1)
