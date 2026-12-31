# -*- coding: utf-8 -*-
"""Lingo, il piccolo robot assistente: immagini in resources/images/lingo (le gambe si muovono), si muove, parla con un fumetto
e, se ci si clicca, propone le azioni piu' semplici. Le frasi le scrive il programma: non usa nessuna IA."""

import math
import random

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, QTimer, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPolygonF, QRadialGradient)
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QWidget

from widgets import hats
from widgets.robot_player import Player
import resource_rc  # noqa: F401  (le immagini di Lingo stanno nelle risorse compilate)

ASSISTANT_NAME = 'Lingo'

TICK_MS = 33                    # circa 30 immagini al secondo
LOGICAL_W, LOGICAL_H = 166.0, 200.0
ROBOT_H = 165.0                 # altezza del robot; le immagini sono alte il doppio (330 punti)
GROUND = 195.0                  # dove appoggiano i piedi
CENTER_X = LOGICAL_W / 2

# Gli assistenti fatti di immagini crescono con la stanza (il Lingo di base resta sempre uguale)
# Dai piedi alla testa, rispetto all'altezza della stanza. 'large' e' una persona adulta in proporzione a mobili e pareti
SIZES = {'normal': 0.40, 'large': 0.60, 'huge': 0.75}
DEFAULT_SIZE = 'large'
FEET_SHARE = 0.03               # quanto stanno sopra il fondo della stanza
WIDEN_MAX = {'normal': 80, 'large': 110, 'huge': 200}      # di quanto si puo' allargare al massimo la stanza per i gesti...
WIDEN_FROM = 1000               # ...usando meta' dello spazio oltre questa larghezza (alla tabella serve posto)
HAT_ROOM = 0.13                 # spazio sopra la testa, rispetto alla figura...
HAT_ON_ROOM = 0.22              # ...e quando porta un cappello
BASE_ROOM = 44                  # lo stesso per il Lingo di base, in punti del riquadro
UNDER_FEET = 0.05               # spazio sotto i piedi per l'ombra

# Misure in punti delle immagini. L'asse del corpo tiene il robot allo stesso posto quando cambia immagine (la
# cartellina sporge da un lato solo); centro e cima della testa servono per il cappello di Babbo Natale.
FRONT = {'axis': 153, 'head': (153, 1)}
# Di lato il busto e' fermo e le gambe (la stessa, disegnata due volte) oscillano dall'anca:
# 'forward' e' il verso del passo, 'leg_hip' l'anca dentro l'immagine della gamba, 'hips' dove va (prima la
# gamba lontana), 'rest' quanto e' gia' inclinata nel disegno (gradi, positivo = in avanti).
SIDES = {
    'left': {'forward': -1, 'axis': 156, 'head': (159, 3), 'leg_hip': (183, 261), 'hips': ((127, 258), (183, 261)), 'rest': -11.0},
    'right': {'forward': 1, 'axis': 94, 'head': (83, 13), 'leg_hip': (68, 263), 'hips': ((123, 258), (68, 261)), 'rest': -8.0},
}
LEG = 70                        # dall'anca al piede
SWING = 22.0                    # quanto oscillano le gambe (gradi)
FOOT_LIFT = 10                  # di quanto si solleva il piede che avanza
UNIT = ROBOT_H / 330            # da punti dell'immagine a unita' del riquadro
STRIDE = 2 * LEG * UNIT * math.sin(math.radians(SWING))        # spazio percorso in mezzo giro di passo
WALK_SPEED = 1.44               # punti a ogni scatto del tempo
STEP = math.pi * WALK_SPEED / STRIDE                            # cosi' i piedi non pattinano
_images = {}


class Pose:
    """Quello che serve per disegnare un'immagine del robot."""

    def __init__(self):
        self.bob = 0.0            # su e giu' (respiro e passi)
        self.lift = 0.0           # salto di gioia
        self.tilt = 0.0           # inclinazione in gradi (il saluto)
        self.step = 0.0           # fase della camminata (0 = fermo)
        self.look = 0.0           # da che parte cammina: -1 sinistra, 1 destra
        self.walking = False
        self.hat = ''             # il cappello della festa (vedi widgets/hats.py), '' = nessuno
        self.grounded = False     # sul pavimento di una stanza: ombra più grande e sfumata


def view_name(pose: Pose) -> str:
    """Di fronte da fermo; di lato, nel verso giusto, quando cammina."""
    if not pose.walking:
        return 'front'
    return 'left' if pose.look < 0 else 'right'


