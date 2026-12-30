# -*- coding: utf-8 -*-
"""Finestra "Aggiorna le mie traduzioni": cerca i mod cambiati, traduce solo le righe nuove e scrive dopo la conferma."""

import os
from typing import Dict, List, Optional

from PySide6.QtCore import QEventLoop, Qt, QThread, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QProgressBar, QPushButton, QSplitter, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

import engines
from engines import fallback, memory, spending
from engines.ai_base import AiEngine, make_groups
from engines.http import CODICE_ANNULLATO, cancel_event
from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from singletons.translator import translator
from storages import recovery as recovery_module
from storages.container import Container
from utils import game_guard, mod_scan as ms, translation_update as tu
from utils.app_log import log
from utils.functions import text_to_edit, text_to_stbl
from utils.verify import verify_package
from widgets.check_all import CheckAll
from windows import spending_question

CHANGES = (tu.KNOWN, tu.NEW, tu.CHANGED)
GROUP = 60                    # righe per gruppo: dopo ognuno si mette al sicuro quello che e' arrivato


class PlanWorker(QThread):
    progress = Signal(int, int, str)
    done = Signal(list, list)

    def __init__(self, results, source, dest, own, parent=None, only=()):
        super().__init__(parent)
        self.args = results, source, dest, own
        self.only = only
        self.cancelled = False

    def run(self):
        plans, broken = [], []
        try:
            plans, broken = tu.find_plans(*self.args, memory.lookup, self.progress.emit, lambda: self.cancelled, self.only)
        except Exception as e:                 # la ricerca non deve mai far chiudere il programma
            log.error('Aggiornamento traduzioni: %s', e)
        self.done.emit(plans, broken)


class TranslateWorker(QThread):
    """Traduce i testi un gruppo alla volta: `rows` = {originale: (traduzione, da controllare)}."""
    rows = Signal(dict)
    progress = Signal(int, int)
    done = Signal(str)                         # perche' si e' fermato; '' se ha finito

    def __init__(self, texts: List[str], engine_name: str, parent=None):
        super().__init__(parent)
        self.texts, self.engine_name = texts, engine_name

    def run(self):
        why = ''
        try:
            why = self.__translate()
        except Exception as e:
            log.error('Aggiornamento traduzioni: %s', e)
            why = str(e) or e.__class__.__name__
        self.done.emit(why)

    def __translate(self) -> str:
        engine = engines.get_engine(self.engine_name)
        ai = isinstance(engine, AiEngine)
        groups = make_groups(self.texts, min(GROUP, engine.group_items), engine.group_chars) if ai \
            else [[t] for t in self.texts]
        ready = 0
        for group in groups:
            if cancel_event.is_set():
                break
            why = ''
            if ai:
                result = engine.translate_texts(group)
                fallback.translate_refused(result, engine.name)
                found = {s: (text_to_stbl(t), bool(result.warnings.get(s))) for s, t in result.translations.items()}
                if result.error and result.status_code != CODICE_ANNULLATO:
                    why = result.error
                else:
                    why = spending.stop_reason(engine) or ''
            else:
                answer = translator.translate(self.engine_name, text_to_edit(group[0]))
                found = {group[0]: (text_to_stbl(answer.text), bool(answer.warnings))} if answer.status_code == 200 else {}
                if answer.status_code not in (200, CODICE_ANNULLATO):
                    why = answer.text
            if found:
                self.rows.emit(found)
            ready += len(group)
            self.progress.emit(ready, len(self.texts))
            if why:
                return why
        return ''


