# -*- coding: utf-8 -*-
"""Finestra "Controllo della cartella Mods": traduzioni doppie o vecchie. Mostra un rapporto; sposta solo cio' che si sceglie."""

import os
import time
from typing import List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMenu,
                               QMessageBox, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from utils import game_guard, mod_scan as ms, mods_check as mc, translation_update as tu
from utils.app_log import log
from utils.safe_write import replacing
from widgets.check_all import CheckAll

ORDER = {mc.DOUBLE: 0, mc.ORPHAN: 1, mc.OVERLAP: 2, mc.BEHIND: 3}


MENU = 25                                      # file nel menu di "Apri e traduci"


class CheckWorker(QThread):
    progress = Signal(int, int, str)
    done = Signal(list, list)

    def __init__(self, results, source, dest, patterns, own=None, parent=None):
        super().__init__(parent)
        self.args = results, source, dest, patterns
        self.own = own
        self.cancelled = False

    def run(self):
        found, broken = [], []
        try:
            found, broken = mc.check(*self.args, self.progress.emit, lambda: self.cancelled, self.own)
        except Exception as e:                 # il controllo non deve mai far chiudere il programma
            log.error('Controllo cartella: %s', e)
        self.done.emit(found, broken)


class ModsCheckDialog(QDialog):
    """Non blocca il resto del programma: si apre un mod, si traduce e si torna qui."""

    open_requested = Signal(list, str)     # mod da aprire nella finestra principale, file con la loro traduzione
    update_requested = Signal(list)        # mod da aggiornare con "Aggiorna le mie traduzioni"
    ignore_requested = Signal(list, bool)  # mod da non segnalare piu' (o da rimettere in elenco)
    files_moved = Signal()                 # l'elenco della scansione va rifatto

    def __init__(self, results: List[ms.ScanResult], folder: str, patterns=(), parent=None):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint)
        self.setWindowIcon(QApplication.windowIcon())
        self.resize(1000, 600)
        self.results, self.folder, self.patterns = results, folder, list(patterns)
        self.findings: List[mc.Finding] = []
        self.broken: List[str] = []
        self.worker: Optional[CheckWorker] = None
        self.again = False                     # l'elenco e' cambiato durante un controllo: va rifatto

        layout = QVBoxLayout(self)
        self.lbl_intro = QLabel(self)
        self.lbl_intro.setWordWrap(True)
        layout.addWidget(self.lbl_intro)
        self.table = QTableWidget(0, 4, self)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.resizeSection(0, 330)
        self.check_all = CheckAll(self.table)
        layout.addWidget(self.table, 1)
        self.progress = QProgressBar(self)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.lbl_status = QLabel(self)
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        work = QHBoxLayout()
        self.btn_open = QPushButton(self)
        self.btn_update = QPushButton(self)
        self.btn_ignore = QPushButton(self)
        self.btn_ignored = QPushButton(self)
        for b in (self.btn_open, self.btn_update, self.btn_ignore, self.btn_ignored):
            b.setAutoDefault(False)
            work.addWidget(b)
        work.insertStretch(3, 1)
        layout.addLayout(work)
        row = QHBoxLayout()
        self.btn_move = QPushButton(self)
        self.btn_back = QPushButton(self)
        self.btn_reveal = QPushButton(self)
        self.btn_report = QPushButton(self)
        self.btn_close = QPushButton(self)
        for b in (self.btn_move, self.btn_back, self.btn_reveal, self.btn_report):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.btn_close)
        for b in (self.btn_move, self.btn_back, self.btn_reveal, self.btn_report, self.btn_close):
            b.setAutoDefault(False)
        layout.addLayout(row)

        self.table.itemChanged.connect(lambda _i: self.refresh())
        self.table.itemSelectionChanged.connect(self.refresh)
        self.table.cellDoubleClicked.connect(self.__double_clicked)
        self.btn_open.clicked.connect(self.open_selected)
        self.btn_update.clicked.connect(self.update_chosen)
        self.btn_ignore.clicked.connect(self.ignore_selected)
        self.btn_ignored.clicked.connect(self.bring_back)
        self.btn_move.clicked.connect(self.move_checked)
        self.btn_back.clicked.connect(self.put_back)
        self.btn_reveal.clicked.connect(self.reveal)
        self.btn_report.clicked.connect(self.save_report)
        self.btn_close.clicked.connect(self.close)
        self.retranslate()
        self.refresh()

    @staticmethod
    def t(text: str) -> str:
        return interface.text('ModsCheck', text)

    def retranslate(self):
        self.setWindowTitle(self.t('Check of the Mods folder'))
        self.lbl_intro.setText(self.t(
            'If a part of the game is still in the original language, the cause is often a double or old translation file. '
            'Here are the ones Lingo found. This check changes nothing: if you want, tick the files you do not need and move '
            'them to a copy folder outside Mods. Nothing is ever deleted.'))
        self.table.setHorizontalHeaderLabels([self.t('Translation file'), self.t('What it is'), self.t('Explanation'), self.t('Date')])
        self.btn_open.setText(self.t('Open and translate'))
        self.btn_update.setText(interface.text('ScanDialog', 'Update my translations...'))
        self.btn_ignore.setText(interface.text('ScanDialog', 'Ignore this mod'))
        self.btn_ignored.setToolTip(self.t('Choose a mod to see it in the list again.'))
        self.btn_move.setText(self.t('Move the ticked files...'))
        self.btn_back.setText(self.t('Put back the last move...'))
        self.btn_reveal.setText(self.t('Go to the file'))
        self.btn_report.setText(self.t('Save the report...'))
        self.btn_close.setText(self.t('Close'))

    def kind_text(self, kind: str) -> str:
        return {mc.DOUBLE: self.t('Double'), mc.OVERLAP: self.t('Partly double'), mc.ORPHAN: self.t('Mod not found'),
                mc.BEHIND: self.t('To update')}[kind]

    def explain(self, f: mc.Finding) -> str:
        names = ', '.join(os.path.basename(p) for p in f.others[:3]) + (' ...' if len(f.others) > 3 else '')
        if f.kind == mc.DOUBLE:
            text = self.t('All its lines are also in a newer file: {}.').format(names)
            if f.different:
                text += ' ' + self.t('{} lines have a different text: the game uses only one of the two files, and it could be '
                                     'the old one.').format(f.different)
            text += ' ' + self.t('You can move it.')
        elif f.kind == mc.OVERLAP:
            text = self.t('{} lines are also in: {}. {} have a different text. The game uses only one of the two files: '
                          'look at them before moving anything.').format(f.rows, names, f.different)
        elif f.kind == mc.ORPHAN:
            text = self.t('No mod in this folder contains these {} lines: the mod was probably removed or replaced by a '
                          'version made differently. If you no longer use it, you can move the file.').format(f.rows)
        else:
            parts = []
            if f.missing:
                parts.append(self.t('{} lines are missing').format(f.missing))
            if f.english:
                parts.append(self.t('{} are still in the original language').format(f.english))
            if f.obsolete:
                parts.append(self.t('{} are no longer used by the mod').format(f.obsolete))
            text = self.t('Compared with the mod: {}.').format(', '.join(parts))
            text += ' ' + self.t('Do not move it: open the mod, or use "Update my translations".')
        if not f.movable:
            text += ' ' + self.t('This file also contains the mod itself, so it cannot be moved from here.')
        return text

    # --- controllo

    def set_results(self, results: list, folder: str, patterns, check: bool = True) -> None:
        """Elenco nuovo dalla scansione (per esempio dopo un salvataggio)."""
        self.results, self.folder, self.patterns = results, folder, list(patterns)
        if check:
            self.start()

    def start(self) -> None:
        if self.worker:
            self.again = self.worker.cancelled = True
            return
        if not app_state.dictionaries_storage.loaded:
            app_state.dictionaries_storage.load()
        dest = config.value('translation', 'destination')
        self.progress.setRange(0, 0)
        self.progress.setVisible(True)
        self.lbl_status.setText(self.t('Checking...'))
        self.worker = CheckWorker(self.results, config.value('translation', 'source'),
                                  dest, self.patterns,
                                  tu.OwnDictionaries(app_state.dictionaries_storage, dest, self.patterns), self)
        self.worker.progress.connect(self.__show_progress)
        self.worker.done.connect(self.__finished)
        self.worker.start()
        self.refresh()

    def __show_progress(self, done: int, total: int, path: str) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.progress.setFormat(f'{done} / {total}  -  {os.path.basename(path)}')

    def __finished(self, findings: list, broken: list) -> None:
        worker, self.worker = self.worker, None
        cancelled = worker.cancelled
        worker.wait()
        worker.deleteLater()
        self.progress.setVisible(False)
        if self.again:
            self.again = False
            self.start()
            return
        if cancelled:
            return
        self.findings = sorted(findings, key=lambda f: (ORDER[f.kind], f.path.lower()))
        self.broken = broken
        log.info('Controllo cartella: %s', ', '.join(f'{k}={sum(f.kind == k for f in findings)}' for k in ORDER))
        self.fill()

    def fill(self) -> None:
        shown = {self.table.item(i, 0).toolTip() for i in self.selected_rows() if self.table.item(i, 0)}
        ticked = {self.table.item(i, 0).toolTip() for i in range(self.table.rowCount())
                  if self.table.item(i, 0).checkState() == Qt.CheckState.Checked}
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.findings))
        for i, f in enumerate(self.findings):
            name = QTableWidgetItem(self.relative(f.path))
            name.setToolTip(f.path)
            if f.movable:
                name.setFlags(name.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                name.setCheckState(Qt.CheckState.Checked if f.path in ticked else Qt.CheckState.Unchecked)   # sceglie l'utente
            date = time.strftime('%d/%m/%Y', time.localtime(mc.modified(f.path)))
            for column, item in enumerate((name, QTableWidgetItem(self.kind_text(f.kind)),
                                           QTableWidgetItem(self.explain(f)), QTableWidgetItem(date))):
                item.setTextAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
                self.table.setItem(i, column, item)
        self.table.blockSignals(False)
        self.table.resizeRowsToContents()
        again = next((i for i, f in enumerate(self.findings) if f.path in shown), None)
        if again is None:
            self.table.clearSelection()
        else:
            self.table.selectRow(again)                                # dopo un salvataggio si resta sulla stessa riga
        self.show_summary()
        self.refresh()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.table.resizeRowsToContents()

    def relative(self, path: str) -> str:
        try:
            return os.path.relpath(path, self.folder)
        except ValueError:
            return path

    def summary(self) -> str:
        if not self.findings:
            text = self.t('No double or old translation found.')
        else:
            count = lambda k: sum(f.kind == k for f in self.findings)
            text = self.t('Double: {}. Mod not found: {}. Partly double: {}. To update: {}.').format(
                *(count(k) for k in (mc.DOUBLE, mc.ORPHAN, mc.OVERLAP, mc.BEHIND)))
        if self.broken:
            text += ' ' + self.t('{} files are empty or cannot be read (they are listed in the report).').format(len(self.broken))
        return text

    def show_summary(self) -> None:
        self.lbl_status.setText(self.summary())

    def checked(self) -> List[mc.Finding]:
        return [f for i, f in enumerate(self.findings) if f.movable and self.table.item(i, 0)
                and self.table.item(i, 0).checkState() == Qt.CheckState.Checked]

    def refresh(self) -> None:
        busy = self.worker is not None
        self.btn_move.setEnabled(not busy and bool(self.checked()))
        self.btn_back.setEnabled(not busy and bool(mc.last_move(self.folder)))
        rows = self.selected_rows()
        self.btn_reveal.setEnabled(bool(rows))
        self.btn_open.setEnabled(not busy and len(rows) == 1 and bool(self.files_to_open()))
        self.btn_update.setEnabled(not busy and bool(self.mods_to_update()))
        self.btn_ignore.setEnabled(self.btn_open.isEnabled() and self.findings[rows[0]].kind == mc.BEHIND)
        ignored = self.ignored()
        self.btn_ignored.setText(self.t('Ignored mods ({})...').format(len(ignored)))
        self.btn_ignored.setVisible(bool(ignored))
        self.btn_ignored.setEnabled(not busy)
        self.btn_report.setEnabled(not busy and bool(self.findings or self.broken))

    def selected_rows(self) -> List[int]:
        return sorted(i.row() for i in self.table.selectionModel().selectedRows())

    # --- lavorare sui mod senza chiudere la finestra

    def files_to_open(self) -> List[str]:
        """Per una traduzione rimasta indietro i mod con righe da fare; negli altri casi i file da guardare."""
        rows = [i for i in self.selected_rows() if i < len(self.findings)]
        if not rows:
            return []
        f = self.findings[rows[0]]
        return list(f.others) if f.kind == mc.BEHIND else [f.path, *f.others]

    def open_selected(self) -> None:
        paths = self.which(self.files_to_open())
        if paths:
            log.info('Apertura dal controllo della cartella: %d file', len(paths))
            f = self.findings[self.selected_rows()[0]]
            self.open_requested.emit(list(paths), f.path if f.kind == mc.BEHIND else '')

    def which(self, paths: List[str], ask: bool = False) -> List[str]:
        """Una traduzione unita vale per piu' mod: quale? Con un solo mod non si chiede, se non con `ask`."""
        if len(paths) < 2 and not ask:
            return paths
        menu = QMenu(self)
        for path in paths[:MENU]:
            menu.addAction(os.path.basename(path).replace('&', '&&')).setData([path])
        if 1 < len(paths) <= MENU:
            menu.addSeparator()
            menu.addAction(self.t('All {} files').format(len(paths))).setData(paths)
        picked = self.pick(menu)
        paths = list(picked.data()) if picked else []
        menu.deleteLater()
        return paths

    def ignored(self) -> List[str]:
        return [r.path for r in self.results if r.note == ms.IGNORED]

    def ignore_selected(self) -> None:
        paths = self.which(self.files_to_open())
        if paths:
            self.ignore_requested.emit(paths, True)

    def bring_back(self) -> None:
        paths = self.which(self.ignored(), ask=True)
        if paths:
            self.ignore_requested.emit(paths, False)

    def pick(self, menu: QMenu):
        return menu.exec(QCursor.pos())

    def __double_clicked(self, _row: int, _column: int) -> None:
        if self.btn_open.isEnabled():
            self.open_selected()

    def mods_to_update(self) -> List[str]:
        """I mod delle righe "Da aggiornare" spuntate; se nessuna e' spuntata, di quelle selezionate; se no, di tutte."""
        behind = [f for f in self.findings if f.kind == mc.BEHIND]
        ticked = [f for f in self.checked() if f.kind == mc.BEHIND]
        chosen = [self.findings[i] for i in self.selected_rows() if i < len(self.findings) and self.findings[i].kind == mc.BEHIND]
        return list(dict.fromkeys(p for f in ticked or chosen or behind for p in f.others))

    def update_chosen(self) -> None:
        mods = self.mods_to_update()
        if mods:
            self.update_requested.emit(mods)

    # --- su scelta dell'utente

    def __game_closed(self) -> bool:
        if not game_guard.game_running():
            return True
        QMessageBox.information(self, self.windowTitle(), self.t('The Sims 4 is running: close it first, then try again.'))
        return False

    def move_checked(self) -> None:
        chosen = self.checked()
        if not chosen or not self.__game_closed():
            return
        names = ''.join('\n  ' + self.relative(f.path) for f in chosen[:12]) + ('\n  ...' if len(chosen) > 12 else '')
        needed = sum(f.kind in (mc.BEHIND, mc.OVERLAP) for f in chosen)      # facile spuntarli con la casella "tutti"
        useful = '\n\n' + self.t('Careful: {} of these are still in use. Without them those texts go back to the original '
                                 'language.').format(needed) if needed else ''
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(self, self.windowTitle(), self.t(
                'These {} files are moved out of Mods:').format(len(chosen)) + names + '\n\n' + self.t(
                'They go to this folder, and you can put them back whenever you want:') + '\n' + mc.copies_folder(self.folder)
                + useful + '\n\n' + self.t('Do you want to move them?'), yes | no, no) != yes:
            return
        try:
            where, moved, failed = mc.move_away([f.path for f in chosen], self.folder)
        except OSError as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return
        log.info('Controllo cartella: %d file spostati, %d non riusciti', len(moved), len(failed))
        gone = {os.path.normcase(p) for p in moved}
        text = self.t('{} files moved to:').format(len(moved)) + '\n' + where
        if failed:
            text += '\n\n' + self.t('These could not be moved:') + ''.join(f'\n  {self.relative(p)}: {why}' for p, why in failed)
        self.__changed([r for r in self.results if os.path.normcase(os.path.abspath(r.path)) not in gone], text, bool(failed))

    def put_back(self) -> None:
        where = mc.last_move(self.folder)
        if not where or not self.__game_closed():
            return
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(self, self.windowTitle(), self.t(
                'Do you want to put the files of this folder back where they were?') + '\n\n' + where, yes | no, no) != yes:
            return
        back, failed = mc.put_back(where, self.folder)
        log.info('Controllo cartella: %d file rimessi a posto, %d no', len(back), len(failed))
        text = self.t('{} files put back in their place.').format(len(back))
        if failed:
            text += '\n\n' + self.t('These stay in the copy folder, because there is another file in their place or they '
                                    'cannot be written:') + ''.join('\n  ' + self.relative(p) for p, _why in failed)
        known = {os.path.normcase(r.path) for r in self.results}
        self.__changed(self.results + [ms.ScanResult(p, ms.TRANSLATION_FILE) for p in back
                                       if os.path.normcase(p) not in known], text, bool(failed))

    def __changed(self, results: list, text: str, problems: bool) -> None:
        self.files_moved.emit()
        self.results = results
        (QMessageBox.warning if problems else QMessageBox.information)(self, self.windowTitle(), text)
        self.start()                           # senza i file spostati il quadro cambia: si ricontrolla

    def reveal(self) -> None:
        from windows.scan_dialog import reveal_in_explorer
        rows = self.table.selectionModel().selectedRows()
        if rows:
            try:
                reveal_in_explorer(self.findings[rows[0].row()].path)
            except OSError as e:
                QMessageBox.warning(self, self.windowTitle(), str(e))

    def report(self) -> str:
        lines = [self.windowTitle(), self.folder, time.strftime('%d/%m/%Y %H:%M'), '', self.summary(), '']
        for f in self.findings:
            lines += [f'[{self.kind_text(f.kind)}] {self.relative(f.path)}', '    ' + self.explain(f), '']
        if self.broken:
            lines.append(self.t('Files that are empty or cannot be read:'))
        for path in self.broken:
            lines.append(self.relative(path))
        return '\n'.join(lines)

    def save_report(self) -> None:
        name = os.path.join(os.path.expanduser('~'), 'Documents', self.t('Mods folder report') + '.txt')
        path, _ = QFileDialog.getSaveFileName(self, self.btn_report.text(), name, 'TXT (*.txt)')
        if not path:
            return
        try:
            with replacing(path) as tmp, open(tmp, 'w', encoding='utf-8-sig') as fp:
                fp.write(self.report())
        except OSError as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))

    def reject(self) -> None:
        self.close()

    def closeEvent(self, event) -> None:
        if self.worker:
            self.again = False
            self.worker.cancelled = True
            self.worker.wait(60000)
        event.accept()
        self.done(QDialog.DialogCode.Rejected)