def legs(pose: Pose):
    """Le due gambe (prima la lontana): inclinazione in gradi e piede sollevato. In piu': quanto scende il corpo
    perche' il piede d'appoggio resti a terra."""
    swing, rising = SWING * math.sin(pose.step), math.cos(pose.step)
    pair = ((swing, FOOT_LIFT * max(0.0, rising)), (-swing, FOOT_LIFT * max(0.0, -rising)))
    stance = pair[1] if rising > 0 else pair[0]
    return pair, LEG * (1 - math.cos(math.radians(stance[0])))


def frame_image(name: str, height: int) -> QImage:
    """L'immagine ridotta (bene, una volta sola) all'altezza in pixel che serve."""
    key = (name, height)
    if key not in _images:
        source = QImage(f':/images/lingo/{name}.png')
        _images[key] = source.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)
    return _images[key]


def draw_hat(p: QPainter) -> None:
    """Cappello di Babbo Natale, appoggiato di sbieco sulla testa (riquadro logico di draw_robot)."""
    p.save()
    p.translate(50, 18)
    p.rotate(-9)
    p.translate(-50, -14)
    body = QPainterPath(QPointF(20, 13))
    body.cubicTo(QPointF(24, -6), QPointF(52, -14), QPointF(74, -6))
    body.cubicTo(QPointF(84, -2), QPointF(90, 8), QPointF(90, 20))
    body.lineTo(QPointF(80, 14))
    body.closeSubpath()
    p.setPen(QPen(QColor('#8e1620'), 1.4))
    g = QLinearGradient(QPointF(0, -10), QPointF(0, 16))
    g.setColorAt(0, QColor('#ef4b4b'))
    g.setColorAt(1, QColor('#c4232d'))
    p.setBrush(g)
    p.drawPath(body)
    fur = QRectF(14, 8, 68, 12)
    p.setPen(QPen(QColor('#cfd8e2'), 1.2))
    p.setBrush(QColor('#ffffff'))
    p.drawRoundedRect(fur, 6, 6)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(207, 216, 226, 130))
    for x in (24, 38, 52, 66):
        p.drawEllipse(QPointF(x, 14), 2.2, 1.6)
    p.setPen(QPen(QColor('#cfd8e2'), 1.2))
    p.setBrush(QColor('#ffffff'))
    p.drawEllipse(QPointF(91, 21), 6.2, 6.2)
    p.restore()


def draw_shadow(p: QPainter, pose: Pose, height: float, radius: float = 60) -> None:
    """L'ombra a terra; si stringe quando il robot sale."""
    squeeze = max(0.6, 1.0 - 0.02 * height)
    p.setPen(Qt.PenStyle.NoPen)
    if pose.grounded:
        p.save()
        p.translate(CENTER_X, GROUND - 4)
        p.scale(1.0, 0.15)                                   # un cerchio sfumato, schiacciato sul pavimento
        shadow = QRadialGradient(QPointF(0, 0), radius * squeeze)
        for stop, alpha in ((0, 170), (0.55, 120), (1, 0)):
            shadow.setColorAt(stop, QColor(0, 0, 0, alpha))
        p.setBrush(shadow)
        p.drawEllipse(QPointF(0, 0), radius * squeeze, radius * squeeze)
        p.restore()
    else:
        p.setBrush(QColor(0, 0, 0, 38))
        p.drawEllipse(QRectF(CENTER_X - 40 * squeeze, GROUND - 5, 80 * squeeze, 9))


