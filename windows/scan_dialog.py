# -*- coding: utf-8 -*-

"""Finestra "Scansiona cartella mod": elenca i file .package con testi da tradurre, aggiornare o completare."""

import os
import subprocess
import sys
import time
from typing import List, Optional

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QApplication, QAbstractItemView, QInputDialog, QMenu, QMessageBox, QSizePolicy, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from singletons.config import config
from singletons.interface import interface
from utils import mod_scan as ms
from utils import script_scan
from utils.app_log import log
from utils import winpaths
from windows.mods_check_dialog import ModsCheckDialog

CACHE_FILE = './prefs/scan_cache.json'
MARKS_FILE = './prefs/scan_marks.json'
LAST_FILE = './prefs/scan_last.json'

STATUS_ORDER = {ms.OUTDATED: 0, ms.INCOMPLETE: 1, ms.NOT_TRANSLATED: 2, ms.ERROR: 3, ms.COMPLETE: 4,
                ms.MARKED: 5, ms.TRANSLATION_FILE: 5, ms.NO_TEXT: 6}

# Riga verde per i file di traduzione (leggibile sia con tema chiaro che scuro: colori scelti insieme)
GREEN_BACK = QColor(38, 96, 54)
GREEN_TEXT = QColor(235, 250, 238)


def _is_script(path: str) -> bool:
    return path.lower().endswith('.ts4script')


def _packages(results) -> list:
    """Il controllo della cartella e l'aggiornamento delle traduzioni lavorano solo sui .package."""
    return [r for r in results if not _is_script(r.path)]


def explorer_command(path: str) -> str:
    """Comando per Esplora file: come stringa unica, perché con spazi nel percorso (\"Electronic Arts\") la lista
    di argomenti veniva quotata male e Esplora apriva la cartella Documenti."""
    return f'"{winpaths.explorer()}" /select,"{path}"'


def reveal_in_explorer(path: str) -> None:
    """Apre la cartella del file e lo seleziona (Esplora risorse di Windows)."""
    path = os.path.normpath(path)
    if sys.platform == 'win32':
        subprocess.Popen(explorer_command(path))
    else:
        folder = os.path.dirname(path)
        subprocess.Popen(['xdg-open', folder])


def status_text(status: str) -> str:
    return {
        ms.NOT_TRANSLATED: interface.text('ScanDialog', 'Not translated'),
        ms.INCOMPLETE: interface.text('ScanDialog', 'Incomplete'),
        ms.OUTDATED: interface.text('ScanDialog', 'To update'),
        ms.COMPLETE: interface.text('ScanDialog', 'Complete'),
        ms.TRANSLATION_FILE: interface.text('ScanDialog', 'Translated'),
        ms.MARKED: interface.text('ScanDialog', 'Marked as translated'),
        ms.NO_TEXT: interface.text('ScanDialog', 'No text'),
        ms.ERROR: interface.text('ScanDialog', 'Unreadable'),
    }.get(status, status)


class _NumItem(QTableWidgetItem):
    """Cella numerica: si ordina come numero, non come testo."""

    def __init__(self, value: int, text: Optional[str] = None):
        super().__init__(text if text is not None else str(value))
        self.setData(Qt.ItemDataRole.UserRole, value)
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, other):
        return self.data(Qt.ItemDataRole.UserRole) < other.data(Qt.ItemDataRole.UserRole)


class ScanWorker(QThread):
    progress = Signal(int, int, str)
    done = Signal(list, bool)       # risultati, annullata

    def __init__(self, folder: str, source: str, dest: str, subfolders: bool, patterns=(), marks=None, parent=None):
        super().__init__(parent)
        self.marks = marks
        self.folder, self.source, self.dest, self.subfolders = folder, source, dest, subfolders
        self.patterns = list(patterns)
        self.__cancel = False

    def cancel(self) -> None:
        self.__cancel = True

    def run(self) -> None:
        results: List[ms.ScanResult] = []
        try:
            results = ms.scan_folder(self.folder, self.source, self.dest, self.subfolders, ms.ScanCache(CACHE_FILE),
                                     patterns=self.patterns, marks=self.marks,
                                     progress=lambda i, n, f: self.progress.emit(i, n, f),
                                     cancelled=lambda: self.__cancel)
        except Exception:     # la scansione non deve mai far chiudere il programma
            pass
        self.done.emit(results, self.__cancel)