class TranslationUpdateDialog(QDialog):

    saved = Signal()
    ignore_requested = Signal(list, bool)

    def __init__(self, results: List[ms.ScanResult], patterns=(), parent=None, only=()):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1000, 660)
        self.results, self.only = results, tuple(only)      # only: soltanto questi mod
        self.source, self.dest = config.value('translation', 'source'), config.value('translation', 'destination')
        self.patterns = list(patterns)
        self.plans: List[tu.ModPlan] = []
        self.broken: List[str] = []
        self.pending = tu.Pending(recovery_module.FOLDER, self.dest)
        self.searcher: Optional[PlanWorker] = None
        self.worker: Optional[TranslateWorker] = None
        self.meter = None
        self.unsaved = False
        self.filling = False

        layout = QVBoxLayout(self)
        self.lbl_intro = QLabel(self)
        self.lbl_intro.setWordWrap(True)
        layout.addWidget(self.lbl_intro)

        split = QSplitter(Qt.Orientation.Vertical, self)
        self.table = self.__table(7)
        self.check_all = CheckAll(self.table)
        self.rows = self.__table(3)
        self.rows.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.rows.setWordWrap(True)
        self.rows.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        split.addWidget(self.table)
        split.addWidget(self.rows)
        split.setSizes([330, 230])
        layout.addWidget(split, 1)

        self.lbl_status = QLabel(self)
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)
        self.progress = QProgressBar(self)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        row = QHBoxLayout()
        self.lbl_engine = QLabel(self)
        self.cb_engine = QComboBox(self)
        for name in translator.engines:
            self.cb_engine.addItem(engines.engine_label(name), name)
        self.cb_engine.setCurrentIndex(max(0, self.cb_engine.findData(config.value('api', 'engine'))))
        self.btn_translate = QPushButton(self)
        self.btn_stop = QPushButton(self)
        self.btn_save = QPushButton(self)
        self.btn_close = QPushButton(self)
        row.addWidget(self.lbl_engine)
        row.addWidget(self.cb_engine)
        row.addWidget(self.btn_translate)
        row.addWidget(self.btn_stop)
        self.btn_ignore = QPushButton(self)
        self.btn_ignore.setAutoDefault(False)
        row.addWidget(self.btn_ignore)
        row.addStretch(1)
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_close)
        layout.addLayout(row)
        for b in (self.btn_translate, self.btn_stop, self.btn_save, self.btn_close):
            b.setAutoDefault(False)

        self.table.itemSelectionChanged.connect(self.show_rows)
        self.table.itemSelectionChanged.connect(self.refresh)
        self.table.itemChanged.connect(self.__checked)
        self.rows.itemChanged.connect(self.__edited)
        self.btn_translate.clicked.connect(self.translate)
        self.btn_stop.clicked.connect(self.stop)
        self.btn_ignore.clicked.connect(self.ignore_current)
        self.btn_save.clicked.connect(self.save)
        self.btn_close.clicked.connect(self.close)
        self.retranslate()
        self.refresh()

    def __table(self, columns: int) -> QTableWidget:
        table = QTableWidget(0, columns, self)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, columns):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        return table

    @staticmethod
    def fit_columns(table: QTableWidget) -> None:
        """Larghezza giusta per righe e titoli: col foglio di stile del programma Qt non conta i titoli e li taglia."""
        header = table.horizontalHeader()
        font = header.font()
        font.setBold(True)
        metrics = QFontMetrics(font)
        for column in range(1, table.columnCount()):
            if header.sectionResizeMode(column) == QHeaderView.ResizeMode.Fixed:
                title = table.horizontalHeaderItem(column)
                title = metrics.horizontalAdvance(title.text()) + 16 if title else 0
                table.setColumnWidth(column, max(title, table.sizeHintForColumn(column) + 6))

    @staticmethod
    def t(text: str) -> str:
        return interface.text('TranslationUpdate', text)

    def retranslate(self):
        self.setWindowTitle(self.t('Update my translations'))
        self.lbl_intro.setText(self.t(
            'These are the mods you already translated that have changed. Lingo keeps the lines that are still good, takes '
            'the ones it knows from your dictionaries and translates only the new ones. Nothing is written until you press '
            'Save, and the mods themselves are never changed: only the translation files are.'))
        self.table.setHorizontalHeaderLabels([
            self.t('Mod'), self.t('Already translated'), self.t('From the dictionaries'), self.t('New'),
            self.t('Changed by the author'), self.t('Still to translate'), self.t('To check')])
        self.rows.setHorizontalHeaderLabels([self.t('Original'), self.t('Translation (double click to correct)'), self.t('What it is')])
        self.lbl_engine.setText(self.t('Translate with:'))
        self.btn_stop.setText(self.t('Stop'))
        self.btn_ignore.setText(interface.text('ScanDialog', 'Ignore this mod'))
        self.btn_save.setText(self.t('Save...'))
        self.btn_close.setText(self.t('Close'))

    # --- ricerca

    def search(self) -> None:
        if not app_state.dictionaries_storage.loaded:
            app_state.dictionaries_storage.load()
        own = tu.OwnDictionaries(app_state.dictionaries_storage, self.dest, self.patterns)
        self.lbl_status.setText(self.t('Comparing your translations with the mods...'))
        self.progress.setRange(0, 0)
        self.progress.setVisible(True)
        self.searcher = PlanWorker(self.results, self.source, self.dest, own, self, self.only)
        self.searcher.progress.connect(self.__show_progress)
        self.searcher.done.connect(self.__found)
        self.searcher.start()
        self.refresh()

    def __show_progress(self, done: int, total: int, path: str = '') -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.progress.setFormat(f'{done} / {total}' + (f'  -  {os.path.basename(path)}' if path else ''))

    def __step(self, done: int, total: int, path: str) -> None:
        """Avanzamento del salvataggio: la finestra si ridisegna, ma non accetta clic a meta' lavoro."""
        self.__show_progress(done, total, path)
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def __found(self, plans: list, broken: list) -> None:
        self.plans = sorted(plans, key=lambda p: (-len(p.open_texts), p.path.lower()))
        self.broken = broken
        worker, self.searcher = self.searcher, None
        worker.wait()
        worker.deleteLater()
        self.progress.setVisible(False)
        self.apply_rows(self.pending.found)           # gia' pagate la volta scorsa e mai salvate
        log.info('Aggiornamento traduzioni: %d mod da aggiornare, %d righe da tradurre', len(plans), len(self.open_texts()))
        self.fill()
        if self.plans:
            self.table.selectRow(0)

    # --- elenco

    def chosen(self) -> List[tu.ModPlan]:
        return [p for i, p in enumerate(self.plans)
                if self.table.item(i, 0) and self.table.item(i, 0).checkState() == Qt.CheckState.Checked]

    def open_texts(self, plans=None) -> List[str]:
        return list(dict.fromkeys(t for p in (self.plans if plans is None else plans) for t in p.open_texts))

    def __numbers(self, plan: tu.ModPlan) -> list:
        return [plan.count(tu.KEEP, tu.COPY), plan.count(tu.KNOWN), plan.count(tu.NEW), plan.count(tu.CHANGED),
                sum(1 for r in plan.rows.values() if not r.done), sum(1 for r in plan.rows.values() if r.review)]

    def fill(self) -> None:
        self.filling = True
        self.table.setRowCount(len(self.plans))
        for i, plan in enumerate(self.plans):
            name = self.table.item(i, 0)
            if name is None:
                name = QTableWidgetItem(os.path.basename(plan.path))
                name.setFlags(name.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                name.setCheckState(Qt.CheckState.Checked)
                name.setToolTip(plan.path)
                self.table.setItem(i, 0, name)
            for column, value in enumerate(self.__numbers(plan), 1):
                item = QTableWidgetItem(str(value) if value else '-')
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, column, item)
        self.fit_columns(self.table)
        self.filling = False
        self.refresh()

    def current(self) -> Optional[tu.ModPlan]:
        rows = self.table.selectionModel().selectedRows()
        return self.plans[rows[0].row()] if rows and rows[0].row() < len(self.plans) else None

    def showEvent(self, event) -> None:
        super().showEvent(event)               # solo adesso i caratteri del tema sono quelli definitivi
        self.fit_columns(self.table)
        self.fit_columns(self.rows)

    def show_rows(self) -> None:
        plan = self.current()
        found = [(k, r) for k, r in plan.rows.items() if r.kind in CHANGES] if plan else []
        found.sort(key=lambda x: (not x[1].review, x[1].done))
        self.filling = True
        self.rows.setRowCount(len(found))
        for i, (key, row) in enumerate(found):
            source = QTableWidgetItem(text_to_edit(row.source))
            source.setFlags(source.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if row.old_source:
                source.setToolTip(self.t('It was: {}').format(text_to_edit(row.old_source)))
            text = QTableWidgetItem(text_to_edit(row.text) if row.done else '')
            text.setData(Qt.ItemDataRole.UserRole, key)
            what = QTableWidgetItem(self.__what(row))
            what.setFlags(what.flags() & ~Qt.ItemFlag.ItemIsEditable)
            for column, item in enumerate((source, text, what)):
                self.rows.setItem(i, column, item)
        self.fit_columns(self.rows)
        self.filling = False

    def __what(self, row: tu.RowPlan) -> str:
        text = {tu.KNOWN: self.t('From the dictionaries'), tu.NEW: self.t('New'),
                tu.CHANGED: self.t('Changed by the author')}[row.kind]
        if row.review:
            text += ' - ' + self.t('to check')
        return text

    def ignore_current(self) -> None:
        """Il mod scelto sparisce da qui e dalle prossime ricerche. Si rimette in elenco dalla scansione o dal controllo."""
        plan = self.current()
        if plan is None:
            return
        i = self.plans.index(plan)
        self.filling = True
        del self.plans[i]
        self.table.removeRow(i)
        self.filling = False
        self.ignore_requested.emit([plan.path], True)
        self.show_rows()
        self.refresh()

    def __checked(self, _item) -> None:
        if not self.filling:
            self.refresh()

    def __edited(self, item: QTableWidgetItem) -> None:
        plan = self.current()
        if self.filling or item.column() != 1 or plan is None:
            return
        row = plan.rows[tuple(item.data(Qt.ItemDataRole.UserRole))]
        text = text_to_stbl(item.text())
        if text.strip():
            row.text, row.done, row.review = text, True, False
            self.unsaved = True
        self.fill()
        self.show_rows()

    def refresh(self) -> None:
        busy = bool(self.searcher or self.worker)
        chosen = self.chosen()
        todo = len(self.open_texts(chosen))
        ready = sum(1 for p in chosen for r in p.rows.values() if r.kind in CHANGES and r.done)
        self.btn_translate.setText(self.t('Translate the new lines ({})').format(todo))
        self.btn_translate.setEnabled(not busy and todo > 0)
        self.cb_engine.setEnabled(not busy)
        self.table.setEnabled(not self.worker)
        self.rows.setEnabled(not self.worker)
        self.btn_stop.setEnabled(busy)
        self.btn_ignore.setEnabled(not busy and self.current() is not None)
        self.btn_save.setEnabled(not busy and ready > 0)
        if busy:
            return
        if not self.plans:
            text = self.t('Your translations are up to date: there is nothing to do.')
        else:
            text = self.t('{} mods selected: {} lines ready to be saved, {} still to translate.').format(len(chosen), ready, todo)
        if self.broken:
            text += ' ' + self.t('{} files could not be read.').format(len(self.broken))
        self.lbl_status.setText(text)

    # --- traduzione

    def apply_rows(self, found: Dict[str, tuple]) -> None:
        for plan in self.plans:
            for row in plan.rows.values():
                if not row.done and row.source in found:
                    row.text, row.review = found[row.source]
                    row.done = True
                    self.unsaved = True

    def translate(self) -> None:
        texts = self.open_texts(self.chosen())
        name = self.cb_engine.currentData()
        engine = engines.get_engine(name)
        if not texts or engine is None:
            return
        config.set_value('api', 'engine', name)
        ai = isinstance(engine, AiEngine)
        groups = len(make_groups(texts, min(GROUP, engine.group_items), engine.group_chars)) if ai else 1
        agreed, first = spending_question.agree(self, engine, texts, len(engine.system_prompt()) if ai else 0, groups,
                                                fallback.usable_engine(engine.name) if ai else None)
        if not agreed:
            return
        log.info('Aggiornamento traduzioni: motore %s, %d testi nuovi', name, len(texts))
        cancel_event.clear()
        self.meter = spending.start(first)
        self.progress.setRange(0, 0)
        self.progress.setFormat('')
        self.progress.setVisible(True)
        self.lbl_status.setText(self.t('Translating...'))
        self.worker = TranslateWorker(texts, name, self)
        self.worker.rows.connect(self.__arrived)
        self.worker.progress.connect(self.__show_progress)
        self.worker.done.connect(self.__translated)
        self.worker.start()
        self.refresh()

    def __arrived(self, found: dict) -> None:
        self.pending.add(found)
        self.apply_rows(found)

    def __translated(self, why: str) -> None:
        worker, self.worker = self.worker, None
        worker.wait()
        worker.deleteLater()
        spending.finish(self.meter)
        cancel_event.clear()
        self.progress.setVisible(False)
        self.fill()
        self.show_rows()
        if self.meter.spent:
            self.lbl_status.setText(self.lbl_status.text() + ' ' + self.t('Spent: about {} $.').format(
                spending.money(self.meter.spent)))
        if why:
            log.warning('Aggiornamento traduzioni fermato: %s', why[:300])
            QMessageBox.warning(self, self.windowTitle(), self.t(
                'The translation stopped before the end. The lines already translated are kept.') + '\n\n' + why)

    def stop(self) -> None:
        if self.searcher:
            self.searcher.cancelled = True
        if self.worker:
            cancel_event.set()
        self.btn_stop.setEnabled(False)

    # --- salvataggio

    def save(self) -> None:
        chosen = [p for p in self.chosen() if any(r.kind in CHANGES and r.done for r in p.rows.values())]
        targets, resources, files = tu.gather(chosen, self.new_file)
        existing = [f for f in targets if os.path.isfile(f)]
        ready = [r for p in chosen for r in p.rows.values() if r.kind in CHANGES and r.done]
        lines = [self.t('{} lines of {} mods are about to be saved.').format(len(ready), len(chosen))]
        if existing:
            lines.append(self.t('Translation files that change (a copy of each is kept next to it): {}').format(len(existing))
                         + self.__names(existing))
        created = [f for f in targets if f not in existing]
        if created:
            lines.append(self.t('New translation files: {}').format(len(created)) + self.__names(created))
        left = len(self.open_texts(chosen))
        if left:
            lines.append(self.t('{} lines are not translated yet: they stay in the original language.').format(left))
        review = sum(1 for r in ready if r.review)
        if review:
            lines.append(self.t('{} lines are marked "to check".').format(review))
        if game_guard.game_running():
            lines.append(self.t('The Sims 4 is running: it will see the changes only after a restart.'))
        lines.append(self.t('Do you want to save?'))
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(self, self.windowTitle(), '\n\n'.join(lines), yes | no, no) != yes:
            return
        self.write(chosen, targets, resources, files)

    @staticmethod
    def __names(files: List[str]) -> str:
        return ''.join('\n  ' + os.path.basename(f) for f in files[:8]) + ('\n  ...' if len(files) > 8 else '')

    @staticmethod
    def new_file(path: str) -> str:
        return os.path.join(os.path.dirname(path), Container(path).filename + '.package')

    def write(self, chosen: List[tu.ModPlan], targets: Dict[str, dict], resources: Dict[str, dict],
              files: Dict[str, set]) -> None:
        step, steps = 0, len(targets) + len(chosen)
        self.progress.setVisible(True)
        failed: Dict[str, str] = {}
        notes: List[str] = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for target, tables in targets.items():
                self.__step(step, steps, target)
                step += 1
                try:
                    if game_guard.file_locked(target):
                        raise PermissionError(self.t('it is in use by another program (probably The Sims 4 is open)'))
                    expected = tu.write_rows(target, tables, resources[target], self.dest)
                    notes += [f'{os.path.basename(target)}: {p}' for p in verify_package(target, expected, self.dest)]
                    log.info('Traduzione aggiornata: %s', os.path.basename(target))
                except Exception as e:
                    log.error('Aggiornamento non riuscito: %s (%s)', os.path.basename(target), e)
                    failed[target] = str(e) or e.__class__.__name__
            done = [p for p in chosen if not files[p.path] & set(failed)]
            for plan in done:
                self.__step(step, steps, plan.path)
                step += 1
                name = os.path.splitext(os.path.basename(plan.path))[0]
                try:
                    app_state.dictionaries_storage.merge(name, plan.for_dictionary())
                except Exception as e:
                    log.error('Dizionario non aggiornato: %s (%s)', name, e)
                    notes.append(self.t('The dictionary "{}" could not be updated: {}').format(name, e))
        finally:
            QApplication.restoreOverrideCursor()
            self.progress.setVisible(False)
        kept = {r.source for p in self.plans if p not in done for r in p.rows.values()}
        self.pending.forget({r.source for p in done for r in p.rows.values()} - kept)
        self.unsaved = bool(failed)
        if done:
            self.saved.emit()
        if len(done) == 0 and not failed:
            return
        text = self.t('Done: {} mods updated.').format(len(done))
        if failed:
            text += '\n\n' + self.t('These files could not be saved and are as they were before:') + ''.join(
                f'\n  {os.path.basename(f)}: {why}' for f, why in failed.items())
        if notes:
            text += '\n\n' + self.t('To check:') + ''.join('\n  ' + n for n in notes[:10])
        (QMessageBox.warning if failed or notes else QMessageBox.information)(self, self.windowTitle(), text)
        self.forget_saved(done)

    def forget_saved(self, done: List[tu.ModPlan]) -> None:
        """Toglie dall'elenco i mod salvati; restano quelli non scelti o non riusciti."""
        checked = {id(p) for p in self.chosen()}
        self.plans = [p for p in self.plans if p not in done]
        self.table.setRowCount(0)
        self.fill()
        self.filling = True
        for i, plan in enumerate(self.plans):
            if id(plan) not in checked:
                self.table.item(i, 0).setCheckState(Qt.CheckState.Unchecked)
        self.filling = False
        self.show_rows()
        self.refresh()

    # --- chiusura

    def reject(self) -> None:
        self.close()

    def closeEvent(self, event) -> None:
        if self.unsaved and not self.worker:
            yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
            if QMessageBox.question(self, self.windowTitle(), self.t(
                    'You have translated lines that are not saved in the files yet. Lingo keeps the automatic translations '
                    'for the next time, but not the corrections you typed.\n\nClose anyway?'), yes | no, no) != yes:
                event.ignore()
                return
        for thread in (self.searcher, self.worker):
            if thread:
                self.stop()
                thread.wait(60000)
        QApplication.processEvents()          # le ultime righe arrivate si mettono al sicuro
        event.accept()
        self.done(QDialog.DialogCode.Rejected)