def draw_player(p: QPainter, player: Player, pose: Pose) -> None:
    """Disegna un assistente fatto di immagini nello stesso riquadro logico, con i piedi nello stesso punto."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    width, height = player.robot.frame
    unit = LOGICAL_H / height
    left, top = CENTER_X - player.robot.feet[0] * unit, GROUND - player.robot.feet[1] * unit
    draw_shadow(p, pose, player.lift() * unit, min(60, max(player.robot.reach) * unit - 1))     # intera, mai tagliata ai lati
    scale = abs(p.worldTransform().m11()) or 1.0
    player.draw(p, QRectF(left, top, width * unit, LOGICAL_H), max(1, round(LOGICAL_H * scale * p.device().devicePixelRatioF())))
    head = player.head(smooth=True)
    if pose.hat and head and hats.fitted(pose.hat, player.robot.id):
        p.save()
        p.translate(left, top)
        p.scale(unit, unit)
        view = {'walk_left': 'left', 'walk_right': 'right'}.get(player.move, 'front')
        frame = player.image(max(1, round(LOGICAL_H * scale * p.device().devicePixelRatioF())))
        hats.wear(p, pose.hat, player.robot.id, view, head, frame, (width, height))
        p.restore()
    elif pose.hat and head and not hats.draw(p, pose.hat, player.robot.id,
                                          QPointF(left + head[0] * unit, top + head[1] * unit), unit,
                                          right=player.move == 'walk_right'):
        p.save()
        p.translate(left + head[0] * unit, top + head[1] * unit)
        p.scale(player.robot.hat, player.robot.hat)
        p.translate(-50, -5)
        draw_hat(p)
        p.restore()


def draw_robot(p: QPainter, pose: Pose) -> None:
    """Disegna il robot in un riquadro logico di 166 x 200 unita'."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    draw_shadow(p, pose, pose.bob + pose.lift)

    p.save()
    p.translate(CENTER_X, GROUND - pose.lift)
    p.rotate(pose.tilt)                                     # ci si inclina facendo perno sui piedi
    p.translate(-CENTER_X, -GROUND)

    scale = abs(p.worldTransform().m11()) or 1.0
    height = max(1, round(ROBOT_H * scale * p.device().devicePixelRatioF()))

    def put(name):
        image = frame_image(name, height)
        p.drawImage(QRectF(0, 0, image.width() * 330 / image.height(), 330), image)

    view = view_name(pose)
    measures = FRONT if view == 'front' else SIDES[view]
    left, top = CENTER_X - measures['axis'] * UNIT, GROUND - ROBOT_H - pose.bob
    p.save()
    p.translate(left, top)
    p.scale(UNIT, UNIT)                                     # da qui si lavora in punti dell'immagine
    drop = 0.0
    if view == 'front':
        put('front')
    else:
        pair, drop = legs(pose)
        p.setBrush(QColor(92, 102, 114))                    # lo snodo scuro dietro le anche
        for x, y in measures['hips']:
            p.drawEllipse(QRectF(x - 11, y + drop - 9, 22, 19))
        hip_x, hip_y = measures['leg_hip']
        for (x, y), (angle, lift) in zip(measures['hips'], pair):
            p.save()
            p.translate(x, y + drop - lift)
            p.rotate(-measures['forward'] * (angle - measures['rest']))
            p.translate(-hip_x, -hip_y)
            put(f'walk_{view}_leg')
            p.restore()
        p.translate(0, drop)
        put(f'walk_{view}_body')
    p.restore()

    head_x, head_top = measures['head']
    if pose.hat and hats.fitted(pose.hat, 'base'):
        image = frame_image('front' if view == 'front' else f'walk_{view}_body', height)
        p.translate(left, top + drop * UNIT)
        p.scale(UNIT, UNIT)
        hats.wear(p, pose.hat, 'base', view, measures['head'], image, (image.width() * 330 / image.height(), 330))
    elif pose.hat and not hats.draw(p, pose.hat, 'base',
                                  QPointF(left + head_x * UNIT, top + (head_top + drop) * UNIT), UNIT, right=view == 'right'):
        p.translate(left + head_x * UNIT, top + (head_top + drop) * UNIT)
        p.scale(1.05, 1.05)
        p.translate(-50, -8)                                # draw_hat ha la testa centrata in x=50, cima in y=8
        draw_hat(p)
    p.restore()


