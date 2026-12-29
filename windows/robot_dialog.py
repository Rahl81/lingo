# -*- coding: utf-8 -*-
"""Scegli il tuo assistente: il Lingo di base e quelli in più, da scaricare, aggiungere da un file o eliminare."""

import os

from PySide6.QtCore import QLocale, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from engines import robots
from singletons.config import config
from singletons.interface import interface
from themes import palettes
from widgets.assistant import ASSISTANT_NAME, LOGICAL_H, LOGICAL_W, Pose, draw_robot
from widgets.robot_player import read_frame

PREVIEW_H = 190


def _t(text: str) -> str:
    return interface.text('RobotDialog', text)


def folder_size(path: str) -> int:
    return sum(os.path.getsize(os.path.join(d, f)) for d, _s, files in os.walk(path) for f in files)


def megabytes(size: int) -> str:
    return QLocale(str(config.value('interface', 'language') or 'en_US')).toString(size / 1024 / 1024, 'f', 1) + ' MB'


class DownloadWorker(QThread):
    progress = Signal(int)
    done = Signal(str, str)               # nome interno ('' se non è andata), motivo

    def __init__(self, offer, parent=None):
        super().__init__(parent)
        self.offer = offer

    def run(self):
        robot, reason = robots.download(self.offer, self.progress.emit, self.isInterruptionRequested)
        self.done.emit(robot.id if robot else '', reason)


