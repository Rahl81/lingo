# -*- coding: utf-8 -*-

"""Finestra con la guida d'uso (GUIDA.md in italiano, GUIDE.md per le altre lingue, accanto al programma)."""

import os
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QPushButton, QHBoxLayout

from singletons.interface import interface

GUIDE_FILE = 'GUIDA.md'
GUIDE_FILE_EN = 'GUIDE.md'


def guide_file() -> str:
    path = GUIDE_FILE if interface.code.lower().startswith('it') else GUIDE_FILE_EN
    return path if os.path.isfile(path) else GUIDE_FILE


def read_guide(path: str = GUIDE_FILE) -> Optional[str]:
    """Testo della guida, o None se il file manca o non si legge."""
    try:
        with open(path, 'r', encoding='utf-8') as fp:
            text = fp.read()
    except OSError:
        return None
    return text if text.strip() else None


class GuideDialog(QDialog):

    def __init__(self, parent=None, path: str = ''):
        super().__init__(parent)
        self.path = path or guide_file()
        self.resize(820, 640)

        layout = QVBoxLayout(self)

        self.browser = QTextBrowser(self)
        self.browser.setOpenExternalLinks(True)
        layout.addWidget(self.browser)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.btn_close = QPushButton(self)
        self.btn_close.setAutoDefault(False)
        self.btn_close.clicked.connect(self.close)
        buttons.addWidget(self.btn_close)
        layout.addLayout(buttons)

        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(interface.text('GuideDialog', 'User guide'))
        self.btn_close.setText(interface.text('GuideDialog', 'Close'))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def show_guide(self):
        text = read_guide(self.path)
        if text is None:
            self.browser.setPlainText(interface.text('GuideDialog', 'The guide file was not found: {}').format(self.path))
        else:
            self.browser.setMarkdown(text)
            self.browser.moveCursor(self.browser.textCursor().MoveOperation.Start)
        self.exec()
