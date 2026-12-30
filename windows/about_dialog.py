# -*- coding: utf-8 -*-

"""Finestra "Informazioni" (Aiuto > Informazioni su...)."""

import platform
import sys

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from singletons.interface import interface
from utils.constants import APP_LABEL, APP_NAME, APP_VERSION

ORIGINAL_URL = 'https://github.com/voky1/sims4-translator'


def about_html() -> str:
    t = lambda s: interface.text('AboutDialog', s)
    return (
        f"<h2>{' '.join(filter(None, (APP_NAME, APP_VERSION, APP_LABEL)))}</h2>"
        f"<p>{t('Translator for The Sims 4 mods and packages.')}</p>"
        f"<p>{t('Created by Rahl81, with the help of Claude Code (Anthropic).')}</p>"
        f"<p>{t('Fork of the project by voky1, released under the MIT license (see the LICENSE file).')}<br>"
        f"<a href=\"{ORIGINAL_URL}\">{ORIGINAL_URL}</a></p>"
        f"<p>{t('The original idea comes from xTranslator. Fonts: Roboto and JetBrains Mono.')}</p>"
        f"<p>{t('Added in this version: AI engines, translation memory, rules and glossary, quality checks, AI review.')}</p>"
        f"<p style=\"color:gray\">Python {platform.python_version()} · PySide6 {pyside_version}</p>"
        f"<p>{t('The Sims is a trademark of Electronic Arts. This program is not affiliated with or endorsed by EA.')}</p>"
    )


class AboutDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        self.label = QLabel(self)
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setWordWrap(True)
        self.label.setOpenExternalLinks(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        layout.addWidget(self.label)

        buttons = QHBoxLayout()
        self.btn_qt = QPushButton(self)
        self.btn_qt.setAutoDefault(False)
        self.btn_qt.clicked.connect(lambda: QApplication.instance().aboutQt())
        self.btn_ok = QPushButton(self)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.close)
        buttons.addWidget(self.btn_qt)
        buttons.addStretch()
        buttons.addWidget(self.btn_ok)
        layout.addLayout(buttons)

        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(interface.text('AboutDialog', 'About'))
        self.label.setText(about_html())
        self.btn_qt.setText(interface.text('AboutDialog', 'About Qt...'))
        self.btn_ok.setText(interface.text('AboutDialog', 'OK'))