class QBubble(QWidget):
    """Il fumetto: si mette sopra (o sotto) il robot e sparisce da solo. Puo' avere un pulsante in fondo."""

    action_clicked = Signal()
    PILL_H = 26

    MAX_TEXT_WIDTH = 230
    TAIL = 9
    PAD = 11

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.__text = ''
        self.__tail_x = 0
        self.__below = False
        self.__pill_text = ''
        self.__pill = QRect()
        self.__timer = QTimer(self)
        self.__timer.setSingleShot(True)
        self.__timer.timeout.connect(self.hide)
        self.hide()

    @property
    def text(self) -> str:
        return self.__text

    def font_(self) -> QFont:
        font = QFont(self.font())
        font.setPointSizeF(max(9.0, font.pointSizeF()))
        return font

    def show_text(self, text: str, anchor: QRect, milliseconds: int = 0, action_label: str = '') -> None:
        self.__text = text
        self.__pill_text = action_label
        metrics = QFontMetrics(self.font_())
        text_rect = metrics.boundingRect(QRect(0, 0, self.MAX_TEXT_WIDTH, 2000), Qt.TextFlag.TextWordWrap, text)
        width = max(text_rect.width(), metrics.horizontalAdvance(action_label) + 24 if action_label else 0)
        width += 2 * self.PAD + 2
        height = text_rect.height() + 2 * self.PAD + self.TAIL + (self.PILL_H + 6 if action_label else 0)
        if action_label:
            width = min(width, self.MAX_TEXT_WIDTH + 2 * self.PAD + 2)
        self.resize(width, height)
        self.place(anchor)
        self.show()
        self.raise_()
        self.update()
        self.__timer.start(milliseconds or int(max(4200, 2600 + 55 * len(text))))

    def place(self, anchor: QRect) -> None:
        parent = self.parentWidget().rect()
        self.__below = anchor.top() - self.height() - 2 < 0
        y = anchor.bottom() + 2 if self.__below else anchor.top() - self.height() + 6
        x = anchor.center().x() - self.width() // 2
        x = max(4, min(x, parent.width() - self.width() - 4))
        self.move(x, max(0, min(y, parent.height() - self.height())))
        self.__tail_x = max(self.PAD + 6, min(anchor.center().x() - x, self.width() - self.PAD - 6))
        self.update()

    def stop(self) -> None:
        self.__timer.stop()
        self.hide()

    def mousePressEvent(self, event):
        if self.__pill_text and self.__pill.contains(event.position().toPoint()):
            self.stop()
            self.action_clicked.emit()
        else:
            self.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = QApplication.palette()
        body_h = self.height() - self.TAIL
        top = self.TAIL if self.__below else 0
        body = QRectF(1, top + 1, self.width() - 2, body_h - 2)
        path = QPainterPath()
        path.addRoundedRect(body, 12, 12)
        tail = QPolygonF()
        tx = float(self.__tail_x)
        if self.__below:
            tail << QPointF(tx - 7, top + 1) << QPointF(tx, 1) << QPointF(tx + 7, top + 1)
        else:
            tail << QPointF(tx - 7, body.bottom()) << QPointF(tx, self.height() - 1) << QPointF(tx + 7, body.bottom())
        path.addPolygon(tail)
        p.setPen(QPen(palette.color(palette.ColorRole.Mid), 1.4))
        p.setBrush(palette.color(palette.ColorRole.Base))
        p.drawPath(path.simplified())
        p.setPen(palette.color(palette.ColorRole.Text))
        p.setFont(self.font_())
        extra = (self.PILL_H + 6) if self.__pill_text else 0
        p.drawText(QRectF(self.PAD, top + self.PAD, self.width() - 2 * self.PAD, body_h - 2 * self.PAD - extra),
                   int(Qt.TextFlag.TextWordWrap), self.__text)
        if self.__pill_text:
            self.__pill = QRect(self.PAD, int(body.bottom()) - self.PILL_H - 7, self.width() - 2 * self.PAD, self.PILL_H)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(palette.color(palette.ColorRole.Highlight))
            p.drawRoundedRect(self.__pill, self.PILL_H / 2, self.PILL_H / 2)
            p.setPen(palette.color(palette.ColorRole.HighlightedText))
            p.drawText(self.__pill, int(Qt.AlignmentFlag.AlignCenter), self.__pill_text)


class _AskEdit(QLineEdit):
    closed = Signal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.closed.emit()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.closed.emit()


