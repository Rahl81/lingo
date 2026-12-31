# -*- coding: utf-8 -*-

"""Schermata di avvio: Lingo, nome e versione mentre si legge la cartella dei mod.

La scansione e' quella della finestra "Scansione mod": con "Salta" il programma si apre e lei continua
in sottofondo. La finestra principale si mostra quando arriva il segnale `ready`.
"""

import os
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QToolButton,
                               QVBoxLayout, QWidget)

from singletons.config import config
from singletons.interface import interface
from themes import palettes
from utils import app_icons
from utils.constants import APP_NAME, APP_VERSION
from widgets.assistant import LOGICAL_H, LOGICAL_W, Pose, draw_robot

MIN_SECONDS = 1.5      # anche con una scansione lampo la schermata non deve solo "lampeggiare"
RADIUS = 26            # angoli della scheda
SHADOW = 16            # spazio attorno alla scheda per l'ombra che sfuma


class LingoPicture(QWidget):
    """Lingo di fronte, fermo (col cappello nel tema Natale)."""

    def __init__(self, height: int, parent=None):
        super().__init__(parent)
        self.scale = height / LOGICAL_H
        self.setFixedSize(round(LOGICAL_W * self.scale), height)
        self.pose = Pose()
        self.pose.hat = 'christmas' if palettes.current().NAME == 'xmas' else ''

    def paintEvent(self, event):
        p = QPainter(self)
        p.scale(self.scale, self.scale)
        draw_robot(p, self.pose)
        p.end()


class SplashDialog(QDialog):

    ready = Signal()       # il programma si puo' aprire (scansione finita o saltata)
    closed = Signal()      # chiusa con la X: il programma non si apre

    def __init__(self, scan, min_seconds: float = MIN_SECONDS):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setWindowTitle(APP_NAME)
        self.scan = scan
        self.__min_seconds = min_seconds
        self.__shown_at = time.monotonic()
        self.__done = False
        self.__drag = None

        # finestra trasparente: la scheda con gli angoli tondi e l'ombra si disegna in paintEvent
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW, SHADOW, SHADOW, SHADOW)
        frame = QFrame(self)
        outer.addWidget(frame)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(24, 8, 24, 20)

        top = QHBoxLayout()
        top.addStretch()
        for text, action in (('–', self.showMinimized), ('✕', self.cancel)):
            button = QToolButton(frame)
            button.setText(text)
            button.setAutoRaise(True)
            button.clicked.connect(action)
            top.addWidget(button)
        layout.addLayout(top)

        middle = QHBoxLayout()
        middle.setSpacing(0)
        middle.addWidget(LingoPicture(220, frame))
        middle.addSpacing(20)
        icon = QLabel(frame)       # l'icona scelta nelle Opzioni, davanti a nome e versione
        icon.setPixmap(QPixmap.fromImage(app_icons.image(config.value('interface', 'icon'), 60)))
        middle.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        middle.addSpacing(14)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addStretch()
        self.lbl_name = QLabel(APP_NAME, frame)
        self.lbl_name.setStyleSheet('font-size: 25px; font-weight: bold')      # il foglio di stile vince su setFont
        self.lbl_version = QLabel(frame)
        self.lbl_version.setStyleSheet('font-size: 15px')
        self.lbl_author = QLabel(frame)
        self.lbl_author.setStyleSheet('font-size: 13px')
        for label in (self.lbl_name, self.lbl_version, self.lbl_author):
            titles.addWidget(label)
        titles.addStretch()
        middle.addLayout(titles)
        middle.addStretch()
        layout.addLayout(middle)

        self.progress = QProgressBar(frame)
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet('QProgressBar { min-height: 8px; max-height: 8px; border-radius: 4px; }'
                                    'QProgressBar::chunk { border-radius: 4px; }')
        layout.addWidget(self.progress)

        layout.addSpacing(12)
        bottom = QHBoxLayout()
        self.lbl_status = QLabel(frame)
        self.btn_skip = QPushButton(frame)
        self.btn_skip.setDefault(True)
        self.btn_skip.clicked.connect(self.skip)
        bottom.addWidget(self.lbl_status, 1)
        bottom.addWidget(self.btn_skip)
        layout.addLayout(bottom)

        self.setFixedWidth(660 + 2 * SHADOW)
        t = lambda s: interface.text('Splash', s)
        self.lbl_version.setText(t('version {}').format(APP_VERSION))
        self.lbl_author.setText(t('Created by {}').format('Rahl81'))
        self.lbl_status.setText(t('Looking for your mods...'))
        self.btn_skip.setText(t('Skip'))

        scan.scan_progress.connect(self.on_progress)
        scan.scan_finished.connect(self.on_finished)

    def paintEvent(self, event):
        colors = palettes.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRectF(self.rect()).adjusted(SHADOW, SHADOW, -SHADOW, -SHADOW)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 7))
        for spread in range(SHADOW, 0, -2):     # veli sovrapposti: il bordo sfuma invece di finire di netto
            p.drawRoundedRect(card.adjusted(-spread, -spread + 3, spread, spread), RADIUS + spread, RADIUS + spread)
        edge = QColor(colors.BUTTON_DEFAULT)
        edge.setAlpha(90)
        p.setPen(QPen(edge, 1.5))
        p.setBrush(QColor(colors.WINDOW))
        p.drawRoundedRect(card, RADIUS, RADIUS)
        p.end()

    def on_progress(self, done: int, total: int, path: str) -> None:
        if self.__done:
            return
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.lbl_status.setText(interface.text('Splash', 'Scanning your mods: {} of {}').format(done, total)
                                + (f'  ({done * 100 // total}%)' if total else ''))
        self.lbl_status.setToolTip(os.path.basename(path))

    def on_finished(self, cancelled: bool) -> None:
        if self.__done:
            return
        wait = self.__min_seconds - (time.monotonic() - self.__shown_at)
        QTimer.singleShot(max(0, round(wait * 1000)), self.skip)

    def skip(self) -> None:
        """Apre il programma; se la scansione non e' finita continua in sottofondo."""
        if self.__done:
            return
        self.__done = True
        self.ready.emit()      # prima si apre la finestra principale, poi si toglie questa
        self.hide()

    def cancel(self) -> None:
        if self.__done:
            return
        self.__done = True
        self.scan.stop_scan()
        self.hide()
        self.closed.emit()

    def reject(self):          # tasto Esc
        self.skip()

    def closeEvent(self, event):
        self.cancel()
        event.accept()

    # la finestra non ha la barra del titolo: si trascina da un punto qualunque
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.__drag = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.__drag is not None:
            self.move(event.globalPosition().toPoint() - self.__drag)

    def mouseReleaseEvent(self, event):
        self.__drag = None
