# -*- coding: utf-8 -*-

from typing import List

from PySide6.QtCore import Qt, QObject, QRunnable, QThreadPool, Signal
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, \
    QLabel, QMessageBox, QHeaderView, QAbstractItemView, QComboBox

import engines
from engines import http, review, spending
from engines.ai_base import AiEngine
from singletons.config import config
from singletons.interface import interface
from singletons.messages import msg
from singletons.rule_issues import rule_issues
from singletons.signals import color_signals
from singletons.state import app_state
from singletons.undo import undo
from utils.constants import *
from widgets.check_all import CheckAll
from windows import spending_question

COL_APPLY, COL_SOURCE, COL_CURRENT, COL_PROPOSED, COL_REASON = range(5)
SCOPE_ISSUES, SCOPE_UNVALIDATED, SCOPE_ALL, SCOPE_SELECTION = range(4)


class ReviewSignals(QObject):
    progress = Signal(int, int)
    finished = Signal(object)


class ReviewWorker(QRunnable):
    def __init__(self, engine: AiEngine, pairs: list):
        super().__init__()
        self.engine = engine
        self.pairs = pairs
        self.signals = ReviewSignals()

    def run(self):
        try:
            result = review.review_pairs(self.engine, self.pairs, on_progress=self.signals.progress.emit)
        except Exception as exc:     # un errore imprevisto non deve far sparire la finestra
            result = review.ReviewResult(error=msg('Unexpected error: {}', exc), status_code=500)
        self.signals.finished.emit(result)


