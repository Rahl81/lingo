# -*- coding: utf-8 -*-
"""Tradurre con la chat di DeepSeek, a mano: Lingo prepara il file e le regole, l'utente li porta nella chat e riporta il risultato.

Lingo non carica niente e non legge la pagina: apre soltanto il sito nel browser.
"""

import os

from PySide6.QtCore import QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QRadioButton,
                               QVBoxLayout)

from singletons.interface import interface
from singletons.rule_issues import rule_issues
from singletons.signals import color_signals
from singletons.state import app_state
from singletons.undo import undo
from themes import palettes
from utils import chat_file
from utils.app_log import log
from utils.constants import FLAG_PROGRESS, FLAG_UNVALIDATED, FLAG_VALIDATED
from windows.scan_dialog import reveal_in_explorer
from windows.translate_dialog import auto_flag


def _t(text: str) -> str:
    return interface.text('ChatDialog', text)


class ChatDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t('Translate with the DeepSeek chat'))
        self.setMinimumWidth(660)
        self.items = list(app_state.packages_storage.items())
        self.selected = list(app_state.tableview.selected_items()) if app_state.tableview else []
        self.paths = []

        intro = QLabel(_t('The chat is on the DeepSeek website and you use it with your account. I prepare the file and the rules; '
                          'you take them there and bring the translation back here.'), self)

        self.rb_missing = QRadioButton(self)
        self.rb_all = QRadioButton(self)
        self.rb_selected = QRadioButton(self)
        self.cb_split = QCheckBox(_t('Split into smaller files (if the chat stops halfway)'), self)
        self.btn_prepare = QPushButton(_t('Prepare and open the chat'), self)
        self.btn_rules = QPushButton(_t('Copy the rules again'), self)
        self.btn_folder = QPushButton(_t('Show the file'), self)
        first = self.__group(_t('1. Prepare'), None, (self.rb_missing, self.rb_all, self.rb_selected, self.cb_split),
                             (self.btn_prepare, self.btn_rules, self.btn_folder))

        second = self.__group(_t('2. In the chat'), _t(
            'Click the message box and press Ctrl+V: the rules appear. Then drag the file from the folder into the chat and send. '
            'When the answer is ready, download the translated file.'))

        self.cb_validated = QCheckBox(_t('Also replace the translations already validated'), self)
        self.btn_import = QPushButton(_t('Import the translated file...'), self)
        self.btn_paste = QPushButton(_t('Paste the copied answer'), self)
        self.btn_paste.setToolTip(_t('If the chat gives you text instead of a file: copy it all, then press here'))
        third = self.__group(_t('3. Bring the translation back'), _t(
            'I check codes, placeholders and glossary in every row: the doubtful ones are marked to review.'),
            (self.cb_validated,), (self.btn_import, self.btn_paste))

        self.lbl_status = QLabel(self)
        note = QLabel(_t('The texts of the file go to DeepSeek only when you send them. Its servers are in China: do not send '
                         'personal data.'), self)
        note.setObjectName('muted')
        self.btn_close = QPushButton(interface.text('MainWindow', 'Close'), self)
        bottom = QHBoxLayout()
        bottom.addWidget(note, 1)
        bottom.addWidget(self.btn_close)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        for widget in (intro, first, second, third, self.lbl_status):
            layout.addWidget(widget)
        layout.addLayout(bottom)
        for label in (intro, note, self.lbl_status):
            label.setWordWrap(True)
        for button in (self.btn_prepare, self.btn_rules, self.btn_folder, self.btn_import, self.btn_paste, self.btn_close):
            button.setAutoDefault(False)

        self.btn_prepare.clicked.connect(self.prepare)
        self.btn_rules.clicked.connect(self.copy_rules)
        self.btn_folder.clicked.connect(self.show_file)
        self.btn_import.clicked.connect(self.choose_file)
        self.btn_paste.clicked.connect(lambda: self.bring_back([QApplication.clipboard().text()]))
        self.btn_close.clicked.connect(self.close)
        for radio in (self.rb_missing, self.rb_all, self.rb_selected):
            radio.toggled.connect(self.refresh)
        self.count()
        (self.rb_missing if self.missing else self.rb_all).setChecked(True)
        self.refresh()

    def __group(self, title, text=None, rows=(), buttons=()):
        box = QGroupBox(title, self)
        column = QVBoxLayout(box)
        if text:
            label = QLabel(text, box)
            label.setWordWrap(True)
            column.addWidget(label)
        for widget in rows:
            column.addWidget(widget)
        if buttons:
            line = QHBoxLayout()
            for button in buttons:
                line.addWidget(button)
            line.addStretch(1)
            column.addLayout(line)
        return box

    def count(self) -> None:
        self.missing = chat_file.to_send(i for i in self.items if i.flag == FLAG_UNVALIDATED)
        self.every = chat_file.to_send(self.items)
        self.chosen = chat_file.to_send(self.selected)
        self.rb_missing.setText(_t('Only the rows not translated yet') + f' ({len(self.missing)})')
        self.rb_all.setText(_t('All rows') + f' ({len(self.every)})')
        self.rb_selected.setText(_t('Only the selected rows') + f' ({len(self.chosen)})')
        self.rb_selected.setEnabled(bool(self.chosen))

    def rows(self) -> list:
        return self.missing if self.rb_missing.isChecked() else self.chosen if self.rb_selected.isChecked() else self.every

    def refresh(self) -> None:
        self.btn_prepare.setEnabled(bool(self.rows()))
        self.btn_folder.setEnabled(bool(self.paths))

    def say(self, text: str, problem: bool = False) -> None:
        self.lbl_status.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};' if problem else 'font-weight: bold;')
        self.lbl_status.setText(text)

    # --- andata ---------------------------------------------------------------------------------------------------

    def copy_rules(self) -> None:
        QApplication.clipboard().setText(chat_file.rules_text())
        self.say(_t('Rules copied: paste them in the chat with Ctrl+V.'))

    def show_file(self) -> None:
        if self.paths:
            reveal_in_explorer(self.paths[0])

    def prepare(self) -> None:
        package = app_state.packages_storage.current_package
        try:
            self.paths = chat_file.write(self.rows(), package.name if package else 'mods', self.cb_split.isChecked())
        except OSError as e:
            self.say(_t('The file could not be written: {}').format(e), True)
            return
        log.info('Chat: preparati %d file, %d righe', len(self.paths), len(self.rows()))
        self.refresh()
        self.copy_rules()
        self.say(_t('Ready: {} rows in {} files. The rules are copied: paste them in the chat with Ctrl+V.').format(
            len(self.rows()), len(self.paths)))
        self.show_file()
        QDesktopServices.openUrl(QUrl(chat_file.CHAT_URL))

    # --- ritorno --------------------------------------------------------------------------------------------------

    def choose_file(self) -> None:
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        paths, _filter = QFileDialog.getOpenFileNames(self, _t('Import the translated file...'), folder, 'XML (*.xml *.txt);;* (*)')
        texts = []
        for path in paths:
            try:
                with open(path, 'r', encoding='utf-8-sig', errors='replace') as fp:
                    texts.append(fp.read())
            except OSError as e:
                self.say(_t('The file could not be read: {}').format(os.path.basename(path) + f' ({e})'), True)
                return
        if texts:
            self.bring_back(texts)

    def bring_back(self, texts: list) -> None:
        rows = [row for text in texts for row in chat_file.read(text)]
        if not rows:
            self.say(_t('I found no translated rows here. It must be the file (or the whole text) that the chat gave back.'), True)
            return
        found, strangers = chat_file.match(rows, self.items)
        if not found:
            self.say(_t('These rows do not belong to the open mod.'), True)
            return
        decided = chat_file.decided({i.source for i in self.items if i.flag == FLAG_UNVALIDATED})
        checked = {source: chat_file.check(source, value) for source, value in found.items()}
        done = review = 0
        changed = []
        for item in self.items:
            if item.source in checked:
                if item.flag == FLAG_VALIDATED and not self.cb_validated.isChecked():
                    continue
                value, problems = checked[item.source]
            elif item.flag == FLAG_UNVALIDATED and item.source in decided:
                value, problems = decided[item.source], []
            else:
                continue
            undo.wrap(item)
            item.translate = value
            same = item.source in checked and value == item.source          # la chat l'ha lasciata com'era: decide l'utente
            item.flag = FLAG_PROGRESS if problems or same else auto_flag()
            review += item.flag == FLAG_PROGRESS
            done += item.flag != FLAG_PROGRESS
            changed.append(item)
        undo.commit()
        rule_issues.check_items(changed)
        color_signals.update.emit()
        self.count()
        self.refresh()
        log.info('Chat: importate %d righe, %d da rivedere, %d estranee, %d ancora da tradurre', done, review, strangers, len(self.missing))
        lines = [_t('Imported rows: {}. To review: {}. Still to translate: {}.').format(done, review, len(self.missing))]
        if self.missing:
            lines.append(_t('To finish, choose "Only the rows not translated yet" and prepare again.'))
        if strangers:
            lines.append(_t('Rows ignored because they are not from this mod: {}.').format(strangers))
        self.say('\n'.join(lines))
