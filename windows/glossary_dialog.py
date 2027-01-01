# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, \
    QLabel, QLineEdit, QMessageBox, QHeaderView, QAbstractItemView, QComboBox

from engines import glossary, prompt
from singletons.interface import interface
from singletons.config import config
from themes import palettes
from windows import community_dialog

COL_EN, COL_IT, COL_CASE, COL_NOTE, COL_LANG, COL_ORIGIN = range(6)
CASE_VALUES = (glossary.SEGUE, glossary.ESATTE)


class GlossaryDialog(QDialog):
    """Glossario: i termini che i motori IA devono tradurre sempre allo stesso modo e che 'Controlla traduzioni' verifica.

    Le voci di regole_it.yaml si vedono ma non si modificano da qui (in grigio): per cambiarne una basta aggiungere
    la propria con lo stesso termine inglese, vince quella dell'utente.
    """

    def __init__(self, parent=None, path=None):
        super().__init__(parent)
        self.__path = path
        self.resize(820, 520)

        layout = QVBoxLayout(self)
        self.lbl_hint = QLabel(self)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('muted')
        layout.addWidget(self.lbl_hint)

        self.edt_filter = QLineEdit(self)
        layout.addWidget(self.edt_filter)

        self.table = QTableWidget(0, 6, self)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_EN, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_IT, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_NOTE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_CASE, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_LANG, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_ORIGIN, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table)

        shared = QHBoxLayout()
        self.btn_download = QPushButton(self)
        self.btn_share = QPushButton(self)
        self.btn_drop = QPushButton(self)
        shared.addWidget(self.btn_download)
        shared.addWidget(self.btn_share)
        shared.addStretch(1)
        shared.addWidget(self.btn_drop)
        layout.addLayout(shared)

        row = QHBoxLayout()
        self.btn_add = QPushButton(self)
        self.btn_remove = QPushButton(self)
        self.btn_save = QPushButton(self)
        self.btn_cancel = QPushButton(self)
        row.addWidget(self.btn_add)
        row.addWidget(self.btn_remove)
        row.addStretch(1)
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_cancel)
        layout.addLayout(row)

        self.lbl_problem = QLabel(self)
        self.lbl_problem.setWordWrap(True)
        self.lbl_problem.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};')
        layout.insertWidget(1, self.lbl_problem)

        self.btn_add.clicked.connect(self.add_row)
        self.btn_remove.clicked.connect(self.remove_rows)
        self.btn_save.clicked.connect(self.save)
        self.btn_cancel.clicked.connect(self.reject)
        self.edt_filter.textChanged.connect(self.apply_filter)
        self.btn_download.clicked.connect(self.download)
        self.btn_share.clicked.connect(self.share)
        self.btn_drop.clicked.connect(self.drop_downloaded)

        self.retranslate()
        self.load()

    def retranslate(self):
        t = lambda s: interface.text('GlossaryDialog', s)
        self.setWindowTitle(t('Glossary'))
        self.lbl_hint.setText(t('Terms translated always in the same way. Your own entries win over the grey ones '
                                'from regole_it.yaml. Capitalization: "follows" adapts to the text, "exact" keeps it as written.'))
        self.edt_filter.setPlaceholderText(t('Search...'))
        self.table.setHorizontalHeaderLabels([t('English'), t('Translation'), t('Capitalization'), t('Note'), t('Language'), t('Source')])
        self.__fit_headers()
        self.btn_add.setText(t('Add'))
        self.btn_remove.setText(t('Remove'))
        self.btn_save.setText(t('Save'))
        self.btn_cancel.setText(t('Cancel'))
        self.btn_download.setText(interface.text('Community', 'Download community terms...'))
        self.btn_share.setText(interface.text('Community', 'Share my terms...'))
        self.btn_drop.setText(interface.text('Community', 'Remove downloaded terms'))
        self.__case_names = (t('follows'), t('exact'))
        self.__all_languages = t('all')
        self.__origin_names = {glossary.ORIGIN_RULES: t('rules'), glossary.ORIGIN_USER: t('yours'),
                               glossary.ORIGIN_COMMUNITY: interface.text('Community', 'community')}

    def __fit_headers(self):
        """Con il tema la larghezza delle intestazioni non conta il testo: 'Origine' usciva tagliata."""
        font = QFont(self.table.horizontalHeader().font())
        font.setBold(True)
        metrics = QFontMetrics(font)
        for col in (COL_CASE, COL_LANG, COL_ORIGIN):
            item = self.table.horizontalHeaderItem(col)
            item.setSizeHint(QSize(metrics.horizontalAdvance(item.text()) + 24, 26))

    # --- caricamento e lettura della tabella
    def load(self):
        rules = prompt.rules_for(config.value('translation', 'destination'))
        user = glossary.load_user(self.__path)
        # un file rovinato si leggerebbe come vuoto: salvando si perderebbe tutto quello che c'è scritto
        problem = glossary.user_problem(self.__path)
        self.lbl_problem.setVisible(bool(problem))
        self.lbl_problem.setText('' if not problem else problem + '\n' + interface.text(
            'GlossaryDialog', 'Correct the file by hand before saving from here, so your entries are not lost: {}').format(
            glossary.user_path(self.__path)))
        self.btn_save.setEnabled(not problem)
        current = glossary.language_key()
        user_keys = {e.en.lower() for e in user if e.applies(current)}
        entries = [e for e in glossary.entries_from_rules(rules) if e.en.lower() not in user_keys] + user
        self.__show(entries + glossary.load_community(self.__path))

    def __show(self, entries):
        self.table.setRowCount(0)
        for e in sorted(entries, key=lambda x: x.en.lower()):
            self.append(e)
        self.btn_drop.setEnabled(any(e.origin == glossary.ORIGIN_COMMUNITY for e in entries))
        self.apply_filter(self.edt_filter.text())

    def __refresh_downloaded(self):
        """Rimette i termini scaricati senza toccare le voci che si stanno scrivendo."""
        self.__show([e for e in self.entries() if e.origin != glossary.ORIGIN_COMMUNITY]
                    + glossary.load_community(self.__path))

    # --- glossari condivisi
    def __own_entries(self):
        return [e for e in self.entries() if e.origin == glossary.ORIGIN_USER and e.en and e.it]

    def download(self):
        if community_dialog.fetch_and_choose(self, self.__own_entries(), self.__path):
            self.__refresh_downloaded()

    def share(self):
        community_dialog.ShareDialog(self, self.__own_entries()).exec()

    def drop_downloaded(self):
        answer = QMessageBox.question(self, self.windowTitle(), interface.text(
            'Community', 'Remove all the terms downloaded from the community? Yours stay.'))
        if answer == QMessageBox.StandardButton.Yes:
            glossary.save_community([], self.__path)
            self.__refresh_downloaded()

    def append(self, entry: glossary.Entry):
        row = self.table.rowCount()
        self.table.insertRow(row)
        own = entry.origin == glossary.ORIGIN_USER
        for col, text in ((COL_EN, entry.en), (COL_IT, entry.it), (COL_NOTE, entry.note)):
            item = QTableWidgetItem(text)
            if not own:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setForeground(Qt.GlobalColor.gray)
            self.table.setItem(row, col, item)
        combo = QComboBox(self.table)
        combo.addItems(self.__case_names)
        combo.setCurrentIndex(CASE_VALUES.index(entry.maiuscole))
        combo.setEnabled(own)
        self.table.setCellWidget(row, COL_CASE, combo)
        language = QComboBox(self.table)
        current = glossary.language_key()
        language.addItem(self.__all_languages, '')
        for code in sorted({current, entry.lingua} - {''}):
            language.addItem(code, code)
        # le voci delle regole valgono per la lingua in uso
        language.setCurrentIndex(language.findData(entry.lingua if own else current))
        language.setEnabled(own)
        self.table.setCellWidget(row, COL_LANG, language)
        origin = QTableWidgetItem(self.__origin_names[entry.origin])
        origin.setFlags(origin.flags() & ~Qt.ItemFlag.ItemIsEditable)
        origin.setData(Qt.ItemDataRole.UserRole, entry.origin)
        self.table.setItem(row, COL_ORIGIN, origin)

    def entries(self):
        result = []
        for row in range(self.table.rowCount()):
            origin = self.table.item(row, COL_ORIGIN).data(Qt.ItemDataRole.UserRole)
            combo = self.table.cellWidget(row, COL_CASE)
            result.append(glossary.Entry(
                self.table.item(row, COL_EN).text().strip(), self.table.item(row, COL_IT).text().strip(),
                CASE_VALUES[combo.currentIndex()], self.table.item(row, COL_NOTE).text().strip(), origin,
                self.table.cellWidget(row, COL_LANG).currentData()))
        return result

    # --- azioni
    def add_row(self):
        self.edt_filter.clear()
        self.append(glossary.Entry('', '', glossary.SEGUE, '', glossary.ORIGIN_USER, glossary.language_key()))
        row = self.table.rowCount() - 1
        self.table.setCurrentCell(row, COL_EN)
        self.table.editItem(self.table.item(row, COL_EN))

    def remove_rows(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            if self.table.item(row, COL_ORIGIN).data(Qt.ItemDataRole.UserRole) == glossary.ORIGIN_USER:
                self.table.removeRow(row)

    def apply_filter(self, text):
        text = text.strip().lower()
        for row in range(self.table.rowCount()):
            hit = not text or any(text in self.table.item(row, c).text().lower() for c in (COL_EN, COL_IT, COL_NOTE))
            self.table.setRowHidden(row, not hit)

    def problem(self):
        """Primo problema che impedisce di salvare (o None)."""
        seen = set()
        for e in self.entries():
            if e.origin != glossary.ORIGIN_USER:
                continue
            if not e.en or not e.it:
                return interface.text('GlossaryDialog', 'Every entry needs both the English and the Italian term.')
            if e.key in seen:
                return interface.text('GlossaryDialog', 'The term "{}" appears twice.').format(e.en)
            seen.add(e.key)
        return None

    def save(self):
        message = self.problem()
        if message:
            QMessageBox.warning(self, self.windowTitle(), message)
            return
        try:
            glossary.save_user(self.entries(), self.__path)
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(),
                                 interface.text('GlossaryDialog', 'Cannot save the glossary: {}').format(exc))
            return
        self.accept()
