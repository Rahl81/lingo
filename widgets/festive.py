# -*- coding: utf-8 -*-
"""Decorazioni del tema Natale: una ghirlanda di lucine in alto, neve che cade e un po' di neve in basso.

Sono disegnate sopra la finestra e non intercettano il mouse. Si ridisegnano solo le zone che cambiano
(fiocchi e lucine), cosi' costano pochissimo. Se la finestra e' ridotta a icona o nascosta si fermano."""

import math
import random
from typing import List

from PySide6.QtCore import QEvent, QObject, QPointF, QRect, QRectF, QTimer, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget

TICK_MS = 70
FLAKES = 46
BULBS = [QColor('#e03a3a'), QColor('#2fb457'), QColor('#f5c431'), QColor('#3a8fe0')]
GARLAND_H = 18
SPAN = 150                     # larghezza di un festone della ghirlanda
DRIFT_H = 9


class Flake:
    __slots__ = ('x', 'y', 'r', 'speed', 'phase', 'sway')

    def __init__(self, width: int, height: int, random_y: bool = True):
        self.x = random.uniform(0, max(1, width))
        self.y = random.uniform(0, max(1, height)) if random_y else random.uniform(-20, 0)
        self.r = random.uniform(1.4, 3.4)
        self.speed = random.uniform(0.9, 2.4) * (0.6 + self.r / 4)
        self.phase = random.uniform(0, 6.28)
        self.sway = random.uniform(0.2, 0.7)

    def rect(self) -> QRect:
        s = int(self.r) + 3
        return QRect(int(self.x) - s, int(self.y) - s, 2 * s, 2 * s)


class FestiveOverlay(QWidget):
    """Ghirlanda, neve e un po' di neve a terra, sopra il contenuto del widget padre."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.flakes: List[Flake] = []
        self.t = 0
        self.__timer = QTimer(self)
        self.__timer.setInterval(TICK_MS)
        self.__timer.timeout.connect(self.tick)
        parent.installEventFilter(self)
        self.fit()
        self.show()

    # --- posizione ----------------------------------------------------------------------------------------------

    def fit(self) -> None:
        parent = self.parentWidget()
        self.setGeometry(parent.rect())
        self.flakes = [Flake(self.width(), self.height()) for _ in range(max(12, min(FLAKES, self.width() // 22)))]
        self.raise_()

    def eventFilter(self, obj, event):
        if obj is self.parentWidget():
            if event.type() == QEvent.Type.Resize:
                self.fit()
            elif event.type() in (QEvent.Type.ChildAdded, QEvent.Type.ChildPolished):
                pass
        return False

    def showEvent(self, event):
        self.__timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.__timer.stop()
        super().hideEvent(event)

    # --- animazione ---------------------------------------------------------------------------------------------

    def bulb_positions(self):
        """(centro, colore, indice) di ogni lucina della ghirlanda."""
        width = self.width()
        n = max(1, math.ceil(width / SPAN))
        span = width / n
        result = []
        index = 0
        for k in range(n):
            x0 = k * span
            for j in range(1, 7):
                u = j / 7
                x = x0 + u * span
                y = 3 + 8 * math.sin(math.pi * u)          # festone che pende
                result.append((QPointF(x, y + 4), BULBS[index % len(BULBS)], index))
                index += 1
        return result

    def tick(self) -> None:
        window = self.window()
        if window.isMinimized() or not self.isVisible():
            return
        self.t += 1
        for f in self.flakes:
            self.update(f.rect())
            f.y += f.speed
            f.x += math.sin(self.t * 0.08 + f.phase) * f.sway
            if f.y > self.height() - DRIFT_H + 2:
                f.x = random.uniform(0, self.width())
                f.y = random.uniform(-20, -2)
            self.update(f.rect())
        if self.t % 6 == 0:                                  # le lucine si accendono a turno
            self.update(QRect(0, 0, self.width(), GARLAND_H + 8))

    # --- disegno ------------------------------------------------------------------------------------------------

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = event.rect()
        if clip.intersects(QRect(0, 0, self.width(), GARLAND_H + 8)):
            self.paint_garland(p)
        self.paint_drift(p)
        p.setPen(Qt.PenStyle.NoPen)
        for f in self.flakes:
            if not clip.intersects(f.rect()):
                continue
            p.setBrush(QColor(120, 150, 185, 110))             # alone, perche' si veda anche su fondo chiaro
            p.drawEllipse(QPointF(f.x, f.y), f.r + 1.3, f.r + 1.3)
            p.setBrush(QColor(255, 255, 255, 245))
            p.drawEllipse(QPointF(f.x, f.y), f.r, f.r)

    def paint_garland(self, p: QPainter) -> None:
        width = self.width()
        n = max(1, math.ceil(width / SPAN))
        span = width / n
        cord = QPen(QColor('#2f6b3a'), 2.2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(n):
            x0 = k * span
            path = QPainterPath(QPointF(x0, 3))
            path.quadTo(QPointF(x0 + span / 2, 3 + 16), QPointF(x0 + span, 3))
            p.setPen(cord)
            p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        for center, color, index in self.bulb_positions():
            lit = ((self.t // 6) + index) % 3 != 0
            c = QColor(color) if lit else QColor(color).darker(190)
            if lit:
                p.setBrush(QColor(c.red(), c.green(), c.blue(), 55))
                p.drawEllipse(center, 7.5, 7.5)
            p.setBrush(c)
            p.drawEllipse(center, 3.6, 4.4)
            p.setBrush(QColor(60, 60, 60))
            p.drawRect(QRectF(center.x() - 1.5, center.y() - 6.4, 3, 2.6))

    def paint_drift(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        path = QPainterPath(QPointF(0, h))
        path.lineTo(0, h - DRIFT_H * 0.6)
        steps = max(2, w // 24)
        for i in range(steps + 1):
            x = w * i / steps
            path.lineTo(x, h - DRIFT_H + 3.5 * math.sin(i * 1.7) + 1.5 * math.sin(i * 0.6))
        path.lineTo(w, h)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 215))
        p.drawPath(path)


def decorate(widget: QWidget):
    """Mette la ghirlanda e la neve sul widget (una volta sola)."""
    for child in widget.children():
        if isinstance(child, FestiveOverlay):
            return child
    return FestiveOverlay(widget)


class FestiveInstaller(QObject):
    """Decora anche le finestre di dialogo quando si aprono (Opzioni, scansione, glossario...)."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and isinstance(obj, QDialog) and not isinstance(obj, QMessageBox):
            if obj.isWindow() and obj.width() >= 360:
                decorate(obj)
        return False


def install(app: QApplication, window: QWidget):
    """Attiva le decorazioni natalizie sulla finestra principale e sulle finestre che si apriranno."""
    decorate(window.centralWidget() if hasattr(window, 'centralWidget') else window)
    installer = FestiveInstaller(app)
    app.installEventFilter(installer)
    return installer
