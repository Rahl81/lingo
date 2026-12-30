# -*- coding: utf-8 -*-
"""Gli assistenti in più: pacchetti di soli dati, riproduttore, scelta, scaricamento."""
import hashlib
import json
import os
import zipfile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QBuffer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from engines import robots, updater
from singletons.config import config
from widgets.assistant import GROUND, Pose, QAssistant, draw_player
from widgets.robot_player import Player

FRAMES = {'idle': 4, 'walk_left': 3, 'walk_right': 3, 'wave': 6, 'happy': 6, 'talk': 3, 'think': 3}


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(robots, 'FOLDER', str(tmp_path / 'assistenti'))
    prima = config.value('assistant', 'model')
    yield
    config.set_value('assistant', 'model', prima)


def webp(color='red', width=60, height=72) -> bytes:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    p = QPainter(image)
    p.fillRect(20, 10, 20, 60, QColor(color))
    p.end()
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    assert image.save(buffer, 'webp')
    return bytes(buffer.data())


def pacchetto(path, extra=None, senza=(), **changes) -> str:
    data = {'format': 1, 'id': 'prova', 'name': 'Prova', 'version': '1', 'preview': 'preview.webp',
            'frame': {'width': 60, 'height': 72}, 'feet': [30, 70], 'walk_speed': 90,
            'moves': [{'id': m, 'folder': f'anim/{m}', 'frames': n, 'fps': 12, 'loop': m not in ('wave', 'happy'),
                       'head': [[30, 10]] * n} for m, n in FRAMES.items()]}
    data.update(changes)
    files = {'preview.webp': webp(), 'model.json': json.dumps(data)}
    for i, (m, n) in enumerate(FRAMES.items()):
        for f in range(1, n + 1):
            files[f'anim/{m}/{f:04d}.webp'] = webp(QColor(30 * i, 20 * f, 90))
    files.update(extra or {})
    with zipfile.ZipFile(path, 'w') as z:
        for name, content in files.items():
            if name not in senza:
                z.writestr(name, content)
    return str(path)


def test_pacchetto_buono_si_installa_e_si_elimina(app, tmp_path):
    robot = robots.install(pacchetto(tmp_path / 'a.zip'))
    assert robot.id == 'prova' and [r.id for r in robots.installed()] == ['prova']
    robots.install(pacchetto(tmp_path / 'b.zip', name='Nuovo'))                       # la versione nuova prende il posto della vecchia
    assert [r.name for r in robots.installed()] == ['Nuovo']
    robots.remove('prova')
    assert robots.installed() == [] and os.listdir(robots.FOLDER) == []


@pytest.mark.parametrize('cambi', [
    {'extra': {'../fuori.webp': b'RIFF0000WEBP'}}, {'extra': {'C:/fuori.webp': b'RIFF0000WEBP'}},
    {'extra': {'anim/idle/programma.exe': b'MZ'}}, {'extra': {'script.py': b'print()'}},
    {'extra': {'anim/idle/0001.webp': b'MZ non sono una immagine'}}, {'senza': ('model.json',)},
    {'senza': ('anim/walk_left/0002.webp',)}, {'senza': ('preview.webp',)}, {'id': '../../fuori'}, {'id': 'CON.x'},
    {'format': 2}, {'moves': []}, {'frame': {'width': 90000, 'height': 72}}, {'walk_speed': 'veloce'}, {'feet': [1]},
])
def test_pacchetti_cattivi_rifiutati_senza_lasciare_niente(app, tmp_path, cambi):
    with pytest.raises(ValueError):
        robots.install(pacchetto(tmp_path / 'x.zip', **cambi))
    assert os.listdir(robots.FOLDER) == [] and sorted(os.listdir(tmp_path)) == ['assistenti', 'x.zip']


def test_un_pacchetto_cattivo_non_rovina_quello_gia_installato(app, tmp_path):
    robots.install(pacchetto(tmp_path / 'a.zip'))
    for finto in (pacchetto(tmp_path / 'b.zip', senza=('anim/idle/0001.webp',)), __file__):
        with pytest.raises(ValueError):
            robots.install(finto)
    assert robots.load('prova') is not None


