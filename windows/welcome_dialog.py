# -*- coding: utf-8 -*-
"""Benvenuto, una volta sola e prima di tutto il resto. Due passi: la lingua del programma (al primo avvio in inglese, con
l'inglese gia' scelto), poi le lingue da cui e in cui tradurre, scritte nella lingua appena scelta.

La lingua in cui tradurre e' gia' scelta solo se si capisce da Windows (o dalle impostazioni di chi aggiorna):
altrimenti la sceglie l'utente, e finche' non lo fa non si parte.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from singletons.config import config, destination_for
from singletons.interface import interface
from singletons.languages import languages
from themes import palettes
from utils.constants import APP_NAME
from windows.splash_dialog import LingoPicture

# ogni lingua col suo nome, cosi' la riconosce anche chi non capisce la lingua del programma
NAMES = {'ENG_US': 'English', 'CHS_CN': '简体中文', 'CHT_CN': '繁體中文', 'CZE_CZ': 'Čeština', 'DAN_DK': 'Dansk',
         'DUT_NL': 'Nederlands', 'FIN_FI': 'Suomi', 'FRE_FR': 'Français', 'GER_DE': 'Deutsch', 'ITA_IT': 'Italiano',
         'JPN_JP': '日本語', 'KOR_KR': '한국어', 'NOR_NO': 'Norsk', 'POL_PL': 'Polski', 'POR_PT': 'Português (Portugal)',
         'POR_BR': 'Português (Brasil)', 'RUS_RU': 'Русский', 'SPA_ES': 'Español', 'SWE_SE': 'Svenska', 'THA_TH': 'ไทย',
         'UKR_UA': 'Українська'}


def _t(text: str) -> str:
    return interface.text('WelcomeDialog', text)


def needed() -> bool:
    """Va mostrata se non si e' mai risposto, o se manca la lingua in cui tradurre."""
    return not config.value('translation', 'asked') or languages.destination is None


class WelcomeDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowTitle(APP_NAME)
        self.__first_language = config.value('interface', 'language')      # se si chiude senza partire si rimette questa
        self.__touched = False             # l'utente ha scelto lui la lingua in cui tradurre

        self.lbl_title = QLabel(self)
        self.lbl_title.setStyleSheet('font-size: 22px; font-weight: bold')
        self.lbl_title.setWordWrap(True)
        self.lbl_hint = QLabel(self)
        self.lbl_hint.setObjectName('muted')
        self.lbl_hint.setWordWrap(True)

        self.cb_interface, self.cb_source, self.cb_dest = (QComboBox(self) for _ in range(3))
        for lang in interface.languages:
            self.cb_interface.addItem(lang.name, lang.code)
        for locale in languages.locales:
            self.cb_source.addItem(NAMES.get(locale, locale), locale)
        for locale in sorted(languages.locales, key=lambda code: NAMES.get(code, code).casefold()):
            self.cb_dest.addItem(NAMES.get(locale, locale), locale)
        for combo in (self.cb_interface, self.cb_source, self.cb_dest):
            combo.setMinimumWidth(270)
        self.cb_interface.setCurrentIndex(self.cb_interface.findData(interface.code))
        self.cb_source.setCurrentIndex(max(0, self.cb_source.findData(config.value('translation', 'source'))))
        self.cb_dest.setCurrentIndex(self.cb_dest.findData(config.value('translation', 'destination')))      # -1 = da scegliere

        self.lbl_interface, self.lbl_source, self.lbl_dest = (QLabel(self) for _ in range(3))
        self.pages = QStackedWidget(self)
        for rows in (((self.lbl_interface, self.cb_interface),),
                     ((self.lbl_source, self.cb_source), (self.lbl_dest, self.cb_dest))):
            page = QWidget(self.pages)
            form = QFormLayout(page)
            form.setContentsMargins(0, 0, 0, 0)
            form.setHorizontalSpacing(16)
            form.setVerticalSpacing(12)
            for label, combo in rows:
                label.setMinimumHeight(combo.sizeHint().height())        # scritta e casella alla stessa altezza
                form.addRow(label, combo)
            self.pages.addWidget(page)

        self.lbl_problem = QLabel(self)
        self.lbl_problem.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};')
        self.btn_back = QPushButton(self)
        self.btn_back.setAutoDefault(False)
        self.btn_back.clicked.connect(self.back)
        self.btn_next = QPushButton(self)
        self.btn_next.setAutoDefault(False)
        self.btn_next.clicked.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addWidget(self.lbl_problem, 1)
        bottom.addWidget(self.btn_back)
        bottom.addWidget(self.btn_next)

        right = QVBoxLayout()
        right.addWidget(self.lbl_title)
        right.addWidget(self.lbl_hint)
        right.addSpacing(14)
        right.addWidget(self.pages)
        right.addStretch(1)
        right.addLayout(bottom)
        box = QHBoxLayout(self)
        box.setContentsMargins(20, 20, 24, 20)
        box.setSpacing(20)
        box.addWidget(LingoPicture(230, self), 0, Qt.AlignmentFlag.AlignVCenter)
        box.addLayout(right, 1)
        self.setFixedWidth(700)

        self.cb_source.currentIndexChanged.connect(self.check)
        self.cb_dest.activated.connect(self.dest_chosen)
        self.cb_dest.currentIndexChanged.connect(self.check)
        self.show_page(0)

    def show_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.lbl_title.setText(_t('Welcome to Lingo') if index == 0 else _t('Which language do you want to translate into?'))
        self.lbl_hint.setText(_t('Which language should the program use?') if index == 0
                              else _t('You can change these languages later in Options.'))
        self.lbl_interface.setText(_t('Language of the program'))
        self.lbl_source.setText(_t('Translate from'))
        self.lbl_dest.setText(_t('Translate into'))
        self.cb_source.setToolTip(_t('The original language of the mods, almost always English'))
        self.cb_dest.setPlaceholderText(_t('Choose a language'))
        self.btn_back.setText(_t('Back'))
        self.btn_back.setVisible(index == 1)
        self.btn_next.setText(_t('Continue') if index == 0 else _t('Start'))
        self.check()

    def back(self) -> None:
        self.show_page(0)

    def dest_chosen(self) -> None:
        self.__touched = True

    def check(self) -> None:
        second = self.pages.currentIndex() == 1
        same = self.cb_dest.currentIndex() >= 0 and self.cb_dest.currentData() == self.cb_source.currentData()
        self.lbl_problem.setText(_t('The two languages must be different') if second and same else '')
        ready = not second or (self.cb_dest.currentIndex() >= 0 and not same)
        self.btn_next.setEnabled(ready)
        self.btn_next.setDefault(ready)                     # colorato (e premuto con Invio) solo quando si puo' andare avanti

    def accept(self) -> None:
        if not self.btn_next.isEnabled():
            return
        if self.pages.currentIndex() == 0:
            code = self.cb_interface.currentData()
            config.set_value('interface', 'language', code)
            interface.reload()                              # il secondo passo e' gia' nella lingua scelta
            if not self.__touched and not config.value('translation', 'destination'):
                self.cb_dest.setCurrentIndex(self.cb_dest.findData(destination_for(code)))     # programma in tedesco: traduce in tedesco
            self.show_page(1)
            return
        config.set_value('translation', 'source', self.cb_source.currentData())
        config.set_value('translation', 'destination', self.cb_dest.currentData())
        config.set_value('translation', 'asked', True)
        config.save()
        super().accept()

    def reject(self) -> None:
        """Chiusa senza finire: non cambia niente, la domanda torna al prossimo avvio."""
        config.set_value('interface', 'language', self.__first_language)
        interface.reload()
        super().reject()
