# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from themes import palettes
from widgets.help_parts import LingoPicture


class QGuideBar(QFrame):
    """Striscia in alto con Lingo che spiega un passo alla volta e il pulsante per farlo."""

    action_clicked = Signal(int)          # quale pulsante (0 o 1)
    skip_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('guidebar')
        palette = palettes.current()
        background, text = palette.CHIP_TRANSLATED
        self.setStyleSheet(f'#guidebar {{ background: {background}; border: none; border-radius: 10px; }}'
                           f'#guidebar QLabel {{ background: transparent; color: {text}; }}')

        self.picture = LingoPicture(palette.NAME == 'xmas', self)
        self.picture.setMinimumHeight(0)
        self.picture.setFixedSize(76, 92)
        self.lbl_step = QLabel(self)
        self.lbl_step.setStyleSheet('font-weight: bold; font-size: 15px;')
        self.lbl_text = QLabel(self)
        self.lbl_text.setWordWrap(True)
        self.buttons = []
        for number in range(2):
            button = QPushButton(self)
            button.setAutoDefault(False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, n=number: self.action_clicked.emit(n))
            self.buttons.append(button)
        self.btn_skip = QPushButton(self)
        self.btn_skip.setAutoDefault(False)
        self.btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_skip.clicked.connect(self.skip_clicked)

        row = QHBoxLayout()
        row.setSpacing(8)
        for button in self.buttons:
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(self.btn_skip)
        column = QVBoxLayout()
        column.setSpacing(5)
        column.addWidget(self.lbl_step)
        column.addWidget(self.lbl_text)
        column.addLayout(row)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)
        layout.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(column, 1)
        self.setVisible(False)

    def show_step(self, title: str, text: str, labels: list, skip: str) -> None:
        self.lbl_step.setText(title)
        self.lbl_text.setText(text)
        for button, label in zip(self.buttons, list(labels) + ['', '']):
            button.setText(label)
            button.setVisible(bool(label))
        self.btn_skip.setText(skip)
        self.btn_skip.setVisible(bool(skip))
        self.setVisible(True)