def test_file_occupati_da_windows_si_riprova_e_non_si_perde_niente(app, tmp_path, monkeypatch):
    robots.install(pacchetto(tmp_path / 'a.zip'))
    vero, conta = os.replace, []

    def occupato(volte):
        def replace(a, b):
            if '_prima' not in str(a) and '_prima' not in str(b):
                conta.append(1)
                if len(conta) <= volte:
                    raise PermissionError(5, 'Accesso negato')
            vero(a, b)
        return replace
    monkeypatch.setattr(robots.time, 'sleep', lambda s: None)
    monkeypatch.setattr(robots.os, 'replace', occupato(3))
    assert robots.install(pacchetto(tmp_path / 'b.zip', name='Nuovo')).name == 'Nuovo'
    conta.clear()
    monkeypatch.setattr(robots.os, 'replace', occupato(99))
    with pytest.raises(ValueError):
        robots.install(pacchetto(tmp_path / 'c.zip', name='Terzo'))
    assert [r.name for r in robots.installed()] == ['Nuovo'] and os.listdir(robots.FOLDER) == ['prova']


def test_movenze_giuste_e_poca_memoria(app, tmp_path):
    player = Player(robots.install(pacchetto(tmp_path / 'a.zip')))
    player._Player__fidget_in = 1e9
    visti = []
    for wanted in ('idle', 'walk_left', 'walk_right', 'talk', 'think', 'type', 'idle'):
        for _ in range(30):
            player.advance(0.033, wanted)
            assert not player.image(100).isNull()
            assert player.cached <= FRAMES['idle'] + max(FRAMES.values())
        visti.append(player.move)
    assert visti == ['idle', 'walk_left', 'walk_right', 'talk', 'think', 'idle', 'idle']      # 'type' manca: resta fermo
    player.play('wave', 'inesistente', 'happy')
    fatte = []
    for _ in range(60):
        player.advance(0.033, 'talk')
        if not fatte or fatte[-1] != player.move:
            fatte.append(player.move)
    assert fatte == ['wave', 'happy', 'talk']
    player.play('wave')
    player.advance(0.033, 'walk_left')
    assert player.move == 'walk_left'                                                        # se cammina, cammina


def test_piedi_per_terra_e_cappello(app, tmp_path):
    player = Player(robots.install(pacchetto(tmp_path / 'a.zip')))

    def disegna(hat):
        pose = Pose()
        pose.hat = hat
        image = QImage(166, 200, QImage.Format.Format_ARGB32)
        image.fill(QColor(0, 0, 0, 0))
        p = QPainter(image)
        draw_player(p, player, pose)
        p.end()
        return image
    senza, con = disegna(False), disegna(True)
    assert senza.pixelColor(83, int(GROUND) - 8).alpha() == 255 and senza != con


def test_immagini_sparite_torna_il_lingo_di_base(app, tmp_path):
    robot = robots.install(pacchetto(tmp_path / 'a.zip'))
    finestra = QWidget()
    finestra.resize(400, 400)
    lingo = QAssistant(finestra)
    lingo.set_robot(robot)
    robots.remove('prova')
    assert not lingo.grab().isNull() and lingo.player is None
    lingo.set_robot(None)


class Risposta:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield from (self.data[i:i + 1000] for i in range(0, len(self.data), 1000))


class Rete:
    def __init__(self, risposta):
        self.risposta, self.urls = risposta, []

    def get(self, url, **_k):
        self.urls.append(url)
        return self.risposta


def test_scaricamento_solo_con_l_impronta_giusta(app, tmp_path):
    data = open(pacchetto(tmp_path / 'a.zip'), 'rb').read()
    buona = robots.Offer('prova', 'Prova', len(data), hashlib.sha256(data).hexdigest())
    rete, avanzamento = Rete(Risposta(data)), []
    robot, motivo = robots.download(buona, avanzamento.append, session=rete)
    assert robot.id == 'prova' and motivo == '' and avanzamento[-1] == 100
    assert rete.urls == ['https://github.com/Rahl81/lingo/releases/download/assistenti/prova.zip']
    robots.remove('prova')
    falsa = robots.Offer('prova', 'Prova', len(data), '0' * 64)
    corta = robots.Offer('prova', 'Prova', 10, buona.sha256)
    assert robots.download(falsa, session=rete) == (None, robots.FAILED)
    assert robots.download(corta, session=rete) == (None, robots.FAILED)
    assert robots.download(buona, session=Rete(Risposta(b'', 404))) == (None, robots.NOT_AVAILABLE)
    assert robots.download(buona, should_stop=lambda: True, session=rete) == (None, robots.STOPPED)
    assert robots.installed() == []


