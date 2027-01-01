# -*- coding: utf-8 -*-

"""Le due finestre dei glossari condivisi: scaricare i termini della comunità e condividere i propri."""

import os

from PySide6.QtCore import Qt, QProcess, QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, \
    QPushButton, QLabel, QComboBox, QHeaderView, QAbstractItemView, QPlainTextEdit, QFileDialog, QMessageBox

from engines import community, glossary, prompt
from singletons.config import config
from singletons.interface import interface
from utils import winpaths


def _t(text: str) -> str:
    return interface.text('Community', text)


def _item(text: str) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled)
    item.setToolTip(text)
    return item


def _tick(checked: bool) -> QTableWidgetItem:
    item = QTableWidgetItem()
    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
    item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
    return item


def _table(parent, titles) -> QTableWidget:
    table = QTableWidget(0, len(titles), parent)
    table.setHorizontalHeaderLabels(titles)
    table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    table.verticalHeader().setVisible(False)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    return table


def _label(parent, text: str, muted: bool = False) -> QLabel:
    label = QLabel(text, parent)
    label.setWordWrap(True)
    if muted:
        label.setObjectName('muted')
    return label


def fetch_and_choose(parent, user, path=None) -> bool:
    """Scarica i termini della lingua in uso e li fa scegliere. True se i termini scaricati sono cambiati."""
    language = glossary.language_key()
    title = _t('Community terms')
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        status, terms, rejected = community.download(language)
    finally:
        QApplication.restoreOverrideCursor()
    if status == community.ERROR:
        QMessageBox.warning(parent, title, _t('Cannot download the community terms. Check your internet connection and try again later.'))
        return False
    if status == community.NOTHING:
        QMessageBox.information(parent, title, _t('There are no community terms for your language ({}) yet. You can be the first: use "Share my terms...".').format(language))
        return False
    dialog = DownloadDialog(parent, terms, rejected, language, user, path)
    if not dialog.new and not dialog.different:
        QMessageBox.information(parent, title, _t('You already have all the community terms for your language.'))
        return False
    return dialog.exec() == QDialog.DialogCode.Accepted


class DownloadDialog(QDialog):
    """Tre gruppi: Nuovi (spuntati), Diversi (di partenza resta la propria traduzione), Uguali (solo contati)."""

    def __init__(self, parent, terms, rejected, language, user, path=None):
        super().__init__(parent)
        self.__path, self.__language, self.__user = path, language, user
        self.__rules = prompt.rules_for(config.value('translation', 'destination'))
        current = glossary.base(self.__rules, user, glossary.load_community(path), language)
        self.new, self.different, equal = community.compare(terms, current)
        self.setWindowTitle(_t('Community terms') + f' - {language}')
        self.resize(780, 520)

        layout = QVBoxLayout(self)
        layout.addWidget(_label(self, _t('These terms were written by other players. Nothing is added until you press the button. Your own terms are never changed, and you can remove all the downloaded ones at any time.'), True))
        self.table = _table(self, ['', _t('English'), _t('Yours now'), _t('Community'), _t('Note')])
        self.__rows = []                       # (riga, Choice, casella o None, menu)
        if self.new:
            self.__section(_t('New ({})').format(len(self.new)))
            for choice in self.new:
                self.__add(choice)
        if self.different:
            self.__section(_t('Different ({}) - yours stays unless you choose the other one').format(len(self.different)))
            for choice in self.different:
                self.__add(choice)
        layout.addWidget(self.table)

        notes = [_t('Already the same as yours: {}').format(equal)] if equal else []
        if rejected:
            notes.append(_t('Skipped because not valid: {}').format(rejected))
        if notes:
            layout.addWidget(_label(self, '   '.join(notes), True))

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_add = QPushButton(_t('Add the chosen terms'), self)
        self.btn_cancel = QPushButton(_t('Cancel'), self)
        row.addWidget(self.btn_add)
        row.addWidget(self.btn_cancel)
        layout.addLayout(row)
        self.btn_add.clicked.connect(self.apply)
        self.btn_cancel.clicked.connect(self.reject)

    def __section(self, text):
        row = self.table.rowCount()
        self.table.insertRow(row)
        item = _item(text)
        font = item.font()
        font.setBold(True)
        item.setFont(font)
        self.table.setItem(row, 0, item)
        self.table.setSpan(row, 0, 1, self.table.columnCount())

    def __add(self, choice):
        row = self.table.rowCount()
        self.table.insertRow(row)
        new = choice.mine is None
        tick = _tick(True) if new else _item('')
        self.table.setItem(row, 0, tick)
        self.table.setItem(row, 1, _item(choice.en))
        self.table.setItem(row, 2, _item('' if new else choice.mine))
        combo = QComboBox(self.table)
        if not new:
            combo.addItem(_t('Keep mine'), None)
        for term in choice.options:
            combo.addItem(term.it, term)
        self.table.setCellWidget(row, 3, combo)
        note = _item('')
        self.table.setItem(row, 4, note)

        def show_note():
            term = combo.currentData()
            note.setText(term.note if term else '')
            note.setToolTip(note.text())

        combo.currentIndexChanged.connect(show_note)
        show_note()
        self.__rows.append((row, choice, tick if new else None, combo))

    def row_of(self, en):
        """(casella, menu) di un termine: serve alle prove."""
        return next((tick, combo) for _, c, tick, combo in self.__rows if c.en == en)

    def chosen(self):
        result = []
        for _, _, tick, combo in self.__rows:
            if tick is None or tick.checkState() == Qt.CheckState.Checked:
                if combo.currentData() is not None:
                    result.append(combo.currentData())
        return result

    def apply(self):
        chosen = self.chosen()
        if not chosen:
            self.reject()
            return
        entries = community.adopt(chosen, self.__language, self.__rules, self.__user,
                                  glossary.load_community(self.__path))
        try:
            glossary.save_community(entries, self.__path)
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(),
                                 interface.text('GlossaryDialog', 'Cannot save the glossary: {}').format(exc))
            return
        self.accept()


