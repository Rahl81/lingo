# -*- coding: utf-8 -*-
"""Lingo, il piccolo robot assistente: disegnato qui con QPainter (nessuna immagine), si muove, parla con un fumetto
e, se ci si clicca, propone le azioni piu' semplici. Le frasi le scrive il programma: non usa nessuna IA."""

import math
import random

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QWidget

ASSISTANT_NAME = 'Lingo'

TICK_MS = 33                    # circa 30 immagini al secondo
LOGICAL_W, LOGICAL_H = 100.0, 130.0

OUTLINE = QColor('#8da2b5')
WHITE_TOP, WHITE_BOTTOM = QColor('#ffffff'), QColor('#d6e0ea')
VISOR = QColor('#14263b')
GLOW = QColor('#4fc3ff')
GLOBE = QColor('#3b82f6')
LAND = QColor('#4ade80')
GREY = QColor('#9aa8b6')


def _grad(rect: QRectF, top=WHITE_TOP, bottom=WHITE_BOTTOM) -> QLinearGradient:
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    g.setColorAt(0, top)
    g.setColorAt(1, bottom)
    return g


class Pose:
    """Quello che serve per disegnare un'immagine del robot."""

    def __init__(self):
        self.bob = 0.0            # su e giu' (unita' logiche)
        self.blink = 1.0          # 1 = occhi aperti, 0 = chiusi
        self.happy = False        # occhi a mezzaluna
        self.mouth = 0.0          # 0 = sorriso, 1 = bocca aperta
        self.wave = -1000.0       # angolo del braccio destro, -1000 = a riposo
        self.step = 0.0           # fase della camminata (0 = fermo)
        self.glow = 0.5           # luce dell'antenna
        self.look = 0.0           # sguardo a sinistra/destra (-1..1)
        self.walking = False
        self.hat = False          # cappello di Babbo Natale (tema Natale)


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


