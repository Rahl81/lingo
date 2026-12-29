# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, \
    QLabel, QLineEdit, QMessageBox, QHeaderView, QAbstractItemView, QComboBox

from engines import glossary, prompt
from singletons.interface import interface
from singletons.config import config
from themes import palettes

COL_EN, COL_IT, COL_CASE, COL_NOTE, COL_ORIGIN = range(5)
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

        self.table = QTableWidget(0, 5, self)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_EN, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_IT, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_NOTE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_CASE, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_ORIGIN, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table)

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

        self.retranslate()
        self.load()

    def retranslate(self):
        t = lambda s: interface.text('GlossaryDialog', s)
        self.setWindowTitle(t('Glossary'))
        self.lbl_hint.setText(t('Terms translated always in the same way. Your own entries win over the grey ones '
                                'from regole_it.yaml. Capitalization: "follows" adapts to the text, "exact" keeps it as written.'))
        self.edt_filter.setPlaceholderText(t('Search...'))
        self.table.setHorizontalHeaderLabels([t('English'), t('Italian'), t('Capitalization'), t('Note'), t('Source')])
        self.btn_add.setText(t('Add'))
        self.btn_remove.setText(t('Remove'))
        self.btn_save.setText(t('Save'))
        self.btn_cancel.setText(t('Cancel'))
        self.__case_names = (t('follows'), t('exact'))
        self.__origin_names = {glossary.ORIGIN_RULES: t('rules'), glossary.ORIGIN_USER: t('yours')}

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
        user_keys = {e.en.lower() for e in user}
        entries = [e for e in glossary.entries_from_rules(rules) if e.en.lower() not in user_keys] + user
        self.table.setRowCount(0)
        for e in sorted(entries, key=lambda x: x.en.lower()):
            self.append(e)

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
                CASE_VALUES[combo.currentIndex()], self.table.item(row, COL_NOTE).text().strip(), origin))
        return result

    # --- azioni
    def add_row(self):
        self.edt_filter.clear()
        self.append(glossary.Entry('', '', glossary.SEGUE, '', glossary.ORIGIN_USER))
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
            if e.en.lower() in seen:
                return interface.text('GlossaryDialog', 'The term "{}" appears twice.').format(e.en)
            seen.add(e.en.lower())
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
