# -*- coding: utf-8 -*-
"""Finestra "Aiuto": Lingo a sinistra con un fumetto; a destra cosa si puo' fare, le novita' e chi ha fatto il programma."""

import glob
import os
import re

from PySide6.QtCore import QLocale, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QTextCursor
from PySide6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy,
                               QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)

from engines import translation_file
from singletons.interface import interface
from themes import palettes
from utils.constants import APP_NAME, APP_VERSION, KOFI_URL, PROJECT_REPO, STAR_URL
from windows import script_glue
from widgets.help_parts import HelpColors, HelpPage, HelpRow, LingoPicture, SpeechBubble, TextTabs, heading
from windows.about_dialog import ORIGINAL_URL

ISSUES_URL = f'https://github.com/{PROJECT_REPO}/issues'
NEWS_FILE = 'NOVITA.md'
NEWS_FILE_EN = 'NEWS.md'
TAB_HELP, TAB_NEWS, TAB_PEOPLE = range(3)


def news_file() -> str:
    """Le novita' in italiano per l'interfaccia italiana, in inglese per le altre lingue."""
    path = NEWS_FILE if interface.code.lower().startswith('it') else NEWS_FILE_EN
    return path if os.path.isfile(path) else NEWS_FILE_EN


def translators() -> list:
    """(autori, lingua) di ogni traduzione dell'interfaccia che dice chi l'ha fatta, letti dai file delle lingue."""
    result = []
    for path in glob.glob(os.path.join(translation_file.interface_dir(), '*.xml')):
        try:
            meta, _rows = translation_file.read_file(path)
        except (ValueError, OSError):
            continue
        if meta.authors.strip():
            # "Français (French)" -> "Français": il nome inglese tra parentesi serve solo ai file
            english = QLocale.languageToString(QLocale(meta.code).language())
            name = re.sub(r'\s*\(' + re.escape(english) + r'\)$', '', meta.name.strip())
            result.append((meta.authors.strip(), name))
    return sorted(result, key=lambda r: r[0].lower())