class RobotDialog(QDialog):
    def __init__(self, choose, parent=None):
        """'choose' riceve il nome interno dell'assistente scelto ('' = quello di base) e lo mette subito al lavoro."""
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowTitle(_t('Choose your assistant'))
        self.choose = choose
        self.worker = None
        self.cards = {}
        box = QVBoxLayout(self)
        hint = QLabel(_t('Lingo is always here. The other assistants take up space only if you want them.'), self)
        hint.setObjectName('muted')
        hint.setWordWrap(True)
        box.addWidget(hint)
        self.row = QHBoxLayout()
        self.row.setSpacing(12)
        box.addLayout(self.row, 1)
        self.lbl_problem = QLabel(self)
        self.lbl_problem.setWordWrap(True)
        self.lbl_problem.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};')
        self.lbl_problem.setVisible(False)
        box.addWidget(self.lbl_problem)
        bottom = QHBoxLayout()
        self.btn_file = QPushButton(_t('Add from a file...'), self)
        self.btn_file.setAutoDefault(False)
        self.btn_file.clicked.connect(self.add_file)
        self.btn_close = QPushButton(_t('Close'), self)
        self.btn_close.clicked.connect(self.accept)
        bottom.addWidget(self.btn_file)
        bottom.addStretch(1)
        bottom.addWidget(self.btn_close)
        box.addLayout(bottom)
        self.fill()

    # --- schede

    def fill(self):
        while self.row.count():
            widget = self.row.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.cards = {}
        found = {r.id: r for r in robots.installed()}
        current = str(config.value('assistant', 'model') or '')
        if current not in found:
            current = ''
        self.add_card('', ASSISTANT_NAME, _t('The basic assistant'), self.base_preview(), current == '')
        for robot in found.values():
            self.add_card(robot.id, robot.name, megabytes(folder_size(robot.path)), self.preview(robot),
                          current == robot.id, delete=True)
        for offer in robots.CATALOG:
            if offer.id not in found:
                self.add_card(offer.id, offer.name, megabytes(offer.size), self.picture(QImage(f':/images/robots/{offer.id}.webp')), False, offer=offer)

    def add_card(self, key, name, detail, picture, used, delete=False, offer=None):
        card = QFrame(self)
        card.setObjectName('robotcard')
        colors = palettes.current()
        card.setStyleSheet(f'QFrame#robotcard {{ border: {2 if used else 1}px solid '
                           f'{colors.BUTTON_DEFAULT if used else colors.BORDER_LIGHT}; border-radius: 10px; }}')
        card.setMinimumWidth(190)
        box = QVBoxLayout(card)
        image = QLabel(card)
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image.setFixedHeight(PREVIEW_H)
        if picture is not None and not picture.isNull():
            image.setPixmap(picture)
        box.addWidget(image)
        title = QLabel(name, card)
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        box.addWidget(title)
        note = QLabel(detail, card)
        note.setObjectName('muted')
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(note)
        main = QPushButton(_t('Download') if offer else _t('In use') if used else _t('Use'), card)
        main.setAutoDefault(False)
        main.setEnabled(not used)
        main.clicked.connect((lambda: self.download(offer)) if offer else (lambda: self.use(key)))
        box.addWidget(main)
        remove = None
        if delete:
            remove = QPushButton(_t('Delete'), card)
            remove.setAutoDefault(False)
            remove.clicked.connect(lambda: self.delete(key, name))
            box.addWidget(remove)
        else:
            box.addStretch(1)
        self.row.addWidget(card)
        self.cards[key] = {'card': card, 'main': main, 'note': note, 'delete': remove}

    def __blank(self) -> QPixmap:
        ratio = self.devicePixelRatioF()
        pixmap = QPixmap(round(LOGICAL_W * PREVIEW_H / LOGICAL_H * ratio), round(PREVIEW_H * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        return pixmap

    def base_preview(self) -> QPixmap:
        pixmap = self.__blank()
        p = QPainter(pixmap)
        p.scale(PREVIEW_H / LOGICAL_H, PREVIEW_H / LOGICAL_H)
        draw_robot(p, Pose())
        p.end()
        return pixmap

    def preview(self, robot) -> QPixmap:
        move = robot.moves['idle']
        return self.picture(read_frame(os.path.join(robot.path, move.folder, '0001.webp'), robot.frame))

    def picture(self, image) -> QPixmap:
        if image.isNull():
            return QPixmap()
        pixmap = self.__blank()
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        image = image.scaledToHeight(pixmap.height(), Qt.TransformationMode.SmoothTransformation)
        width = image.width() * PREVIEW_H / image.height()
        p.drawImage(QRectF((LOGICAL_W * PREVIEW_H / LOGICAL_H - width) / 2, 0, width, PREVIEW_H), image)
        p.end()
        return pixmap

    # --- azioni

    def problem(self, text=''):
        self.lbl_problem.setText(text)
        self.lbl_problem.setVisible(bool(text))

    def use(self, key):
        self.problem()
        self.choose(key)
        self.fill()

    def delete(self, key, name):
        answer = QMessageBox.question(self, self.windowTitle(), _t('Delete {}? You can add it again later.').format(name))
        if answer != QMessageBox.StandardButton.Yes:
            return
        if config.value('assistant', 'model') == key:
            self.choose('')                              # torna il Lingo di base prima di togliere le immagini
        robots.remove(key)
        self.fill()

    def add_file(self):
        path, _filter = QFileDialog.getOpenFileName(self, _t('Add from a file...'), '', _t('Assistants') + ' (*.zip)')
        if not path:
            return
        self.problem()
        try:
            robot = robots.install(path)
        except ValueError:
            self.problem(_t('This file is not an assistant for Lingo, or it is damaged.'))
            return
        self.use(robot.id)

    def download(self, offer):
        if self.worker is not None:
            self.worker.requestInterruption()            # il pulsante intanto dice "Ferma"
            return
        self.problem()
        self.cards[offer.id]['main'].setText(_t('Stop'))
        self.btn_file.setEnabled(False)
        self.worker = DownloadWorker(offer, self)
        self.worker.progress.connect(lambda n: self.cards[offer.id]['note'].setText(f'{n}%'))
        self.worker.done.connect(self.downloaded)
        self.worker.start()

    def downloaded(self, key, reason):
        worker, self.worker = self.worker, None
        worker.wait()
        self.btn_file.setEnabled(True)
        if key:
            self.use(key)
            return
        self.fill()
        if reason == robots.NOT_AVAILABLE:
            self.problem(_t('This assistant is not available online yet.'))
        elif reason == robots.FAILED:
            self.problem(_t('The download did not work. Check the connection and try again.'))

    def done(self, result):
        if self.worker is not None:
            self.worker.done.disconnect(self.downloaded)
            self.worker.requestInterruption()
            self.worker.wait(65_000)
            self.worker = None
        super().done(result)
