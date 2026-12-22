# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, \
    QLabel, QMessageBox, QHeaderView, QAbstractItemView, QProgressDialog, QApplication, QSplitter

from engines import consistency
from singletons.interface import interface
from singletons.signals import color_signals
from singletons.state import app_state
from singletons.undo import undo
from utils.constants import *

APPLICABLE_FLAGS = (FLAG_UNVALIDATED, FLAG_PROGRESS, FLAG_TRANSLATED)    # le righe validate dall'utente non si toccano


class ConsistencyDialog(QDialog):
    """Testi originali con più traduzioni nei dizionari: si sceglie quale tenere.

    La scelta non modifica i dizionari: si salva in scelte_traduzioni.yaml e da allora la ricerca nei dizionari
    (traduzione dai dizionari, memoria di traduzione) usa quella traduzione, senza segnalare ambiguità.
    """

    def __init__(self, parent=None, directory=None, choices_path=None):
        super().__init__(parent)
        self.resize(900, 600)
        self.__directory = directory or (app_state.dictionaries_storage.directory if app_state.dictionaries_storage else '')
        self.__path = choices_path
        self.__found = []
        self.__choices = dict(consistency.load_choices(self.__path))

        layout = QVBoxLayout(self)
        self.lbl_hint = QLabel(self)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('muted')
        layout.addWidget(self.lbl_hint)

        split = QSplitter(Qt.Orientation.Vertical, self)
        self.table = QTableWidget(0, 4, self)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.variants = QTableWidget(0, 3, self)
        self.variants.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.variants.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.variants.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.variants.verticalHeader().setVisible(False)
        self.variants.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.variants.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.variants.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        split.addWidget(self.table)
        split.addWidget(self.variants)
        layout.addWidget(split, 1)

        self.lbl_status = QLabel(self)
        layout.addWidget(self.lbl_status)

        row = QHBoxLayout()
        self.btn_scan = QPushButton(self)
        self.btn_choose = QPushButton(self)
        self.btn_most_used = QPushButton(self)
        self.btn_apply = QPushButton(self)
        self.btn_save = QPushButton(self)
        self.btn_close = QPushButton(self)
        for b in (self.btn_scan, self.btn_choose, self.btn_most_used, self.btn_apply):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_close)
        layout.addLayout(row)

        self.btn_scan.clicked.connect(self.run_scan)
        self.btn_choose.clicked.connect(self.choose_selected)
        self.btn_most_used.clicked.connect(self.choose_most_used_all)
        self.btn_apply.clicked.connect(self.apply_to_open_file)
        self.btn_save.clicked.connect(self.save)
        self.btn_close.clicked.connect(self.reject)
        self.table.itemSelectionChanged.connect(self.show_variants)

        self.retranslate()
        self.refresh_buttons()

    def retranslate(self):
        t = lambda s: interface.text('ConsistencyDialog', s)
        self.setWindowTitle(t('Dictionary inconsistencies'))
        self.lbl_hint.setText(t('Texts that your dictionaries translate in different ways. Pick the translation to keep: '
                                'the dictionaries are not modified, your choice is stored and used from now on.'))
        self.table.setHorizontalHeaderLabels([t('Original'), t('Variants'), t('Uses'), t('Chosen')])
        self.variants.setHorizontalHeaderLabels([t('Translation'), t('Dictionaries'), t('Names')])
        self.btn_scan.setText(t('Search'))
        self.btn_choose.setText(t('Use the selected translation'))
        self.btn_most_used.setText(t('Choose the most used for all'))
        self.btn_apply.setText(t('Apply to the open file'))
        self.btn_save.setText(t('Save choices'))
        self.btn_close.setText(t('Close'))
        self.lbl_status.setText(t('Press "Search" to analyse the dictionaries.'))

    def refresh_buttons(self):
        has = bool(self.__found)
        self.btn_choose.setEnabled(has)
        self.btn_most_used.setEnabled(has)
        self.btn_apply.setEnabled(bool(self.__choices) and bool(app_state.packages_storage and app_state.packages_storage.items()))

    # --- ricerca
    def run_scan(self):
        t = lambda s: interface.text('ConsistencyDialog', s)
        progress = QProgressDialog(t('Reading the dictionaries...'), t('Cancel'), 0, 100, self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)

        def on_progress(done, total):
            progress.setMaximum(max(total, 1))
            progress.setValue(done)
            QApplication.processEvents()

        self.__found = consistency.scan(self.__directory, on_progress, progress.wasCanceled)
        progress.close()
        self.fill()

    def fill(self):
        self.table.setRowCount(0)
        for inc in self.__found:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(inc.source))
            self.table.setItem(row, 1, QTableWidgetItem(str(len(inc.variants))))
            self.table.setItem(row, 2, QTableWidgetItem(str(inc.uses)))
            self.table.setItem(row, 3, QTableWidgetItem(self.__choices.get(inc.source, '')))
        t = interface.text('ConsistencyDialog', '{} texts with more than one translation.')
        self.lbl_status.setText(t.format(len(self.__found)))
        self.variants.setRowCount(0)
        self.refresh_buttons()
        if self.__found:
            self.table.selectRow(0)

    def current(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self.__found[rows[0].row()] if rows else None

    def show_variants(self):
        inc = self.current()
        self.variants.setRowCount(0)
        if not inc:
            return
        chosen = self.__choices.get(inc.source)
        for translation, names in sorted(inc.variants.items(), key=lambda kv: -len(kv[1])):
            row = self.variants.rowCount()
            self.variants.insertRow(row)
            first = QTableWidgetItem(translation)
            first.setData(Qt.ItemDataRole.UserRole, translation)
            if translation == chosen:
                font = first.font()
                font.setBold(True)
                first.setFont(font)
            self.variants.setItem(row, 0, first)
            self.variants.setItem(row, 1, QTableWidgetItem(str(len(names))))
            self.variants.setItem(row, 2, QTableWidgetItem(', '.join(names[:6]) + (' ...' if len(names) > 6 else '')))

    # --- scelte
    def set_choice(self, source, translation):
        self.__choices[source] = translation
        for row, inc in enumerate(self.__found):
            if inc.source == source:
                self.table.item(row, 3).setText(translation)

    def choose_selected(self):
        inc = self.current()
        rows = self.variants.selectionModel().selectedRows()
        if inc and rows:
            self.set_choice(inc.source, self.variants.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole))
            self.show_variants()
            self.refresh_buttons()

    def choose_most_used_all(self):
        question = interface.text('ConsistencyDialog',
                                  'For all {} texts without a choice, keep the translation used by most dictionaries?')
        todo = [i for i in self.__found if i.source not in self.__choices]
        if not todo:
            return
        if QMessageBox.question(self, self.windowTitle(), question.format(len(todo))) != QMessageBox.StandardButton.Yes:
            return
        for inc in todo:
            self.set_choice(inc.source, inc.most_used())
        self.show_variants()
        self.refresh_buttons()

    def apply_to_open_file(self):
        storage = app_state.packages_storage
        changed = 0
        for item in storage.items():
            chosen = self.__choices.get(item.source)
            if chosen and item.flag in APPLICABLE_FLAGS and item.translate != chosen:
                undo.wrap(item)
                item.translate = chosen
                item.flag = FLAG_TRANSLATED
                changed += 1
        undo.commit()
        color_signals.update.emit()
        QMessageBox.information(self, self.windowTitle(),
                                interface.text('ConsistencyDialog', 'Rows updated in the open file: {}').format(changed))

    def save(self):
        try:
            consistency.save_choices(self.__choices, self.__path)
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(),
                                 interface.text('ConsistencyDialog', 'Cannot save the choices: {}').format(exc))
            return
        self.accept()
