# -*- coding: utf-8 -*-
"""Insegnare a Lingo: "Aggiungi alle regole" e "Aggiungi al glossario" dal tasto destro, e l'elenco delle regole aggiunte."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPlainTextEdit, \
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout

from engines import glossary, user_rules
from engines.placeholders import check_placeholders
from singletons.config import config
from singletons.interface import interface
from widgets.check_all import CheckAll
from themes import palettes

GLOSSARY, RULES = 'glossary', 'rules'
ORIGINAL, TRANSLATION, EXACT = range(3)


def _t(text: str) -> str:
    return interface.text('TeachDialog', text)


def _language() -> str:
    return str(config.value('translation', 'destination') or '')[:3].upper()


class _TableDialog(QDialog):
    """Tabella con testo originale e traduzione, più i pulsanti in basso."""

    def __init__(self, headers, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.resize(760, 420)
        self.box = QVBoxLayout(self)
        self.lbl_hint = QLabel(self)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('muted')
        self.box.addWidget(self.lbl_hint)
        self.table = QTableWidget(0, len(headers), self)
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        header = self.table.horizontalHeader()
        for column in range(len(headers)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.box.addWidget(self.table, 1)
        self.lbl_problem = QLabel(self)
        self.lbl_problem.setWordWrap(True)
        self.lbl_problem.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};')
        self.lbl_problem.setVisible(False)

    def buttons(self, *buttons):
        row = QHBoxLayout()
        self.btn_remove = QPushButton(_t('Remove the selected rows'), self)
        self.btn_remove.setAutoDefault(False)
        self.btn_remove.clicked.connect(self.remove_rows)
        row.addWidget(self.btn_remove)
        row.addStretch(1)
        for button in buttons:
            row.addWidget(button)
        self.box.addWidget(self.lbl_problem)
        self.box.addLayout(row)

    def add_row(self, *texts):
        row = self.table.rowCount()
        self.table.insertRow(row)
        for column, text in enumerate(texts):
            self.table.setItem(row, column, QTableWidgetItem(text))
        self.table.resizeRowToContents(row)

    def remove_rows(self):
        for row in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(row)

    def cell(self, row, column) -> str:
        item = self.table.item(row, column)
        return item.text().strip() if item else ''

    def show_problem(self, text: str) -> None:
        self.lbl_problem.setText(text)
        self.lbl_problem.setVisible(bool(text))


class TeachDialog(_TableDialog):
    """Le righe scelte diventano voci del glossario o regole. Prima di salvare si possono correggere e accorciare."""

    def __init__(self, items, mode: str, parent=None):
        self.mode = mode
        headers = [_t('Original'), _t('Translation')] + ([_t('Capital letters')] if mode == GLOSSARY else [])
        super().__init__(headers, parent)
        self.setWindowTitle(_t('Add to the glossary') if mode == GLOSSARY else _t('Add to the rules'))
        self.lbl_hint.setText(
            _t('These terms will always be translated like this, also inside longer sentences. Double-click a cell to '
               'shorten it to the word that matters.') if mode == GLOSSARY else
            _t('These texts will always be translated exactly like this, and similar texts will follow them as an example. '
               'Double-click a cell to correct it.'))
        seen = set()
        for item in items:
            if item.source in seen:
                continue
            seen.add(item.source)
            self.add_row(item.source, item.translate)      # sempre quello che c'è nella riga, anche se è uguale all'originale
            if mode == GLOSSARY:
                exact = QTableWidgetItem(_t('exactly as written'))
                exact.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                exact.setCheckState(Qt.CheckState.Unchecked)
                self.table.setItem(self.table.rowCount() - 1, EXACT, exact)

        self.check_all = CheckAll(self.table, EXACT) if mode == GLOSSARY else None
        self.edt_instruction = None
        if mode == RULES:
            label = QLabel(_t('Do you want to explain a rule in your own words? (optional)'), self)
            self.edt_instruction = QPlainTextEdit(self)
            self.edt_instruction.setPlaceholderText(_t('Example: in descriptions use short sentences. For a single word use "Add to the glossary" instead: it is always respected.'))
            self.edt_instruction.setFixedHeight(64)
            self.box.addWidget(label)
            self.box.addWidget(self.edt_instruction)

        self.btn_save = QPushButton(_t('Add'), self)
        self.btn_cancel = QPushButton(_t('Cancel'), self)
        self.btn_save.setDefault(True)
        self.btn_cancel.setAutoDefault(False)
        self.btn_save.clicked.connect(self.save)
        self.btn_cancel.clicked.connect(self.reject)
        self.buttons(self.btn_cancel, self.btn_save)

    def rows(self) -> list:
        return [(self.cell(r, ORIGINAL), self.cell(r, TRANSLATION), r) for r in range(self.table.rowCount())]

    def problem(self) -> str:
        instruction = self.edt_instruction.toPlainText().strip() if self.edt_instruction else ''
        rows = self.rows()
        if not rows and not instruction:
            return _t('There is nothing to add.')
        for original, translation, row in rows:
            if not original or not translation:
                return _t('Row {}: both the original and the translation are needed.').format(row + 1)
            broken = check_placeholders(original, translation) if self.mode == RULES else []
            if broken:                      # una regola sbagliata varrebbe per sempre: meglio dirlo adesso
                return _t('Row {}: {}').format(row + 1, '; '.join(broken))
        return ''

    def save(self) -> None:
        problem = self.problem()
        if problem:
            self.show_problem(problem)
            return
        try:
            if self.mode == GLOSSARY:
                self.__save_glossary()
            else:
                self.__save_rules()
        except (OSError, ValueError) as e:
            self.show_problem(_t('I could not save: {}').format(e))
            return
        self.accept()

    def __save_glossary(self) -> None:
        user = glossary.load_user()
        broken = glossary.user_problem()
        if broken:                          # riscrivendo un file rovinato si perderebbero le voci che contiene
            raise ValueError(broken)
        new = [glossary.Entry(original, translation, glossary.ESATTE if self.table.item(row, EXACT).checkState()
                              == Qt.CheckState.Checked else glossary.SEGUE, lingua=_language()) for original, translation, row in self.rows()]
        replaced = {e.key for e in new}          # il termine nelle altre lingue resta com'è
        glossary.save_user([e for e in user if e.key not in replaced] + new)

    def __save_rules(self) -> None:
        language = _language()
        new = [user_rules.UserRule(original, translation, '', language) for original, translation, _row in self.rows()]
        for line in self.edt_instruction.toPlainText().splitlines():
            if line.strip():
                new.append(user_rules.UserRule(instruction=line.strip(), language=language))
        user_rules.add(new)


class AddedRulesDialog(_TableDialog):
    """Le regole aggiunte, per correggerle o toglierle."""

    def __init__(self, parent=None):
        super().__init__([_t('Original'), _t('Translation'), _t('Rule in your own words')], parent)
        self.setWindowTitle(_t('Rules I added'))
        self.lbl_hint.setText(_t('They are used by every translation engine and win over all the other rules. '
                                 'Double-click a cell to correct it.'))
        self.btn_save = QPushButton(_t('Save'), self)
        self.btn_cancel = QPushButton(_t('Cancel'), self)
        self.btn_cancel.setAutoDefault(False)
        self.btn_save.clicked.connect(self.save)
        self.btn_cancel.clicked.connect(self.reject)
        self.buttons(self.btn_cancel, self.btn_save)

        rules = user_rules.load()
        self.__others = [r for r in rules if r.language != _language()]        # le altre lingue non si vedono e non si toccano
        for rule in rules:
            if rule.language == _language():
                self.add_row(rule.en, rule.text, rule.instruction)
        problem = user_rules.problem()
        self.show_problem(problem or '')
        self.btn_save.setEnabled(not problem)

    def save(self) -> None:
        rules = []
        for row in range(self.table.rowCount()):
            rule = user_rules.UserRule(self.cell(row, 0), self.cell(row, 1), self.cell(row, 2), _language())
            if not rule.usable or bool(rule.en) != bool(rule.text):
                self.show_problem(_t('Row {}: both the original and the translation are needed.').format(row + 1))
                return
            rules.append(rule)
        try:
            user_rules.save(self.__others + rules)
        except OSError as e:
            QMessageBox.critical(self, self.windowTitle(), _t('I could not save: {}').format(e))
            return
        self.accept()