class HelpDialog(QDialog):
    """Le voci fanno partire le azioni che il programma ha gia' (stesse del menu Aiuto)."""

    def __init__(self, window):
        super().__init__(window)
        self.__window = window
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setObjectName('helpdialog')
        self.resize(1100, 720)
        self.setMinimumSize(840, 460)
        self.theme = palettes.current().NAME
        self.colors = c = HelpColors()

        left = QFrame(self)
        left.setObjectName('helpleft')
        left.setFixedWidth(330)
        left.setStyleSheet(f'#helpleft {{ background: {c.left}; border: none; border-right: 1px solid {c.border}; }}')
        self.bubble = SpeechBubble(c, left)
        self.picture = LingoPicture(palettes.current().NAME == 'xmas', left)
        self.lbl_name = QLabel(APP_NAME, left)
        self.lbl_version = QLabel(left)
        side = QVBoxLayout(left)
        side.setContentsMargins(24, 26, 24, 18)
        side.setSpacing(0)
        side.addStretch(1)
        side.addWidget(self.bubble)
        side.addWidget(self.picture, 100)
        side.addStretch(1)
        side.addSpacing(8)
        for label in (self.lbl_name, self.lbl_version):
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            label.setStyleSheet(f'color: {c.muted}; background: transparent; font-size: 12px;')
            side.addWidget(label)

        right = QFrame(self)
        right.setObjectName('helpright')
        right.setStyleSheet(f'#helpright {{ background: {c.right}; border: none; }}')
        self.tabs = TextTabs(c, right)
        for _ in range(3):
            self.tabs.addTab('')
        self.pages = QStackedWidget(right)
        self.pages.setStyleSheet('QStackedWidget { background: transparent; }')
        self.news = QTextBrowser(right)
        self.news.setOpenExternalLinks(True)
        self.news.setStyleSheet(f'QTextBrowser {{ background: transparent; border: none; color: {c.text}; font-size: 14px; }}')
        for page in (self.__scroll(), self.news, self.__scroll()):
            self.pages.addWidget(page)
        body = QVBoxLayout(right)
        body.setContentsMargins(34, 18, 14, 16)
        body.setSpacing(12)
        body.addWidget(self.tabs)
        body.addWidget(self.pages, 1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(left)
        layout.addWidget(right, 1)

        self.rows = {}
        self.tabs.currentChanged.connect(self.__tab_changed)
        self.retranslate()

    @staticmethod
    def __scroll():
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return area

    # --- contenuto ------------------------------------------------------------------------------------------------

    def __row(self, key, icon, title, description, action=None, link=False):
        row = HelpRow(self.colors, icon, title, description, action is not None, link)
        if action is not None:
            row.clicked.connect(action)
        self.rows[key] = row
        return row

    def __fill(self, index, groups, footer=''):
        """Una scheda: titoletti con sotto le loro righe (o un altro pezzo gia' pronto)."""
        page = HelpPage()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 6, 20, 0)
        column.setSpacing(2)
        for n, (title, widgets) in enumerate(groups):
            if n:
                column.addSpacing(16)
            column.addWidget(heading(self.colors, title))
            column.addSpacing(4)
            for widget in widgets:
                column.addWidget(widget)
        column.addStretch(1)
        if footer:
            label = QLabel(footer)
            label.setWordWrap(True)
            label.setStyleSheet(f'color: {self.colors.muted}; background: transparent; font-size: 12px; padding: 14px 4px 0 4px;')
            column.addWidget(label)
        self.pages.widget(index).setWidget(page)

    def __translators(self):
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(16, 2, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)
        for n, (name, language) in enumerate(translators()):
            cell = QVBoxLayout()
            cell.setSpacing(0)
            for text, color, size in ((name, self.colors.text, 14), (language, self.colors.muted, 12)):
                label = QLabel(text)
                label.setTextFormat(Qt.TextFormat.PlainText)
                label.setWordWrap(True)
                label.setStyleSheet(f'color: {color}; background: transparent; font-size: {size}px;')
                cell.addWidget(label)
            cell.addStretch(1)
            grid.addLayout(cell, n // 3, n % 3)
        for col in range(3):
            grid.setColumnStretch(col, 1)
        return grid_widget

    def retranslate(self):
        t = lambda s: interface.text('HelpDialog', s)
        window, row = self.__window, self.__row
        self.setWindowTitle(interface.text('MainWindow', 'Help'))
        self.lbl_version.setText(t('Version {}').format(APP_VERSION))
        self.tabs.setTabText(TAB_HELP, interface.text('MainWindow', 'Help'))
        self.tabs.setTabText(TAB_NEWS, t("What's new"))
        self.tabs.setTabText(TAB_PEOPLE, t('Who is behind Lingo'))
        self.phrases = (t("Hi, I'm Lingo! Tell me what you need and I'll take you to the right place."),
                        t('Here is what I have learned lately.'),
                        t("I wouldn't be here on my own. Meet the people who helped me grow."))
        self.rows = {}

        self.__fill(TAB_HELP, (
            (t('I want to learn how to use it'), (
                row('first_mod', 'focus', interface.text('FirstMod', 'Your first mod in 3 steps'),
                    interface.text('FirstMod', 'I walk you through it, one button at a time'), self.first_mod),
                row('guide', 'glossary', t('Open the guide'),
                    t('From the first translation to your own rules, step by step'), window.action_guide.trigger),
                row('scripts', 'focus', t('Translate a mod script'),
                    t('What to do with .ts4script files, in 4 steps'), script_glue.show_guide),
                row('news', 'news', t("See what's new"), t('What changed in the latest versions'),
                    self.show_news))),
            (t('Something is wrong'), (
                row('report', 'problem', t('Report a problem'),
                    t('Opens the reports page on GitHub (an account is needed)'), lambda: self.open_url(ISSUES_URL), True),
                row('log', 'log', t('Save the log'), t('Creates the file to attach to your report'),
                    window.action_export_log.trigger),
                row('update', 'update', t('Check for updates'), t('Maybe I have already fixed it'),
                    window.action_check_updates.trigger))),
            (t('I want to lend a hand'), (
                row('idea', 'idea', t('Suggest an idea or a translation'), t('Improve Lingo or add your language'),
                    lambda: self.open_url(ISSUES_URL), True),
                row('star', 'star', t('Leave a star on GitHub'), t("It's free: it helps me make Lingo known"),
                    lambda: self.open_url(STAR_URL), True),
                row('coffee', 'coffee', interface.text('Donate', 'Offer a coffee'), t('On Ko-fi, always optional'),
                    window.action_donate.trigger, True)))))

        self.__fill(TAB_PEOPLE, (
            (t('People and projects'), (
                row('rahl81', 'person', 'Rahl81',
                    t('Creates and looks after Lingo, with the help of Claude Code (Anthropic)')),
                row('voky1', 'origin', 'voky1', t('Author of The Sims 4 Translator, the program Lingo was born from'),
                    lambda: self.open_url(ORIGINAL_URL), True),
                row('xtranslator', 'idea', 'xTranslator', t('The original idea, born for Skyrim')))),
            (t('Who translated the interface'), (
                self.__translators(),
                row('ai_texts', 'idea', t('Newer texts: translated with AI'),
                    t('Native speakers have not checked them yet: corrections are welcome')))),
            (t('Good to know'), (
                row('privacy', 'privacy', t('Your privacy'), t('The author collects no data. Read the notice'),
                    window.action_privacy.trigger),))),
            t('MIT license. Fonts: Roboto and JetBrains Mono. The Sims is a trademark of Electronic Arts: '
              'Lingo is not affiliated with EA.'))

        self.__load_news()
        self.__tab_changed(self.tabs.currentIndex())

    def __load_news(self):
        path = news_file()
        try:
            with open(path, 'r', encoding='utf-8') as fp:
                self.news.setMarkdown(fp.read())
        except OSError:
            self.news.setPlainText(interface.text('HelpDialog', 'The news file was not found: {}').format(path))

        self.__space_news()

    def __space_news(self):
        """Titoli non troppo grandi e un po' d'aria fra una versione e l'altra e fra una voce e l'altra."""
        document = self.news.document()
        document.setIndentWidth(20)
        block = document.begin()
        while block.isValid():
            cursor = QTextCursor(block)
            shape = block.blockFormat()
            title = shape.headingLevel() > 0
            shape.setTopMargin(22 if title and block.blockNumber() else 0)
            shape.setBottomMargin(6 if title else 4)
            cursor.setBlockFormat(shape)
            if title:
                cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
                letters = cursor.charFormat()
                letters.setProperty(letters.Property.FontSizeAdjustment, 1)
                cursor.mergeCharFormat(letters)
            block = block.next()
        self.news.moveCursor(QTextCursor.MoveOperation.Start)

    # --- comportamento --------------------------------------------------------------------------------------------

    def __tab_changed(self, index):
        self.pages.setCurrentIndex(index)
        self.bubble.set_text(self.phrases[index])

    def first_mod(self):
        self.close()                         # la guida e' nella finestra principale
        self.__window.action_first_mod.trigger()

    def show_news(self):
        self.tabs.setCurrentIndex(TAB_NEWS)
        self.tabs.setFocus(Qt.FocusReason.OtherFocusReason)

    @staticmethod
    def open_url(url):
        QDesktopServices.openUrl(QUrl(url))

    def show_help(self):
        """Non blocca il programma: si puo' tenere aperta mentre si lavora. Riparte dalla prima scheda."""
        if not self.isVisible():
            self.tabs.setCurrentIndex(TAB_HELP)
            self.tabs.setFocus(Qt.FocusReason.OtherFocusReason)
        self.show()
        self.raise_()
        self.activateWindow()