def test_finestra_di_scelta(app, tmp_path, monkeypatch):
    from windows.robot_dialog import RobotDialog
    config.set_value('assistant', 'model', '')
    scelte = []

    def scegli(key):
        scelte.append(key)
        config.set_value('assistant', 'model', key)
    d = RobotDialog(scegli)
    assert list(d.cards) == [''] + [o.id for o in robots.CATALOG] and not d.cards['']['main'].isEnabled()
    robots.install(pacchetto(tmp_path / 'a.zip'))
    d.fill()
    d.cards['prova']['main'].click()
    assert scelte == ['prova'] and not d.cards['prova']['main'].isEnabled() and d.cards['']['main'].isEnabled()
    monkeypatch.setattr(QMessageBox, 'question', lambda *a: QMessageBox.StandardButton.No)
    d.cards['prova']['delete'].click()
    assert robots.load('prova')
    monkeypatch.setattr(QMessageBox, 'question', lambda *a: QMessageBox.StandardButton.Yes)
    d.cards['prova']['delete'].click()
    assert scelte == ['prova', ''] and robots.load('prova') is None and 'prova' not in d.cards


def test_cartella_protetta_e_mai_pubblicata():
    from tools import export_public, make_release
    assert export_public.is_private('assistenti/lingo-3d/model.json') and 'assistenti' in updater.USER_DIRS
    assert not make_release.included(os.path.join('assistenti', 'lingo-3d', 'model.json'))
    assert "'assistenti'" in open('build.ps1', encoding='utf-8-sig').read()


# --- grandezza nella stanza (2.0.6) -----------------------------------------------------------------------------------

def modello(reach=(171, 182), testa=20, piedi=710) -> robots.Robot:
    """Un modello con le misure di quello vero, senza immagini."""
    moves = {n: robots.Move(n, 1, 12, True, ((298, testa),)) for n in robots.REQUIRED}
    return robots.Robot('misure', 'Misure', '', '', (598, 720), (299, piedi), 83, moves, reach)


@pytest.fixture
def casa(app, monkeypatch):
    from widgets.room import QRoom
    monkeypatch.setattr(Player, 'draw', lambda *a: None)               # qui contano le misure, non le immagini
    finestra = QWidget()
    stanza = QRoom(finestra)
    lingo = QAssistant(finestra)

    def misura(larga, alta):
        """Come fa la finestra: la stanza sta a destra, alta quanto lei."""
        finestra.resize(larga, alta)
        for _ in range(2):
            stanza.setGeometry(larga - stanza.width(), 0, stanza.width(), alta)
            QApplication.processEvents()
        return stanza, lingo
    stanza.show()
    finestra.show()
    misura(1300, 800)
    lingo.settle(stanza)
    yield misura
    lingo._QAssistant__timer.stop()
    finestra.close()
    finestra.deleteLater()


def altezza(lingo, robot) -> float:
    return (robot.feet[1] - robot.top) * lingo._QAssistant__scale


@pytest.mark.parametrize('nome, quota', [('normal', 0.40), ('large', 0.60), ('huge', 0.75)])
@pytest.mark.parametrize('larga, alta', [(1125, 700), (1900, 800), (1900, 1000)])
def test_alto_quanto_scelto_rispetto_alla_stanza(casa, nome, quota, larga, alta):
    stanza, lingo = casa(larga, alta)
    robot = modello()
    lingo.set_robot(robot)
    lingo.set_size(nome)
    stanza, lingo = casa(larga, alta)
    disegno = alta - 18
    if (nome, larga) == ('huge', 1125):                    # finestra stretta: un po' meno, per non tagliare i gesti
        assert 0.70 < altezza(lingo, robot) / disegno < 0.75
    else:
        assert abs(altezza(lingo, robot) - quota * disegno) < 2
    piedi = lingo.y() + lingo._QAssistant__feet
    assert abs((8 + disegno - piedi) - 0.03 * disegno) < 2                       # i piedi a 30 su 1000 dal fondo
    assert stanza.x() <= lingo.x() and lingo.geometry().right() < stanza.x() + stanza.width() - 9