def draw_robot(p: QPainter, pose: Pose) -> None:
    """Disegna il robot in un riquadro logico di 100 x 130 unita'."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    outline = QPen(OUTLINE, 1.6)
    outline.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(Qt.PenStyle.NoPen)

    # ombra a terra (si stringe quando il robot sale)
    squeeze = 1.0 - 0.06 * pose.bob
    p.setBrush(QColor(0, 0, 0, 38))
    p.drawEllipse(QRectF(50 - 22 * squeeze, 122, 44 * squeeze, 7))

    p.save()
    p.translate(0, 8 - pose.bob)

    # piedi
    lift = 2.2 * math.sin(pose.step) if pose.walking else 0.0
    p.setPen(outline)
    for cx, dy in ((40, max(0.0, lift)), (60, max(0.0, -lift))):
        foot = QRectF(cx - 8, 104 - dy, 16, 9)
        p.setBrush(_grad(foot, GREY.lighter(130), GREY))
        p.drawRoundedRect(foot, 4.5, 4.5)

    # braccio sinistro (dal punto di vista di chi guarda: a destra del disegno e' il braccio "che saluta")
    def arm(shoulder_x, angle):
        p.save()
        p.translate(shoulder_x, 80)
        p.rotate(angle)
        rect = QRectF(-4, -3, 8, 20)
        p.setBrush(_grad(rect))
        p.setPen(outline)
        p.drawRoundedRect(rect, 4, 4)
        p.restore()

    swing = 10 * math.sin(pose.step) if pose.walking else 0.0
    arm(31, 18 + swing)
    # corpo
    body = QRectF(30, 72, 40, 36)
    p.setPen(outline)
    p.setBrush(_grad(body))
    p.drawRoundedRect(body, 13, 13)
    # schermo sul petto con la scritta "A文"
    screen = QRectF(39, 80, 22, 15)
    p.setBrush(VISOR)
    p.setPen(QPen(GREY, 1.2))
    p.drawRoundedRect(screen, 4, 4)
    p.setPen(GLOW)
    font = QFont('Segoe UI', 1)
    font.setFamilies(['Segoe UI', 'Microsoft YaHei UI', 'Yu Gothic UI', 'MS Gothic', 'SimSun'])   # servono per il 文
    font.setPointSizeF(6.2)
    font.setBold(True)
    p.setFont(font)
    label = 'A文' if QFontMetrics(font).inFontUcs4(0x6587) else 'Aa'      # senza font cinese niente quadratini
    p.drawText(screen, Qt.AlignmentFlag.AlignCenter, label)
    # cintura
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(GLOW.darker(120))
    p.drawRoundedRect(QRectF(33, 100, 34, 3.2), 1.6, 1.6)

    # braccio destro (quello che saluta)
    if pose.wave > -999:
        arm(69, pose.wave)
    else:
        arm(69, -18 - swing)

    # testa grande e tonda
    head = QRectF(12, 8, 76, 62)
    p.setPen(outline)
    p.setBrush(_grad(head))
    p.drawRoundedRect(head, 30, 28)

    # fascia delle cuffie e auricolari
    band = QPainterPath()
    band.arcMoveTo(QRectF(12, 6, 76, 66), 25)
    band.arcTo(QRectF(12, 6, 76, 66), 25, 130)
    p.setPen(QPen(GREY, 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(band)
    # auricolare sinistro con il mondo
    p.setPen(QPen(OUTLINE, 1.4))
    p.setBrush(GLOBE)
    p.drawEllipse(QRectF(4, 30, 16, 16))
    p.setPen(QPen(LAND, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawArc(QRectF(7, 33, 10, 10), 40 * 16, 110 * 16)
    p.drawArc(QRectF(7, 33, 10, 10), 215 * 16, 70 * 16)
    # auricolare destro
    p.setPen(QPen(OUTLINE, 1.4))
    p.setBrush(_grad(QRectF(81, 32, 13, 13), GREY.lighter(120), GREY))
    p.drawEllipse(QRectF(81, 32, 13, 13))

    # antenna con luce (sotto il cappello non si vede)
    if not pose.hat:
        p.setPen(QPen(GREY, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(50, 8), QPointF(50, -2))
        light = QColor(GLOW)
        light.setAlphaF(0.35 + 0.65 * pose.glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(79, 195, 255, int(60 * pose.glow)))
        p.drawEllipse(QPointF(50, -4), 6.5, 6.5)
        p.setBrush(light)
        p.drawEllipse(QPointF(50, -4), 3.6, 3.6)


    # visiera scura con occhi e bocca
    visor = QRectF(21, 22, 58, 36)
    p.setBrush(VISOR)
    p.setPen(QPen(QColor('#0b1726'), 1.2))
    p.drawRoundedRect(visor, 16, 16)
    shift = 1.8 * pose.look
    for cx in (37 + shift, 63 + shift):
        if pose.happy:
            p.setPen(QPen(GLOW, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(cx - 6.5, 33, 13, 12), 20 * 16, 140 * 16)
        else:
            open_h = max(1.0, 15.0 * pose.blink)
            eye = QRectF(cx - 6.5, 40 - open_h / 2, 13, open_h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(GLOW)
            p.drawRoundedRect(eye, 6.5, min(6.5, open_h / 2))
            if pose.blink > 0.5:
                p.setBrush(QColor(255, 255, 255, 230))
                p.drawEllipse(QPointF(cx - 1.8 + shift * 0.3, 36.5), 2.1, 2.1)
    # bocca
    p.setPen(QPen(GLOW, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if pose.mouth > 0.15:
        p.setBrush(GLOW.darker(160))
        p.drawEllipse(QRectF(45, 49, 10, 2 + 6 * pose.mouth))
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(43, 44, 14, 8), 200 * 16, 140 * 16)
    if pose.hat:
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
        self.move(x, max(0, y))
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
        self.move(x, max(0, y))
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

    WIDTH, HEIGHT = 96, 125

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(ASSISTANT_NAME)
        self.menu_provider = lambda: []
        self.bubble = QBubble(parent)
        self.ask_box = QAskBox(parent)
        self.ask_box.submitted.connect(self.question_asked)
        self.bubble.action_clicked.connect(self.action_clicked)

        self.pose = Pose()
        self.pose.hat = False
        self.still = False              # "resta fermo": non cammina da solo
        self.quiet = False              # "non parlare da solo"
        self.__t = 0
        self.__blink_left = 80
        self.__blink_phase = 0
        self.__wave_left = 0
        self.__happy_left = 0
        self.__target_x = None
        self.__wander_left = 500
        self.__chat_left = 1800
        self.__press = None
        self.__dragging = False
        self.__menu_open = False

        self.__timer = QTimer(self)
        self.__timer.setInterval(TICK_MS)
        self.__timer.timeout.connect(self.tick)
        self.__timer.start()

        parent.installEventFilter(self)

    # --- posizione ----------------------------------------------------------------------------------------------

    def limits(self) -> QRect:
        parent = self.parentWidget().rect()
        return QRect(0, 0, max(0, parent.width() - self.WIDTH), max(0, parent.height() - self.HEIGHT))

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
            self.clamp()
        return super().eventFilter(obj, event)

    def follow_bubble(self) -> None:
        if self.bubble.isVisible():
            self.bubble.place(self.geometry())
        if self.ask_box.isVisible():
            self.ask_box.place(self.geometry())

    # --- parlare e muoversi ---------------------------------------------------------------------------------------

    def say(self, text: str, milliseconds: int = 0, wave: bool = False, happy: bool = False,
            action_label: str = '') -> None:
        if not self.isVisible():
            return
        self.bubble.show_text(text, self.geometry(), milliseconds, action_label)
        if wave:
            self.__wave_left = 70
        if happy:
            self.__happy_left = 60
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
        self.ask_box.open_at(self.geometry())
        self.ask_opened.emit()

    def walk_to(self, x: int) -> None:
        self.__target_x = max(0, min(x, self.limits().width()))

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
        pose.walking = walking
        if walking:
            pose.step += 0.55
            pose.bob = 1.6 * abs(math.sin(pose.step))
            dx = self.__target_x - self.x()
            if abs(dx) <= 2.5:
                self.move(self.__target_x, self.y())
                self.__target_x = None
                pose.step = 0.0
            else:
                self.move(self.x() + (2.4 if dx > 0 else -2.4), self.y())
                pose.look = 1.0 if dx > 0 else -1.0
            self.follow_bubble()
        else:
            pose.bob = 1.6 * math.sin(self.__t * 0.07)
            pose.look = 0.6 * math.sin(self.__t * 0.013)

        # antenna
        pose.glow = (math.sin(self.__t * 0.12) + 1) / 2

        # occhi che sbattono
        self.__blink_left -= 1
        if self.__blink_left <= 0 and self.__blink_phase == 0:
            self.__blink_phase = 1
        if self.__blink_phase:
            self.__blink_phase += 1
            pose.blink = abs(1.0 - (self.__blink_phase - 1) / 3.0) if self.__blink_phase <= 7 else 1.0
            if self.__blink_phase > 7:
                self.__blink_phase = 0
                self.__blink_left = random.randint(70, 190)
                pose.blink = 1.0

        # saluto con il braccio
        if self.__wave_left > 0:
            self.__wave_left -= 1
            pose.wave = -150 + 22 * math.sin(self.__t * 0.55)
        else:
            pose.wave = -1000.0

        # contento
        if self.__happy_left > 0:
            self.__happy_left -= 1
        pose.happy = self.__happy_left > 0

        # bocca che parla mentre c'e' il fumetto
        pose.mouth = abs(math.sin(self.__t * 0.6)) if self.bubble.isVisible() else 0.0

        # ogni tanto va a fare un giretto, o dice una frase
        busy = self.__dragging or self.__menu_open or self.bubble.isVisible() or self.ask_box.isVisible()
        if not busy and not self.still and not walking:
            self.__wander_left -= 1
            if self.__wander_left <= 0:
                self.__wander_left = random.randint(600, 1300)
                box = self.limits()
                self.walk_to(random.randint(0, box.width()))
        if not busy and not self.quiet:
            self.__chat_left -= 1
            if self.__chat_left <= 0:
                self.__chat_left = random.randint(2400, 4800)
                self.tip_wanted.emit()

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.scale(self.width() / LOGICAL_W, self.height() / LOGICAL_H)
        draw_robot(p, self.pose)

    # --- mouse ---------------------------------------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.__press = event.globalPosition().toPoint()
            self.__origin = self.pos()
            self.__dragging = False
            self.__target_x = None
            event.accept()

    def mouseMoveEvent(self, event):
        if self.__press is None:
            return
        delta = event.globalPosition().toPoint() - self.__press
        if not self.__dragging and delta.manhattanLength() > 5:
            self.__dragging = True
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

    @staticmethod
    def run_menu(menu: QMenu, pos: QPoint):
        """Apre il menu e aspetta la scelta (nei test si sostituisce, perche' e' una finestra che blocca)."""
        return menu.exec(pos)

    def show_menu(self) -> None:
        entries = self.menu_provider()
        if not entries:
            return
        menu = QMenu(self)
        for entry in entries:
            if entry is None:
                menu.addSeparator()
                continue
            key, text, checked = entry
            action = menu.addAction(text)
            if checked is not None:
                action.setCheckable(True)
                action.setChecked(checked)
            action.setData(key)
        self.__menu_open = True
        self.bubble.stop()
        # il menu si apre sopra il robot se in basso non c'e' spazio
        pos = self.mapToGlobal(QPoint(self.width() // 2, self.height() // 2))
        picked = self.run_menu(menu, pos)
        self.__menu_open = False
        if picked is not None:
            self.chosen.emit(str(picked.data()))