class ReviewDialog(QDialog):
    """Revisione IA: un motore IA rilegge le traduzioni e propone correzioni; l'utente accetta o rifiuta ogni riga.

    Niente viene modificato finché non si preme 'Applica le selezionate'; l'annulla del programma le riporta indietro.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(1000, 640)
        self.__pool = QThreadPool()
        self.__pool.setMaxThreadCount(1)
        self.__running = False
        self.__proposals: List[review.Proposal] = []

        layout = QVBoxLayout(self)
        self.lbl_hint = QLabel(self)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('muted')
        layout.addWidget(self.lbl_hint)

        row = QHBoxLayout()
        self.lbl_scope = QLabel(self)
        self.cb_scope = QComboBox(self)
        self.lbl_engine = QLabel(self)
        self.cb_engine = QComboBox(self)
        self.btn_start = QPushButton(self)
        for w in (self.lbl_scope, self.cb_scope, self.lbl_engine, self.cb_engine):
            row.addWidget(w)
        row.addStretch(1)
        row.addWidget(self.btn_start)
        layout.addLayout(row)

        self.table = QTableWidget(0, 5, self)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_APPLY, QHeaderView.ResizeMode.ResizeToContents)
        for col in (COL_SOURCE, COL_CURRENT, COL_PROPOSED, COL_REASON):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self.check_all = CheckAll(self.table, COL_APPLY)
        layout.addWidget(self.table, 1)

        self.lbl_status = QLabel(self)
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        row = QHBoxLayout()
        self.btn_all = QPushButton(self)
        self.btn_none = QPushButton(self)
        self.btn_apply = QPushButton(self)
        self.btn_close = QPushButton(self)
        for b in (self.btn_all, self.btn_none):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.btn_apply)
        row.addWidget(self.btn_close)
        layout.addLayout(row)

        self.btn_start.clicked.connect(self.start_click)
        self.btn_all.clicked.connect(lambda: self.set_all(True))
        self.btn_none.clicked.connect(lambda: self.set_all(False))
        self.btn_apply.clicked.connect(self.apply)
        self.btn_close.clicked.connect(self.close)
        self.table.itemChanged.connect(lambda *_: self.refresh_buttons())

        self.retranslate()
        self.fill_engines()
        self.refresh_buttons()

    def retranslate(self):
        t = lambda s: interface.text('ReviewDialog', s)
        self.setWindowTitle(t('AI review'))
        self.lbl_hint.setText(t('An AI engine rereads the translations and proposes fixes. Nothing changes until you '
                                'tick the proposals you agree with and press "Apply selected".'))
        self.lbl_scope.setText(t('Review:'))
        self.cb_scope.clear()
        self.cb_scope.addItems([t('Rows with problems (Check translations)'),
                                t('Automatic and partial translations (not validated)'),
                                t('All translated rows, even validated'), t('Selection only')])
        self.lbl_engine.setText(t('Engine:'))
        self.btn_start.setText(t('Start review'))
        self.btn_all.setText(t('Select all'))
        self.btn_none.setText(t('Deselect all'))
        self.btn_apply.setText(t('Apply selected'))
        self.btn_close.setText(t('Close'))
        self.table.setHorizontalHeaderLabels(['', t('Original'), t('Current'), t('Proposed'), t('Reason')])
        self.lbl_status.setText(t('Choose what to review and press "Start review".'))

    def fill_engines(self):
        self.cb_engine.clear()
        for e in engines.ENGINES.values():
            if isinstance(e, AiEngine):
                self.cb_engine.addItem(e.label, e.name)
        saved = config.value('api', 'engine')
        index = self.cb_engine.findData(saved)
        self.cb_engine.setCurrentIndex(index if index >= 0 else 0)

    # --- scelta delle righe
    def items_to_review(self):
        storage = app_state.packages_storage
        items = [i for i in storage.items() if rule_issues.is_checkable(i)]
        scope = self.cb_scope.currentIndex()
        if scope == SCOPE_ISSUES:
            rule_issues.check_items(items)
            return [i for i in items if rule_issues.get(i)]
        if scope == SCOPE_UNVALIDATED:
            return [i for i in items if i.flag != FLAG_VALIDATED]
        if scope == SCOPE_SELECTION:
            selected = app_state.tableview.selected_items() if app_state.tableview else []
            return [i for i in selected if rule_issues.is_checkable(i)]
        return items

    # --- esecuzione
    def start_click(self):
        if self.__running:
            http.cancel_event.set()
            return

        engine = engines.get_engine(self.cb_engine.currentData())
        t = lambda s: interface.text('ReviewDialog', s)
        if not isinstance(engine, AiEngine) or not engine.available:
            QMessageBox.warning(self, self.windowTitle(), t('The selected engine is not ready: set it up in Options, '
                                                            '"AI engines" tab.'))
            return
        items = self.items_to_review()
        if not items:
            QMessageBox.information(self, self.windowTitle(), t('There are no rows to review with this choice.'))
            return

        pairs = [(i.source, i.translate) for i in items]
        agreed, first_call = spending_question.agree(self, engine, [a + b for a, b in pairs],
                                                     len(review.review_prompt()) if engine.paid else 0,
                                                     len(review.make_groups(pairs)))
        if not agreed:
            return
        self.__meter = spending.start(first_call)
        http.cancel_event.clear()
        self.__running = True
        self.__proposals = []
        self.table.setRowCount(0)
        self.btn_start.setText(t('Stop'))
        self.lbl_status.setText(t('Reviewing...'))
        self.refresh_buttons()

        worker = ReviewWorker(engine, pairs)
        worker.setAutoDelete(True)
        worker.signals.progress.connect(self.on_progress)
        worker.signals.finished.connect(self.on_finished)
        self.__pool.start(worker)

    def on_progress(self, done, total):
        self.lbl_status.setText(interface.text('ReviewDialog', 'Reviewing... {} of {}').format(done, total))

    def on_finished(self, result: review.ReviewResult):
        t = lambda s: interface.text('ReviewDialog', s)
        self.__running = False
        spending.finish(self.__meter)
        self.btn_start.setText(t('Start review'))
        self.__proposals = result.proposals

        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for p in result.proposals:
            row = self.table.rowCount()
            self.table.insertRow(row)
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            check.setCheckState(Qt.CheckState.Unchecked)       # niente è accettato in automatico
            self.table.setItem(row, COL_APPLY, check)
            for col, text in ((COL_SOURCE, p.source), (COL_CURRENT, p.current), (COL_PROPOSED, p.proposed),
                              (COL_REASON, p.reason)):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.table.setItem(row, col, item)
        self.table.blockSignals(False)
        self.table.resizeRowsToContents()

        text = t('Review finished: {} proposals, {} rows already fine, {} not reviewed.').format(
            len(result.proposals), result.unchanged, len(result.failed))
        if result.refused:
            text += ' ' + t('{} rejected by the service.').format(result.refused)
        if result.stopped:
            text += ' ' + result.stopped
        if result.error:
            text += ' ' + result.error
        self.lbl_status.setText(text)
        self.refresh_buttons()

    # --- scelte e applicazione
    def checked_rows(self) -> List[int]:
        return [r for r in range(self.table.rowCount())
                if self.table.item(r, COL_APPLY).checkState() == Qt.CheckState.Checked]

    def set_all(self, state: bool):
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            self.table.item(r, COL_APPLY).setCheckState(Qt.CheckState.Checked if state else Qt.CheckState.Unchecked)
        self.table.blockSignals(False)
        self.refresh_buttons()

    def refresh_buttons(self):
        has = self.table.rowCount() > 0 and not self.__running
        self.btn_all.setEnabled(has)
        self.btn_none.setEnabled(has)
        self.btn_apply.setEnabled(has and bool(self.checked_rows()))
        self.cb_scope.setEnabled(not self.__running)
        self.cb_engine.setEnabled(not self.__running)

    def apply(self) -> int:
        chosen = [self.__proposals[r] for r in self.checked_rows()]
        by_key = {(p.source, p.current): p for p in chosen}
        changed = 0
        for item in app_state.packages_storage.items():
            p = by_key.get((item.source, item.translate))    # solo se la riga non è cambiata nel frattempo
            if p:
                undo.wrap(item)
                item.translate = p.proposed
                if item.flag != FLAG_VALIDATED:
                    item.flag = FLAG_TRANSLATED               # accettata dall'utente, ma pur sempre della IA
                changed += 1
        undo.commit()
        rule_issues.check_items(app_state.packages_storage.items())
        color_signals.update.emit()
        if app_state.tableview:
            app_state.tableview.refresh()

        # le righe applicate escono dall'elenco
        for r in reversed(self.checked_rows()):
            del self.__proposals[r]
            self.table.removeRow(r)
        self.refresh_buttons()
        self.lbl_status.setText(interface.text('ReviewDialog', 'Rows updated: {}').format(changed))
        return changed

    def closeEvent(self, event):
        if self.__running:
            http.cancel_event.set()
            self.__pool.waitForDone(5000)
        super().closeEvent(event)