class ScanDialog(QDialog):

    open_requested = Signal(list)      # elenco dei percorsi da aprire
    update_requested = Signal(list, list, list)   # risultati della scansione, modelli dei nomi, solo questi mod (vuoto = tutti)
    open_in_front = Signal(list, str)  # dal controllo della cartella: mod da aprire, file con la loro traduzione
    scan_progress = Signal(int, int, str)
    scan_finished = Signal(bool)       # annullata

    def __init__(self, parent=None):
        super().__init__(parent)
        # Finestra indipendente: si può ridurre a icona e ingrandire, e se si clicca la finestra principale va dietro
        # (con la finestra principale come "genitore" restava sempre sopra)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinimizeButtonHint
                            | Qt.WindowType.WindowMaximizeButtonHint)
        self.setWindowIcon(QApplication.windowIcon())
        self.resize(980, 600)
        self.__worker: Optional[ScanWorker] = None
        QApplication.instance().aboutToQuit.connect(self.finish_scan)
        self.__results: List[ms.ScanResult] = []
        self.__complete = False            # l'elenco copre tutta la cartella (scansione non fermata, con le sottocartelle)
        self.__whole = False
        self.__scanned = ''                # la cartella dell'elenco: il campo si puo' cambiare dopo
        self.check_window: Optional[ModsCheckDialog] = None
        self.__check_after = True
        self.marks = ms.ScanMarks(MARKS_FILE)

        layout = QVBoxLayout(self)

        self.lbl_intro = QLabel(self)
        self.lbl_intro.setWordWrap(True)
        layout.addWidget(self.lbl_intro)

        row = QHBoxLayout()
        self.lbl_folder = QLabel(self)
        self.txt_folder = QLineEdit(self)
        self.btn_browse = QPushButton(self)
        self.btn_browse.setAutoDefault(False)
        row.addWidget(self.lbl_folder)
        row.addWidget(self.txt_folder, 1)
        row.addWidget(self.btn_browse)
        layout.addLayout(row)

        row = QHBoxLayout()
        self.cb_subfolders = QCheckBox(self)
        self.cb_show_complete = QCheckBox(self)
        self.cb_show_translations = QCheckBox(self)
        self.lbl_min = QLabel(self)
        self.spin_min = QSpinBox(self)
        self.spin_min.setRange(1, 100000)
        self.spin_min.setValue(1)
        self.btn_scan = QPushButton(self)
        self.btn_scan.setAutoDefault(False)
        self.btn_stop = QPushButton(self)
        self.btn_stop.setAutoDefault(False)
        self.btn_stop.setEnabled(False)
        row.addWidget(self.cb_subfolders)
        row.addWidget(self.cb_show_complete)
        row.addWidget(self.cb_show_translations)
        row.addStretch()
        row.addWidget(self.btn_scan)
        row.addWidget(self.btn_stop)
        layout.addLayout(row)

        row = QHBoxLayout()
        row.addWidget(self.lbl_min)
        row.addWidget(self.spin_min)
        row.addStretch()
        layout.addLayout(row)

        row = QHBoxLayout()
        self.lbl_search = QLabel(self)
        self.txt_search = QLineEdit(self)
        self.txt_search.setClearButtonEnabled(True)
        row.addWidget(self.lbl_search)
        row.addWidget(self.txt_search, 1)
        layout.addLayout(row)

        row = QHBoxLayout()
        self.lbl_patterns = QLabel(self)
        self.txt_patterns = QLineEdit(self)
        row.addWidget(self.lbl_patterns)
        row.addWidget(self.txt_patterns, 1)
        layout.addLayout(row)

        self.progress = QProgressBar(self)
        self.progress.setTextVisible(True)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.table = QTableWidget(0, 6, self)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 6):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)    # allargabili a mano
        header.setMinimumSectionSize(40)
        header.setStretchLastSection(False)
        layout.addWidget(self.table, 1)

        row = QHBoxLayout()
        self.lbl_summary = QLabel(self)
        self.btn_update = QPushButton(self)
        self.btn_update.setAutoDefault(False)
        self.btn_check = QPushButton(self)
        self.btn_check.setAutoDefault(False)
        row.addWidget(self.lbl_summary, 1)
        row.addWidget(self.btn_update)
        row.addWidget(self.btn_check)
        layout.addLayout(row)

        row = QHBoxLayout()
        self.btn_mark = QPushButton(self)
        self.btn_mark.setAutoDefault(False)
        self.btn_mark.setEnabled(False)
        self.btn_ignore = QPushButton(self)
        self.btn_ignore.setAutoDefault(False)
        self.btn_ignore.setEnabled(False)
        self.btn_unmark = QPushButton(self)
        self.btn_unmark.setAutoDefault(False)
        self.btn_unmark.setEnabled(False)
        self.btn_reveal = QPushButton(self)
        self.btn_reveal.setAutoDefault(False)
        self.btn_reveal.setEnabled(False)
        self.btn_rename = QPushButton(self)
        self.btn_rename.setAutoDefault(False)
        self.btn_rename.setEnabled(False)
        self.btn_open = QPushButton(self)
        self.btn_open.setAutoDefault(False)
        self.btn_open.setEnabled(False)
        self.btn_close = QPushButton(self)
        self.btn_close.setAutoDefault(False)
        row.addWidget(self.btn_mark)
        row.addWidget(self.btn_ignore)
        row.addWidget(self.btn_unmark)
        row.addWidget(self.btn_reveal)
        row.addWidget(self.btn_rename)
        row.addStretch()
        row.addWidget(self.btn_open)
        row.addWidget(self.btn_close)
        layout.addLayout(row)

        self.btn_browse.clicked.connect(self.browse)
        self.btn_scan.clicked.connect(self.start_scan)
        self.btn_stop.clicked.connect(self.stop_scan)
        self.btn_open.clicked.connect(self.open_selected)
        self.btn_update.clicked.connect(self.request_update)
        self.btn_check.clicked.connect(self.check_folder)
        self.btn_close.clicked.connect(self.close)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(150)      # aspetta una breve pausa nella digitazione: con migliaia di righe non si ridisegna a ogni lettera
        self.search_timer.timeout.connect(self.refresh_view)
        self.txt_search.textChanged.connect(lambda _: self.search_timer.start())
        self.cb_show_complete.toggled.connect(lambda _: self.refresh_view())
        self.cb_show_translations.toggled.connect(lambda _: self.refresh_view())
        self.spin_min.valueChanged.connect(lambda _: self.refresh_view())
        self.btn_mark.clicked.connect(self.mark_selected)
        self.btn_ignore.clicked.connect(self.ignore_selected)
        self.btn_unmark.clicked.connect(self.unmark_selected)
        self.btn_reveal.clicked.connect(self.reveal_selected)
        self.btn_rename.clicked.connect(self.rename_selected)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.itemDoubleClicked.connect(lambda _item: self.open_selected())
        self.table.customContextMenuRequested.connect(self.show_menu)

        self.retranslate()
        self.update_buttons()

    def retranslate(self) -> None:
        self.setWindowTitle(interface.text('ScanDialog', 'Scan the mods folder'))
        self.lbl_intro.setText(interface.text(
            'ScanDialog',
            'Looks at every .package and .ts4script file in the folder and shows which ones have text to '
            'translate, finish or update. Nothing is changed in your files. "Already translated" is an estimate: '
            'a phrase that is written the same in both languages counts as not translated.'))
        self.lbl_folder.setText(interface.text('ScanDialog', 'Mods folder:'))
        self.btn_browse.setText(interface.text('ScanDialog', 'Browse...'))
        self.cb_subfolders.setText(interface.text('ScanDialog', 'Include subfolders'))
        self.cb_show_complete.setText(interface.text('ScanDialog', 'Also show completed files'))
        self.cb_show_translations.setText(interface.text('ScanDialog', 'Also show translated files (green)'))
        self.lbl_search.setText(interface.text('ScanDialog', 'Search in the list:'))
        self.txt_search.setPlaceholderText(interface.text('ScanDialog', 'Type one or more words: the list narrows as you type'))
        self.lbl_patterns.setText(interface.text('ScanDialog', 'Other name parts to treat as translation files (comma separated):'))
        self.txt_patterns.setToolTip(interface.text('ScanDialog', 'Files whose name contains the destination language (for example _ITA_IT) are always treated as translation files.'))
        self.lbl_min.setText(interface.text('ScanDialog', 'Only files with at least this many lines to do:'))
        self.btn_scan.setText(interface.text('ScanDialog', 'Scan'))
        self.btn_stop.setText(interface.text('ScanDialog', 'Stop'))
        self.btn_open.setText(interface.text('ScanDialog', 'Open selected files'))
        self.btn_mark.setText(interface.text('ScanDialog', 'Mark as translated'))
        self.btn_mark.setToolTip(interface.text('ScanDialog', 'The selected files are left out of the scans until they change.'))
        self.btn_unmark.setText(interface.text('ScanDialog', 'Remove the mark'))
        self.btn_ignore.setText(interface.text('ScanDialog', 'Ignore this mod'))
        self.btn_ignore.setToolTip(interface.text(
            'ScanDialog', 'It no longer appears in the lists, not even when it changes. To bring it back: tick "{}", select '
            'it and press "{}".').format(self.cb_show_translations.text(), self.btn_unmark.text()))
        self.btn_reveal.setText(interface.text('ScanDialog', 'Go to the file'))
        self.btn_reveal.setToolTip(interface.text('ScanDialog', 'Opens the folder that contains the file.'))
        self.btn_rename.setText(interface.text('ScanDialog', 'Rename...'))
        self.btn_update.setText(interface.text('ScanDialog', 'Update my translations...'))
        needs = f"\n({interface.text('ScanDialog', 'Include subfolders')})"          # servono tutte: se no sono spenti
        self.btn_update.setToolTip(interface.text('ScanDialog', 'Finds the mods you translated that have changed and translates only the new lines.') + needs)
        self.btn_check.setText(interface.text('ScanDialog', 'Check the Mods folder...'))
        self.btn_check.setToolTip(interface.text('ScanDialog', 'Looks for double or old translation files. It changes nothing.') + needs)
        self.fix_button_widths()
        self.btn_close.setText(interface.text('ScanDialog', 'Close'))
        self.table.setHorizontalHeaderLabels([
            interface.text('ScanDialog', 'File'), interface.text('ScanDialog', 'Status'),
            interface.text('ScanDialog', 'Strings'), interface.text('ScanDialog', 'Translated'),
            interface.text('ScanDialog', 'To do'), interface.text('ScanDialog', 'Done %')])
        self.fit_columns()

    # --- uso ---

    def start_background_scan(self) -> bool:
        """Scansione senza aprire la finestra (schermata di avvio). False se non c'e' una cartella da leggere."""
        self.read_settings()
        if not os.path.isdir(self.txt_folder.text().strip()):
            return False
        self.start_scan()
        return True

    def read_settings(self) -> None:
        self.txt_folder.setText(config.value('scan', 'folder') or ms.default_mods_folder())
        self.cb_subfolders.setChecked(bool(config.value('scan', 'subfolders')))
        self.txt_patterns.setText(config.value('scan', 'ignore_patterns') or '')

    def show_dialog(self) -> None:
        if not (self.__worker and self.__worker.isRunning()):     # non cambiare i campi a scansione in corso
            self.read_settings()
        self.show()
        self.load_previous_list()
        self.raise_()
        self.activateWindow()

    def load_previous_list(self) -> None:
        """Alla prima apertura mostra subito l'elenco dell'ultima scansione e lo aggiorna in sottofondo: i file non
        cambiati vengono dalla memoria, quelli nuovi o con data/dimensione diverse vengono riletti, quelli spariti tolti."""
        if self.__results or (self.__worker and self.__worker.isRunning()):
            return
        folder = self.txt_folder.text().strip()
        results, when = ms.load_last_list(LAST_FILE, folder, self.cb_subfolders.isChecked())
        if not results:
            return
        self.__results = results
        self.fill_table()
        stamp = time.strftime('%d/%m/%Y %H:%M', time.localtime(when))
        self.update_summary(False)
        self.lbl_summary.setText(interface.text('ScanDialog', 'List from the last scan ({}): checking for changes...').format(stamp)
                                 + ' ' + self.lbl_summary.text())
        log.info('Elenco precedente caricato (%d file, del %s): controllo le modifiche', len(results), stamp)
        self.start_scan(keep=True)

    def browse(self) -> None:
        start = self.txt_folder.text() or ms.default_mods_folder() or os.path.abspath('.')
        folder = QFileDialog.getExistingDirectory(self, interface.text('ScanDialog', 'Mods folder:'), start)
        if folder:
            self.txt_folder.setText(folder)

    def selected_paths(self) -> List[str]:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        paths = []
        for index in sorted(rows, key=lambda i: i.row()):
            item = self.table.item(index.row(), 0)
            if item and item.data(Qt.ItemDataRole.UserRole):
                paths.append(item.data(Qt.ItemDataRole.UserRole))
        return paths

    def result_for(self, path: str) -> Optional[ms.ScanResult]:
        return next((r for r in self.__results if r.path == path), None)

    def update_buttons(self) -> None:
        paths = self.selected_paths()
        statuses = [r.status for r in (self.result_for(p) for p in paths) if r]
        self.btn_open.setEnabled(bool(paths))
        self.btn_mark.setEnabled(any(s not in (ms.MARKED, ms.TRANSLATION_FILE) for s in statuses))
        self.btn_ignore.setEnabled(self.btn_mark.isEnabled())
        self.btn_unmark.setEnabled(ms.MARKED in statuses)
        self.btn_reveal.setEnabled(len(paths) >= 1)
        self.btn_rename.setEnabled(len(paths) == 1 and not _is_script(paths[0]))
        ready = bool(self.__results) and self.__complete and self.__worker is None
        self.btn_update.setEnabled(ready)
        self.btn_check.setEnabled(ready)

    def request_update(self) -> None:
        self.update_requested.emit(_packages(self.__results), ms.split_patterns(self.txt_patterns.text()), [])

    def check_folder(self) -> None:
        patterns = ms.split_patterns(self.txt_patterns.text())
        if self.check_window is None:
            self.check_window = window = ModsCheckDialog([], self.__scanned, patterns)   # senza genitore: non blocca e non copre
            window.open_requested.connect(self.open_in_front)
            window.update_requested.connect(lambda mods: self.update_requested.emit(
                _packages(window.results), list(window.patterns), mods))
            window.ignore_requested.connect(self.set_ignored)
            window.files_moved.connect(self.__files_moved)
        window = self.check_window
        window.retranslate()
        window.show()
        window.raise_()
        window.activateWindow()
        window.set_results(_packages(self.__results), self.__scanned, patterns)

    def __files_moved(self) -> None:
        self.__check_after = False             # la finestra del controllo si aggiorna gia' da sola
        self.start_scan()

    def __refresh_check(self) -> None:
        after, self.__check_after = self.__check_after, True
        if self.check_window is not None and self.check_window.isVisible() and self.__complete:
            self.check_window.set_results(_packages(self.__results), self.__scanned,
                                          ms.split_patterns(self.txt_patterns.text()), after)

    def close_check(self) -> None:
        if self.check_window is not None:
            self.check_window.close()

    def open_selected(self) -> None:
        paths = self.selected_paths()
        if paths:
            log.info('Apertura dalla scansione: %d file', len(paths))
            self.open_requested.emit(paths)      # la finestra resta aperta: la chiude l'utente

    def mark_selected(self) -> None:
        for path in self.selected_paths():
            result = self.result_for(path)
            if result and result.status not in (ms.MARKED, ms.TRANSLATION_FILE):
                self.marks.mark(path)
                log.info('Segnato come tradotto: %s', os.path.basename(path))
                self.__results[self.__results.index(result)] = ms.ScanResult(path, ms.MARKED, result.total,
                                                                             result.translated)
        self.refresh_view()

    def ignore_selected(self) -> None:
        self.set_ignored([p for p in self.selected_paths() if self.result_for(p)
                          and self.result_for(p).status not in (ms.MARKED, ms.TRANSLATION_FILE)], True)

    def set_ignored(self, paths: list, on: bool) -> None:
        """Mod che l'utente non vuole piu' vedere, o che rivuole in elenco. Si puo' sempre tornare indietro."""
        if not on:
            self.unmark(paths)
        for path in paths if on else ():
            result = self.result_for(path)
            if result:
                self.marks.mark(path, ignored=True)
                log.info('Mod ignorato: %s', os.path.basename(path))
                self.__results[self.__results.index(result)] = ms.ScanResult(path, ms.MARKED, result.total, result.translated,
                                                                             note=ms.IGNORED)
        self.refresh_view()
        self.__refresh_check()

    def unmark_selected(self) -> None:
        self.unmark(self.selected_paths())
        self.refresh_view()
        self.__refresh_check()

    def unmark(self, paths: list) -> None:
        source, dest = config.value('translation', 'source'), config.value('translation', 'destination')
        patterns = ms.split_patterns(self.txt_patterns.text())
        for path in paths:
            result = self.result_for(path)
            if result and result.status == ms.MARKED:
                self.marks.unmark(path)
                log.info('Tolta la segnalazione: %s', os.path.basename(path))
                if _is_script(path):
                    others = [r.path for r in _packages(self.__results) if r.status not in (ms.NO_TEXT, ms.TRANSLATION_FILE)]
                    near = script_scan.Nearby(self.__scanned or os.path.dirname(path), others)(path)
                    self.__results[self.__results.index(result)] = script_scan.scan_script(path, source, dest, near)
                    continue
                fresh = ms.ScanResult(path, ms.TRANSLATION_FILE) if ms.is_translation_file(path, dest, patterns) \
                    else ms.scan_package(path, source, dest, ms.find_companions(path, dest, patterns), self.translation_index())
                self.__results[self.__results.index(result)] = fresh

    def translation_index(self):
        """Righe già tradotte nei file _ITA_IT dell'elenco (per ricalcolare lo stato di un singolo file)."""
        files = [r.path for r in self.__results if r.status == ms.TRANSLATION_FILE]
        return ms.build_translation_index(files, config.value('translation', 'destination')) if files else {}

    def fix_button_widths(self) -> None:
        """I pulsanti non si stringono mai sotto la larghezza del loro testo (prima si tagliava all'apertura)."""
        for button in (self.btn_scan, self.btn_stop, self.btn_browse, self.btn_mark, self.btn_unmark,
                       self.btn_reveal, self.btn_rename, self.btn_open, self.btn_close, self.btn_update, self.btn_check):
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.setMinimumWidth(button.fontMetrics().horizontalAdvance(button.text()) + 36)
            button.adjustSize()

    def reveal_selected(self) -> None:
        paths = self.selected_paths()
        if paths:
            try:
                reveal_in_explorer(paths[0])
            except OSError as exc:
                QMessageBox.warning(self, self.windowTitle(), str(exc))

    def rename_selected(self) -> None:
        paths = self.selected_paths()
        if len(paths) != 1:
            return
        path = paths[0]
        dest = config.value('translation', 'destination')
        name, ok = QInputDialog.getText(
            self, interface.text('ScanDialog', 'Rename file'),
            interface.text('ScanDialog', 'New name (the extension .package is added if missing):'),
            text=ms.suggested_translation_name(path, dest) + '.package')
        if not ok:
            return
        try:
            new_path = ms.rename_package(path, name)
        except ValueError as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        except OSError as exc:
            log.error('Rinomina non riuscita (%s): %s', os.path.basename(path), exc)
            QMessageBox.warning(self, self.windowTitle(), interface.text(
                'ScanDialog', 'The file could not be renamed. If The Sims 4 is open, close it and try again.\n\n{}'
            ).format(exc))
            return
        log.info('Rinominato: %s -> %s', os.path.basename(path), os.path.basename(new_path))
        self.after_rename(path, new_path)

    def after_rename(self, old: str, new: str) -> None:
        """Aggiorna elenco e segnalazioni dopo una rinomina (il nuovo nome può cambiare lo stato del file)."""
        was_marked, ignored = self.marks.is_marked(old), self.marks.is_ignored(old)
        if was_marked:
            self.marks.unmark(old)
            self.marks.mark(new, ignored)
        result = self.result_for(old)
        if result:
            source, dest = config.value('translation', 'source'), config.value('translation', 'destination')
            patterns = ms.split_patterns(self.txt_patterns.text())
            if was_marked:
                fresh = ms.ScanResult(new, ms.MARKED, result.total, result.translated, note=result.note if ignored else '')
            elif ms.is_translation_file(new, dest, patterns):
                fresh = ms.ScanResult(new, ms.TRANSLATION_FILE)
            else:
                fresh = ms.scan_package(new, source, dest, ms.find_companions(new, dest, patterns), self.translation_index())
            self.__results[self.__results.index(result)] = fresh
        self.refresh_view()

    def build_menu(self) -> QMenu:
        menu = QMenu(self)
        for button in (self.btn_open, self.btn_mark, self.btn_ignore, self.btn_unmark, self.btn_reveal, self.btn_rename):
            action = menu.addAction(button.text())
            action.setEnabled(button.isEnabled())
            action.triggered.connect(button.click)
        return menu

    def show_menu(self, pos) -> None:
        if self.selected_paths():
            self.build_menu().exec(self.table.viewport().mapToGlobal(pos))

    def refresh_after_save(self) -> None:
        """Dopo un salvataggio dalla finestra principale: se questa finestra è aperta con un elenco, lo riaggiorna
        (i file non cambiati vengono dalla memoria, quindi ci mette pochi secondi)."""
        checking = self.check_window is not None and self.check_window.isVisible()
        if (self.isVisible() or checking) and self.__results and not (self.__worker and self.__worker.isRunning()):
            log.info('Elenco della scansione aggiornato dopo un salvataggio')
            self.start_scan()

    def start_scan(self, keep: bool = False) -> None:
        folder = self.txt_folder.text().strip()
        if not folder or not os.path.isdir(folder):
            self.lbl_summary.setText(interface.text('ScanDialog', 'The folder does not exist.'))
            return
        config.set_value('scan', 'folder', folder)
        config.set_value('scan', 'subfolders', self.cb_subfolders.isChecked())
        config.set_value('scan', 'ignore_patterns', self.txt_patterns.text().strip())
        config.save()

        if not keep:            # con keep l'elenco precedente resta visibile finché il controllo non è finito
            self.__results = []
            self.fill_table()
            self.lbl_summary.setText('')
        self.progress.setRange(0, 0)       # indeterminata finché non si sa quanti sono
        self.progress.setVisible(True)
        self.btn_scan.setEnabled(False)
        self.btn_stop.setEnabled(True)

        log.info('Scansione avviata: sottocartelle %s, %d modelli extra', 'sì' if self.cb_subfolders.isChecked() else 'no',
                 len(ms.split_patterns(self.txt_patterns.text())))
        self.__scanned = folder
        self.__whole = self.cb_subfolders.isChecked()
        self.__worker = ScanWorker(folder, config.value('translation', 'source'),
                                   config.value('translation', 'destination'), self.cb_subfolders.isChecked(),
                                   ms.split_patterns(self.txt_patterns.text()), self.marks, self)
        self.__worker.progress.connect(self.on_progress)
        self.__worker.done.connect(self.on_done)
        self.__worker.start()
        self.update_buttons()

    def finish_scan(self) -> None:
        """All'uscita: la scansione si ferma e si aspetta che finisca davvero (Qt va in errore se la si butta via prima)."""
        if self.__worker:
            self.__worker.cancel()
            self.__worker.wait(30000)

    def stop_scan(self) -> None:
        if self.__worker:
            self.__worker.cancel()
            self.btn_stop.setEnabled(False)

    def on_progress(self, done: int, total: int, path: str) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.progress.setFormat(f'{done} / {total}  -  {os.path.basename(path)}')
        self.scan_progress.emit(done, total, path)

    def on_done(self, results: list, cancelled: bool) -> None:
        counts = {}
        for r in results:
            counts[r.status] = counts.get(r.status, 0) + 1
        log.info('Scansione %s: %d file (%s)', 'fermata' if cancelled else 'finita', len(results),
                 ', '.join(f'{k}={v}' for k, v in sorted(counts.items())))
        self.__results = results
        # senza le sottocartelle una traduzione puo' sembrare rimasta sola, o mancare: non si puo' giudicare
        self.__complete = not cancelled and self.__whole
        self.progress.setVisible(False)
        self.btn_scan.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.fill_table()
        self.update_summary(cancelled)
        if not cancelled:
            ms.save_last_list(LAST_FILE, self.txt_folder.text().strip(), self.cb_subfolders.isChecked(), results)
        worker, self.__worker = self.__worker, None
        if worker:
            worker.wait(2000)
            worker.deleteLater()
        self.update_buttons()
        self.scan_finished.emit(cancelled)
        self.__refresh_check()

    def refresh_view(self) -> None:
        self.fill_table()
        if self.__results and self.__worker is None:
            self.update_summary(False)

    def update_summary(self, cancelled: bool) -> None:
        results = self.__results
        shown = len(self.visible_results())
        text = interface.text('ScanDialog', '{} files scanned, {} to look at.').format(len(results), shown)
        no_text = sum(1 for r in results if r.status == ms.NO_TEXT)
        if no_text:
            text += ' ' + interface.text('ScanDialog', '{} have no text.').format(no_text)
        if cancelled:
            text += ' ' + interface.text('ScanDialog', '(Stopped before the end.)')
        errors = sum(1 for r in results if r.status == ms.ERROR)
        if errors:
            text += ' ' + interface.text('ScanDialog', '{} files could not be read.').format(errors)
        self.lbl_summary.setText(text)

    def visible_results(self) -> List[ms.ScanResult]:
        found = [r for r in ms.visible(self.__results, self.cb_show_complete.isChecked(),
                                       self.cb_show_translations.isChecked())
                 if r.status in (ms.COMPLETE, ms.TRANSLATION_FILE, ms.MARKED) or r.to_do + r.obsolete >= self.spin_min.value()]
        errors = [r for r in self.__results if r.status == ms.ERROR and r not in found]
        return self.filter_by_search(found + errors)

    def filter_by_search(self, results: List[ms.ScanResult]) -> List[ms.ScanResult]:
        """Tiene i file il cui percorso contiene tutte le parole scritte (maiuscole e minuscole uguali)."""
        terms = self.txt_search.text().lower().split()
        if not terms:
            return results
        folder = self.txt_folder.text().strip()
        out = []
        for r in results:
            try:
                name = os.path.relpath(r.path, folder) if folder else r.path
            except ValueError:
                name = r.path
            name = name.lower()
            if all(t in name for t in terms):
                out.append(r)
        return out

    def fill_table(self) -> None:
        results = sorted(self.visible_results(), key=lambda r: (STATUS_ORDER.get(r.status, 9), -r.to_do))
        folder = self.txt_folder.text().strip()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(results))
        for row, r in enumerate(results):
            try:
                name = os.path.relpath(r.path, folder) if folder else r.path
            except ValueError:
                name = r.path
            file_item = QTableWidgetItem(name)
            file_item.setData(Qt.ItemDataRole.UserRole, r.path)
            file_item.setToolTip(ms.note_text(r.note) or r.path)
            status_item = _NumItem(STATUS_ORDER.get(r.status, 9), interface.text('ScanDialog', 'Ignored') if r.note == ms.IGNORED
                                   else status_text(r.status))
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if r.note:
                status_item.setToolTip(ms.note_text(r.note))
            self.table.setItem(row, 0, file_item)
            self.table.setItem(row, 1, status_item)
            self.table.setItem(row, 2, _NumItem(r.total))
            self.table.setItem(row, 3, _NumItem(r.translated))
            self.table.setItem(row, 4, _NumItem(r.to_do + r.obsolete if r.status == ms.OUTDATED else r.to_do))
            self.table.setItem(row, 5, _NumItem(r.percent, f'{r.percent}%'))
            if r.status in (ms.TRANSLATION_FILE, ms.MARKED):
                for col in range(6):
                    cell = self.table.item(row, col)
                    cell.setBackground(QBrush(GREEN_BACK))
                    cell.setForeground(QBrush(GREEN_TEXT))
        self.table.setSortingEnabled(True)
        self.fit_columns()

    def fit_columns(self) -> None:
        """Le colonne numeriche sono larghe almeno quanto il loro titolo (più il segno dell'ordinamento)."""
        header = self.table.horizontalHeader()
        metrics = header.fontMetrics()
        for col in range(1, 6):
            title = self.table.horizontalHeaderItem(col).text() if self.table.horizontalHeaderItem(col) else ''
            self.table.resizeColumnToContents(col)
            header.resizeSection(col, max(header.sectionSize(col), metrics.horizontalAdvance(title) + 44))

    def closeEvent(self, event) -> None:
        if self.__worker:
            self.__worker.cancel()
            self.__worker.wait(3000)
        super().closeEvent(event)