@pytest.mark.parametrize('larga, alta', [(800, 500), (1000, 1000), (1150, 900), (1900, 1000), (2500, 1400)])
@pytest.mark.parametrize('reach', [(284, 280), (171, 182), (299, 299)])
@pytest.mark.parametrize('nome', ['normal', 'large', 'huge'])
def test_i_gesti_non_escono_mai_dalla_stanza(casa, larga, alta, reach, nome):
    lingo = casa(larga, alta)[1]
    lingo.set_size(nome)
    lingo.set_robot(modello(reach))
    stanza, lingo = casa(larga, alta)
    assert stanza.width() <= stanza.WIDTH + 200 and (larga > 1000 or stanza.width() == stanza.WIDTH)
    assert stanza.x() - 1 <= lingo.x() and lingo.geometry().right() <= stanza.x() + stanza.width() - 9
    assert lingo.y() >= 0 and lingo.width() >= 2 * max(reach) * lingo._QAssistant__scale - 1


def test_il_lingo_di_base_resta_uguale_e_la_stanza_torna_stretta(casa):
    lingo = casa(1900, 1000)[1]
    prima = lingo.geometry()
    lingo.set_robot(modello((284, 280)))
    stanza, _lingo = casa(1900, 1000)
    assert stanza.width() > stanza.WIDTH
    lingo.set_robot(None)
    casa(1900, 1000)
    assert stanza.width() == stanza.WIDTH and lingo.geometry() == prima and (lingo.width(), lingo.height()) == (166, 200)


@pytest.mark.parametrize('larga, alta', [(800, 420), (1900, 1000)])
def test_il_fumetto_resta_nella_finestra(casa, larga, alta):
    lingo = casa(larga, alta)[1]
    lingo.set_robot(modello())
    casa(larga, alta)
    lingo.say('Una frase abbastanza lunga da andare a capo più di una volta nel fumetto di Lingo. ' * 2)
    assert lingo.parentWidget().rect().contains(lingo.bubble.geometry())
    if alta == 1000:
        assert abs(lingo.bubble.geometry().bottom() - lingo.figure().top()) < 14      # vicino alla testa


def test_libero_esce_intero_e_rientra(casa):
    lingo = casa(1900, 1000)[1]
    lingo.set_robot(modello())
    stanza, lingo = casa(1900, 1000)
    lingo.settle(stanza, free=True)
    lingo.walk_to(200, 300)
    for _ in range(3000):
        lingo.tick()
        if not lingo.walking:
            break
    assert (lingo.x(), lingo.y()) == (200, 300) and not lingo.inside_den()
    lingo.go_home()
    for _ in range(3000):
        lingo.tick()
        if lingo.visiting:
            break
    assert lingo.visiting and stanza.geometry().contains(lingo.geometry())


def test_misure_dei_gesti_nel_pacchetto(app, tmp_path):
    robot = robots.install(pacchetto(tmp_path / 'a.zip'))
    assert robot.reach == (robot.feet[0], robot.frame[0] - robot.feet[0])          # non dichiarate: tutta l'immagine


def test_grandezza_nel_menu(app, monkeypatch):
    from test_assistente import distruggi, prepara_stato
    from windows import assistant_glue
    from windows.main_window import MainWindow
    monkeypatch.setattr(assistant_glue, '_keep', lambda thread: None)
    config.set_value('update', 'check', False)
    prepara_stato()
    w = MainWindow()
    try:
        w.show()
        assert 'size' not in [v[0] for v in w.assistant_menu() if v]                  # il Lingo di base ha una misura sola
        monkeypatch.setattr(Player, 'draw', lambda *a: None)
        w.assistant.set_robot(modello())
        voci = dict((v[0], v[2]) for v in w.assistant_menu() if v)['size']
        assert [v[0] for v in voci if v[2]] == ['size_large']                         # quella di partenza
        prima = w.assistant._QAssistant__scale

        def scegli(menu, _pos):
            sotto = next(x.menu() for x in menu.actions() if x.menu())
            return next(x for x in sotto.actions() if x.data() == 'size_normal')
        monkeypatch.setattr(QAssistant, 'run_menu', staticmethod(scegli))
        w.assistant.show_menu()
        assert config.value('assistant', 'size') == 'normal' and w.assistant._QAssistant__scale < prima
    finally:
        config.set_value('assistant', 'size', 'large')
        distruggi(w)