class ShareDialog(QDialog):
    """Si spuntano i termini da dare (nessuno di partenza), si vede il file, lo si salva e si allega su GitHub."""

    def __init__(self, parent, user, language=None):
        super().__init__(parent)
        self.__language = language or glossary.language_key()
        self.entries = sorted((e for e in user if e.en.strip() and e.applies(self.__language)), key=lambda e: e.en.lower())
        self.setWindowTitle(_t('Share my terms') + f' - {self.__language}')
        self.resize(720, 600)

        layout = QVBoxLayout(self)
        layout.addWidget(_label(self, _t('Tick only the terms you want to give to other players. Only these three things are sent: English word, translation and note. The program sends nothing by itself: you attach the file on GitHub (free account needed), where everyone can read it.')))
        self.table = _table(self, ['', _t('English'), _t('Translation'), _t('Note')])
        reasons = {community.EMPTY: _t('no translation'), community.LONG: _t('too long'),
                   community.SYMBOLS: _t('has symbols or codes'), community.LINK: _t('has a web address')}
        for e in self.entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            problem = community.problem_of(e.en.strip(), e.it.strip(), e.note.strip())
            tick = _tick(False)
            if problem:
                tick.setFlags(Qt.ItemFlag.NoItemFlags)
            self.table.setItem(row, 0, tick)
            self.table.setItem(row, 1, _item(e.en))
            self.table.setItem(row, 2, _item(e.it))
            self.table.setItem(row, 3, _item(f'{e.note} ({reasons[problem]})'.strip() if problem else e.note))
        layout.addWidget(self.table, 2)
        if not self.entries:
            layout.addWidget(_label(self, _t('You have no terms of your own for this language yet: add them in the Glossary first.')))

        layout.addWidget(_label(self, _t('This is the whole file that will be shared:'), True))
        self.preview = QPlainTextEdit(self)
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_save = QPushButton(_t('Save the file and open GitHub'), self)
        self.btn_cancel = QPushButton(_t('Cancel'), self)
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_cancel)
        layout.addLayout(row)
        self.btn_save.clicked.connect(self.share)
        self.btn_cancel.clicked.connect(self.reject)
        self.table.itemChanged.connect(self.refresh)
        self.refresh()

    def chosen(self):
        return [e for row, e in enumerate(self.entries) if self.table.item(row, 0).checkState() == Qt.CheckState.Checked]

    def refresh(self, *_):
        chosen = self.chosen()
        self.preview.setPlainText(community.build(chosen, self.__language) if chosen else '')
        self.btn_save.setEnabled(bool(chosen))

    def share(self):
        chosen = self.chosen()
        if not chosen:
            return
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        path, _ = QFileDialog.getSaveFileName(self, self.windowTitle(),
                                              os.path.join(folder, community.file_name(self.__language)), 'JSON (*.json)')
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8') as fp:
                fp.write(community.build(chosen, self.__language))
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(),
                                 interface.text('GlossaryDialog', 'Cannot save the glossary: {}').format(exc))
            return
        QMessageBox.information(self, self.windowTitle(), _t('The file is saved. Now GitHub opens in your browser and the folder with the file opens too: drag the file into the page and press the green button.'))
        QProcess.startDetached(winpaths.explorer(), [f'/select,{os.path.abspath(path)}'])
        QDesktopServices.openUrl(QUrl(community.share_url(self.__language)))
        self.accept()