class QAskBox(QWidget):
    """La casella dove scrivere una domanda a Lingo: compare come un fumetto sopra il robot."""

    submitted = Signal(str)
    WIDTH, HEIGHT, TAIL = 270, 50, 9

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.resize(self.WIDTH, self.HEIGHT + self.TAIL)
        self.edit = _AskEdit(self)
        self.edit.setGeometry(10, 8, self.WIDTH - 20, self.HEIGHT - 16)
        self.edit.setMaxLength(300)
        self.edit.returnPressed.connect(self.send)
        self.edit.closed.connect(self.hide)
        self.__tail_x = self.WIDTH // 2
        self.__below = False
        self.hide()

    def set_placeholder(self, text: str) -> None:
        self.edit.setPlaceholderText(text)

    def send(self) -> None:
        text = self.edit.text().strip()
        self.edit.clear()
        self.hide()
        if text:
            self.submitted.emit(text)

    def open_at(self, anchor: QRect) -> None:
        self.place(anchor)
        self.show()
        self.raise_()
        self.edit.setFocus()

    def place(self, anchor: QRect) -> None:
        parent = self.parentWidget().rect()
        self.__below = anchor.top() - self.height() - 2 < 0
        y = anchor.bottom() + 2 if self.__below else anchor.top() - self.height() + 6
        x = max(4, min(anchor.center().x() - self.width() // 2, parent.width() - self.width() - 4))
        self.move(x, max(0, min(y, parent.height() - self.height())))
        self.__tail_x = max(20, min(anchor.center().x() - x, self.width() - 20))
        self.edit.setGeometry(10, (self.TAIL if self.__below else 0) + 8, self.WIDTH - 20, self.HEIGHT - 16)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = QApplication.palette()
        top = self.TAIL if self.__below else 0
        body = QRectF(1, top + 1, self.width() - 2, self.HEIGHT - 2)
        path = QPainterPath()
        path.addRoundedRect(body, 14, 14)
        tail = QPolygonF()
        tx = float(self.__tail_x)
        if self.__below:
            tail << QPointF(tx - 7, top + 1) << QPointF(tx, 1) << QPointF(tx + 7, top + 1)
        else:
            tail << QPointF(tx - 7, body.bottom()) << QPointF(tx, self.height() - 1) << QPointF(tx + 7, body.bottom())
        path.addPolygon(tail)
        p.setPen(QPen(palette.color(palette.ColorRole.Highlight), 1.8))
        p.setBrush(palette.color(palette.ColorRole.Base))
        p.drawPath(path.simplified())


class QAssistant(QWidget):
    """Il robot: vive sopra la finestra, si anima, cammina da solo, si puo' trascinare e cliccare."""

    chosen = Signal(str)          # la voce scelta nel menu
    moved = Signal()              # l'utente l'ha spostato (per ricordare dove l'ha messo)
    tip_wanted = Signal()         # e' ora di dire una frase da solo
    question_asked = Signal(str)  # una domanda scritta dall'utente
    action_clicked = Signal()     # il pulsante nel fumetto
    ask_opened = Signal()

    WIDTH, HEIGHT = 166, 200       # il Lingo di base

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.size_name = DEFAULT_SIZE   # la grandezza scelta dall'utente (SIZES)
        self.__scale = 0.0              # punti dello schermo per ogni punto dell'immagine (assistenti di immagini)
        self.__feet = GROUND            # a che altezza del riquadro appoggia i piedi
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(ASSISTANT_NAME)
        self.menu_provider = lambda: []
        self.bubble = QBubble(parent)
        self.ask_box = QAskBox(parent)
        self.ask_box.submitted.connect(self.question_asked)
        self.bubble.action_clicked.connect(self.action_clicked)

        self.pose = Pose()
        self.player = None              # le movenze di un altro assistente (None = il Lingo di base)
        self.thinking = False           # sta aspettando la risposta a una domanda
        self.home = None                # la stanza, se deve starci sempre (None = libero di girare)
        self.den = None                 # la stanza dove, da libero, va e viene quando vuole
        self.visiting = False           # e' libero e adesso si riposa nella stanza
        self.__roam_y = None            # a che altezza girava prima di andare nella stanza
        self.still = False              # "resta fermo": non cammina da solo
        self.quiet = False              # "non parlare da solo"
        self.__t = 0
        self.__wave_left = 0
        self.__happy_left = 0
        self.__target_x = None
        self.__target_y = 0
        self.__walk_x = self.__walk_y = 0.0       # posizione con i decimali mentre cammina
        self.__wander_left = 500
        self.__chat_left = 1800
        self.__press = None
        self.__dragging = False
        self.__menu_open = False
        self.__going_home = False

        self.__timer = QTimer(self)
        self.__timer.setInterval(TICK_MS)
        self.__timer.timeout.connect(self.tick)
        self.__timer.start()

        parent.installEventFilter(self)

    def set_robot(self, robot) -> None:
        """Cambia assistente (None = il Lingo di base)."""
        self.player = Player(robot) if robot is not None else None
        self.fit()
        self.stand_at_home()
        self.clamp()
        self.update()

    def set_hat(self, name: str) -> None:
        if name != self.pose.hat:
            self.pose.hat = name
            self.fit()
            self.stand_at_home()
            self.update()

    def set_size(self, name: str) -> None:
        """Cambia la grandezza (solo per gli assistenti di immagini): si vede subito."""
        self.size_name = name if name in SIZES else DEFAULT_SIZE
        self.fit()
        self.stand_at_home()
        self.clamp()
        self.update()

    def __back_to_base(self) -> None:
        if self.player is None:
            self.set_robot(None)

    # --- grandezza ------------------------------------------------------------------------------------------------

    def fit(self) -> None:
        """Da' alla figura la grandezza giusta per la stanza, tenendo i piedi dove sono. I gesti devono starci tutti."""
        room = self.den if self.den is not None and not self.den.isHidden() else None
        extra = 0
        if self.player is None:
            room_above = BASE_ROOM if self.pose.hat else 0          # con il cappello serve un po' di cielo
            width, height, feet, self.__scale = self.WIDTH, self.HEIGHT + room_above, GROUND + room_above, 0.0
        else:
            robot = self.player.robot
            body, reach = robot.feet[1] - robot.top, max(robot.reach)
            if room is None:
                self.__scale = self.HEIGHT / robot.frame[1]
            else:
                self.__scale = SIZES[self.size_name] * (room.height() - room.TOP - room.BOTTOM) / body
                space = room.WIDTH - room.EDGE
                extra = max(0, min(math.ceil(2 * reach * self.__scale) - space, WIDEN_MAX[self.size_name],
                                   (self.parentWidget().width() - WIDEN_FROM) // 2))
                self.__scale = min(self.__scale, (space + extra) / (2 * reach))
            tall = body * self.__scale
            feet = round(tall * (1 + (HAT_ON_ROOM if self.pose.hat else HAT_ROOM)))
            width, height = max(2, round(2 * reach * self.__scale)), feet + max(6, round(tall * UNDER_FEET))
        if room is not None:
            room.widen(extra)
        if self.size() != QSize(width, height) or self.__feet != feet:
            x, y = self.x() + self.width() / 2, self.y() + self.__feet
            self.__feet = feet
            self.setFixedSize(width, height)
            self.move(round(x - width / 2), round(y - feet))

    def figure(self) -> QRect:
        """Dove si vede la figura, senza lo spazio tenuto per il cappello: il fumetto parte da li'."""
        box = self.geometry()
        if self.player is None:
            box.setTop(box.top() + int(self.__feet - GROUND))
        elif not self.pose.hat:
            box.setTop(box.top() + round(self.__feet * HAT_ROOM / (1 + HAT_ROOM)) - 8)     # il fumetto non copre la testa
        return box

    def __react(self, wave: bool, happy: bool, point: bool = False) -> None:
        if self.player is not None and (wave or happy or point):
            self.player.play(*[m for m, on in (('wave', wave), ('point', point), ('happy', happy and not point)) if on])

    def __doing(self) -> str:
        """La movenza adatta a quello che succede adesso."""
        if self.pose.walking:
            return 'walk_left' if self.pose.look < 0 else 'walk_right'
        if self.thinking:
            return 'think'
        if self.ask_box.isVisible():
            return 'type'
        return 'talk' if self.bubble.isVisible() else 'idle'

    # --- posizione ----------------------------------------------------------------------------------------------

    def limits(self) -> QRect:
        parent = self.parentWidget().rect()
        return QRect(0, 0, max(0, parent.width() - self.width()), max(0, parent.height() - self.height()))

    def clamp(self) -> None:
        box = self.limits()
        self.move(max(0, min(self.x(), box.width())), max(0, min(self.y(), box.height())))
        self.follow_bubble()

    def put_default(self) -> None:
        box = self.limits()
        self.move(box.width() - 24, box.height() - 12)
        self.clamp()

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.fit()
            if self.__room() is None and event.oldSize().height() > 0:      # tiene i piedi alla stessa distanza dal fondo
                self.move(self.x(), self.y() + event.size().height() - event.oldSize().height())
            self.clamp()
        elif obj is self.den and event.type() in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
            self.fit()
            self.stand_at_home()
            if self.__room() is None:
                self.clamp()
        return super().eventFilter(obj, event)

    def settle(self, room, free: bool = False) -> None:
        """Va a stare in una stanza. Fermo, oppure libero ('free'): esce, gira per la finestra e ci torna quando vuole."""
        if self.den is not None:
            self.den.removeEventFilter(self)
        self.den = room
        self.home = None if free else room
        self.visiting = False
        self.__target_x = None
        if room is not None:
            room.installEventFilter(self)
        self.fit()
        if free:
            self.visiting = self.inside_den()               # se e' gia' li' ci resta un momento, poi esce
            self.__wander_left = random.randint(90, 200)
        self.stand_at_home()
        self.__ground()

    def __room(self):
        """La stanza in cui si trova adesso (None = e' in giro)."""
        return self.home or (self.den if self.visiting else None)

    def __ground(self) -> None:
        """Sul pavimento della stanza l'ombra e' piu' grande."""
        self.pose.grounded = self.__room() is not None and not self.__dragging
        self.update()

    def inside_den(self) -> bool:
        if self.den is None or self.den.isHidden():
            return False
        return QRect(self.den.mapTo(self.parentWidget(), QPoint(0, 0)), self.den.size()).contains(self.geometry().center())

    def __den_spot(self) -> QPoint:
        """Il suo posto nella stanza, con i piedi sul pavimento."""
        corner = self.den.mapTo(self.parentWidget(), QPoint(0, 0))
        x = corner.x() + (self.den.width() - self.den.EDGE - self.width()) // 2
        if self.player is None:
            return QPoint(x, corner.y() + self.den.height() - (self.HEIGHT - int(GROUND)) - 26 - int(self.__feet))
        drawn = self.den.height() - self.den.TOP - self.den.BOTTOM
        return QPoint(x, corner.y() + self.den.TOP + round(drawn * (1 - FEET_SHARE)) - self.__feet)

    def stand_at_home(self) -> None:
        if self.den is None or self.__dragging:
            return
        if self.__room() is None:
            if self.__going_home:                           # la finestra cambia misura mentre sta rientrando
                self.go_home()
            return
        self.move(self.__den_spot())
        self.follow_bubble()

    def visit(self) -> None:
        """E' libero e l'utente l'ha messo nella stanza: ci resta un po'."""
        self.visiting = True
        self.__wander_left = random.randint(900, 2000)
        self.stand_at_home()
        self.__ground()

    def go_home(self) -> None:
        """Da libero, torna da solo nella stanza."""
        if self.den is None or self.den.isHidden():
            return
        if not self.__going_home:
            self.__roam_y = self.y()
        spot = self.__den_spot()
        self.walk_to(spot.x(), spot.y())
        self.__going_home = True

    def wander(self) -> None:
        """Un giretto: esce dalla stanza, oppure cammina per la finestra o torna a casa."""
        self.__wander_left = random.randint(600, 1300)
        away = self.limits().width()
        if self.den is not None and not self.den.isHidden():
            if not self.visiting and random.random() < 0.4:
                self.go_home()
                return
            away = max(0, self.den.mapTo(self.parentWidget(), QPoint(0, 0)).x() - self.width())      # fuori dalla stanza
        self.walk_to(random.randint(0, away), self.__roam_y if self.visiting else None)

    def follow_bubble(self) -> None:
        if self.bubble.isVisible():
            self.bubble.place(self.figure())
        if self.ask_box.isVisible():
            self.ask_box.place(self.figure())

    # --- parlare e muoversi ---------------------------------------------------------------------------------------

    def say(self, text: str, milliseconds: int = 0, wave: bool = False, happy: bool = False,
            action_label: str = '') -> None:
        if not self.isVisible():
            return
        self.bubble.show_text(text, self.figure(), milliseconds, action_label)
        if wave:
            self.__wave_left = 70
        if happy:
            self.__happy_left = 60
        self.__react(wave, happy, bool(action_label))
        self.__chat_left = random.randint(1800, 3600)

    def shut_up(self) -> None:
        self.bubble.stop()

    def open_ask(self, placeholder: str = '') -> None:
        """Fa comparire la casella per scrivere una domanda."""
        if not self.isVisible():
            return
        self.bubble.stop()
        if placeholder:
            self.ask_box.set_placeholder(placeholder)
        self.ask_box.open_at(self.figure())
        self.ask_opened.emit()

    def walk_to(self, x: int, y: int = None) -> None:
        self.__target_x = max(0, min(x, self.limits().width()))
        self.__target_y = max(0, min(self.y() if y is None else y, self.limits().height()))
        self.__walk_x, self.__walk_y = float(self.x()), float(self.y())
        self.__going_home = False
        self.visiting = False
        self.__ground()

    @property
    def walking(self) -> bool:
        return self.__target_x is not None

    def setVisible(self, visible: bool) -> None:
        super().setVisible(visible)
        if not visible:
            self.bubble.stop()
            self.ask_box.hide()

    # --- animazione ----------------------------------------------------------------------------------------------

    def tick(self) -> None:
        if not self.isVisible():
            return
        self.__t += 1
        pose = self.pose

        # respiro / passetti
        walking = self.__target_x is not None
        if walking:
            dx = self.__target_x - self.__walk_x
            speed = WALK_SPEED
            if self.player is not None:                     # piu' e' grande, piu' lunghi sono i passi
                speed = self.player.robot.walk_speed * TICK_MS / 1000 * self.__scale * self.player.robot.frame[1] / LOGICAL_H
            dy = self.__target_y - self.__walk_y
            distance = math.hypot(dx, dy)
            if distance <= speed:
                self.move(self.__target_x, self.__target_y)
                self.__target_x = None
                if self.__going_home:
                    self.__going_home = False
                    self.visit()
            else:
                self.__walk_x += speed * dx / distance
                self.__walk_y += speed * dy / distance
                self.move(round(self.__walk_x), round(self.__walk_y))
                if abs(dx) > 1:
                    pose.look = 1.0 if dx > 0 else -1.0
            self.follow_bubble()
        pose.walking = self.__target_x is not None
        if pose.walking:
            pose.step += STEP
            pose.bob = 0.0                # il su e giu' viene gia' dalle gambe
        else:
            pose.step = 0.0
            pose.bob = 1.6 * math.sin(self.__t * 0.07)

        # saluto: dondola un po'
        if self.__wave_left > 0:
            self.__wave_left -= 1
        pose.tilt = 5.0 * math.sin(self.__t * 0.35) if self.__wave_left > 0 and not pose.walking else 0.0

        # contento: saltella
        if self.__happy_left > 0:
            self.__happy_left -= 1
        pose.lift = 9.0 * abs(math.sin(self.__t * 0.3)) if self.__happy_left > 0 else 0.0

        if self.player is not None:
            self.player.advance(TICK_MS / 1000, self.__doing())

        # ogni tanto va a fare un giretto, o dice una frase
        busy = self.__dragging or self.__menu_open or self.bubble.isVisible() or self.ask_box.isVisible()
        if not busy and not self.still and self.home is None and not walking:
            self.__wander_left -= 1
            if self.__wander_left <= 0:
                self.wander()
        if not busy and not self.quiet:
            self.__chat_left -= 1
            if self.__chat_left <= 0:
                self.__chat_left = random.randint(2400, 4800)
                self.tip_wanted.emit()

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        if self.player is not None:
            size = self.__scale * self.player.robot.frame[1] / LOGICAL_H
            p.translate(self.width() / 2, self.__feet)
            p.scale(size, size)
            p.translate(-CENTER_X, -GROUND)
            draw_player(p, self.player, self.pose)
            if self.player.broken:                             # immagini rovinate o cancellate: torna il Lingo di base
                self.player = None
                QTimer.singleShot(0, self, self.__back_to_base)
            return
        p.translate(0, self.__feet - GROUND)
        draw_robot(p, self.pose)

    # --- mouse ---------------------------------------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.__press = event.globalPosition().toPoint()
            self.__origin = self.pos()
            self.__dragging = False
            self.__target_x = None
            self.__going_home = False
            event.accept()

    def mouseMoveEvent(self, event):
        if self.__press is None:
            return
        delta = event.globalPosition().toPoint() - self.__press
        if not self.__dragging and delta.manhattanLength() > 5:
            self.__dragging = True
            self.visiting = False
            self.__ground()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if self.__dragging:
            self.move(self.__origin + delta)
            self.clamp()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.__press is None:
            return
        dragged = self.__dragging
        self.__press = None
        self.__dragging = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if dragged:
            self.moved.emit()
        else:
            self.show_menu()

    def mouseDoubleClickEvent(self, event):
        self.__wave_left = 60
        self.__happy_left = 60
        self.__react(True, True)

    @staticmethod
    def run_menu(menu: QMenu, pos: QPoint):
        """Apre il menu e aspetta la scelta (nei test si sostituisce, perche' e' una finestra che blocca)."""
        return menu.exec(pos)

    def fill_menu(self, menu: QMenu, entries: list) -> None:
        """Le voci: (nome interno, testo, spunta o None); al posto della spunta un elenco apre un sottomenu."""
        for entry in entries:
            if entry is None:
                menu.addSeparator()
                continue
            key, text, checked = entry
            if isinstance(checked, list):
                self.fill_menu(menu.addMenu(text), checked)
                continue
            action = menu.addAction(text)
            if checked is not None:
                action.setCheckable(True)
                action.setChecked(checked)
            action.setData(key)

    def show_menu(self) -> None:
        entries = self.menu_provider()
        if not entries:
            return
        menu = QMenu(self)
        self.fill_menu(menu, entries)
        self.__menu_open = True
        self.bubble.stop()
        # il menu si apre sopra il robot se in basso non c'e' spazio
        pos = self.mapToGlobal(QPoint(self.width() // 2, self.height() // 2))
        picked = self.run_menu(menu, pos)
        self.__menu_open = False
        if picked is not None:
            self.chosen.emit(str(picked.data()))
