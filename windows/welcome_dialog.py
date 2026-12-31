# -*- coding: utf-8 -*-
"""Benvenuto, una volta sola e prima di tutto il resto. Due passi: la lingua del programma (al primo avvio in inglese, con
l'inglese gia' scelto), poi le lingue da cui e in cui tradurre, scritte nella lingua appena scelta. A chi non ha mai
scelto un motore di traduzione, un terzo passo chiede la cartella dei mod e il motore (si possono saltare).

La lingua in cui tradurre e' gia' scelta solo se si capisce da Windows (o dalle impostazioni di chi aggiorna):
altrimenti la sceglie l'utente, e finche' non lo fa non si parte.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QRadioButton, QStackedWidget, QVBoxLayout, QWidget)

from engines import setup_choices

from singletons.config import config, destination_for
from singletons.interface import interface
from singletons.languages import languages
from themes import palettes
from utils import mod_scan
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

        self.engine_choice = None                  # il motore scelto e non ancora pronto: da completare nelle Opzioni
        self.__models, self.__choices, self.__radios = [], [], []
        self.__setup = not config.value('api', 'engine')
        if self.__setup:
            self.__build_setup()

        self.lbl_problem = QLabel(self)
        self.lbl_problem.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};')
        self.btn_back = QPushButton(self)
        self.btn_back.setAutoDefault(False)
        self.btn_back.clicked.connect(self.back)
        self.btn_skip = QPushButton(self)
        self.btn_skip.setAutoDefault(False)
        self.btn_skip.clicked.connect(self.skip)
        self.btn_next = QPushButton(self)
        self.btn_next.setAutoDefault(False)
        self.btn_next.clicked.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addWidget(self.lbl_problem, 1)
        bottom.addWidget(self.btn_back)
        bottom.addWidget(self.btn_skip)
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

        self.cb_interface.currentIndexChanged.connect(self.interface_chosen)
        self.cb_source.currentIndexChanged.connect(self.check)
        self.cb_dest.activated.connect(self.dest_chosen)
        self.cb_dest.currentIndexChanged.connect(self.check)
        self.show_page(0)

    def __build_setup(self) -> None:
        page = QWidget(self.pages)
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        self.lbl_folder = QLabel(page)
        self.lbl_folder.setStyleSheet('font-weight: bold')
        box.addWidget(self.lbl_folder)
        row = QHBoxLayout()
        self.txt_folder = QLineEdit(config.value('scan', 'folder') or mod_scan.default_mods_folder(), page)
        self.txt_folder.setReadOnly(True)
        self.btn_folder = QPushButton(page)
        self.btn_folder.setAutoDefault(False)
        self.btn_folder.clicked.connect(self.choose_folder)
        row.addWidget(self.txt_folder, 1)
        row.addWidget(self.btn_folder)
        box.addLayout(row)
        box.addSpacing(12)
        self.lbl_engine = QLabel(page)
        self.lbl_engine.setStyleSheet('font-weight: bold')
        box.addWidget(self.lbl_engine)
        self.__models = setup_choices.ollama_models()
        self.__choices = setup_choices.choices(self.__models)
        for choice in self.__choices:
            radio, note = QRadioButton(page), QLabel(page)
            note.setObjectName('muted')
            note.setWordWrap(True)
            note.setIndent(22)
            box.addWidget(radio)
            box.addWidget(note)
            radio.setChecked(choice.id == setup_choices.recommended(self.__choices))
            radio.toggled.connect(lambda _: self.check())
            self.__radios.append((radio, note))
        self.lbl_later = QLabel(page)
        self.lbl_later.setWordWrap(True)
        box.addWidget(self.lbl_later)
        self.pages.addWidget(page)

    def chosen(self):
        return next(c for c, (radio, _) in zip(self.__choices, self.__radios) if radio.isChecked())

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, _t('Mods folder'), self.txt_folder.text())
        if folder:
            self.txt_folder.setText(folder)
            self.check()

    def __setup_texts(self) -> None:
        self.lbl_folder.setText(_t('Mods folder'))
        self.btn_folder.setText(_t('Choose...'))
        self.txt_folder.setPlaceholderText(_t('Folder not found: choose it, or skip.'))
        self.lbl_engine.setText(_t('Translation engine'))
        best = setup_choices.recommended(self.__choices)
        for choice, (radio, note) in zip(self.__choices, self.__radios):
            state = _t('ready') if choice.ready else _t('to set up')
            if choice.id == best:
                state += ', ' + _t('recommended')
            radio.setText(f'{choice.name}  ({state})')
            note.setText(_t(choice.note))
        self.lbl_later.setText(_t('After starting, Lingo opens the window to finish setting it up.'))

    def show_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.lbl_title.setText((_t('Welcome to Lingo'), _t('Which language do you want to translate into?'),
                                _t('Two last things'))[index])
        self.lbl_hint.setText((_t('Which language should the program use?'), _t('You can change these languages later in Options.'),
                               _t('You can skip them and change them later in Options.'))[index])
        if self.__setup:
            self.__setup_texts()
        self.btn_skip.setText(_t('Skip'))
        self.btn_skip.setVisible(index == 2)
        self.lbl_interface.setText(_t('Language of the program'))
        self.lbl_source.setText(_t('Translate from'))
        self.lbl_dest.setText(_t('Translate into'))
        self.cb_source.setToolTip(_t('The original language of the mods, almost always English'))
        self.cb_dest.setPlaceholderText(_t('Choose a language'))
        self.btn_back.setText(_t('Back'))
        self.btn_back.setVisible(index > 0)
        last = 2 if self.__setup else 1
        self.btn_next.setText(_t('Start') if index == last else _t('Continue'))
        self.check()

    def interface_chosen(self) -> None:
        """Appena scelta la lingua del programma, la finestra cambia le sue scritte."""
        config.set_value('interface', 'language', self.cb_interface.currentData())
        interface.reload()
        self.show_page(0)

    def back(self) -> None:
        self.show_page(self.pages.currentIndex() - 1)

    def skip(self) -> None:
        self.__finish()

    def dest_chosen(self) -> None:
        self.__touched = True

    def check(self) -> None:
        second = self.pages.currentIndex() == 1
        same = self.cb_dest.currentIndex() >= 0 and self.cb_dest.currentData() == self.cb_source.currentData()
        self.lbl_problem.setText(_t('The two languages must be different') if second and same else '')
        ready = not second or (self.cb_dest.currentIndex() >= 0 and not same)
        self.btn_next.setEnabled(ready)
        self.btn_next.setDefault(ready)                     # colorato (e premuto con Invio) solo quando si puo' andare avanti
        if self.__setup:
            self.lbl_later.setVisible(not self.chosen().ready)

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
        if self.pages.currentIndex() == 1 and self.__setup:
            self.show_page(2)
            return
        if self.pages.currentIndex() == 2:
            choice = self.chosen()
            setup_choices.apply(choice, self.__models)
            self.engine_choice = None if choice.ready else choice
            if self.txt_folder.text():
                config.set_value('scan', 'folder', self.txt_folder.text())
        self.__finish()

    def __finish(self) -> None:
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
