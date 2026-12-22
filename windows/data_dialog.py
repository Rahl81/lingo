# -*- coding: utf-8 -*-

"""Importa / Esporta dati: dizionari, regole, glossario, scelte, segni di scansione, impostazioni."""

import os
import zipfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, \
    QProgressDialog, QPushButton, QVBoxLayout

from engines import data_transfer as dt
from singletons.interface import interface
from utils.app_log import log


def t(text: str) -> str:
    return interface.text('DataTransfer', text)


class DataDialog(QDialog):

    def __init__(self, parent=None, importing: bool = True, targets: dt.Targets = None):
        super().__init__(parent)
        self.importing = importing
        self.targets = targets or dt.current_targets()
        self.source = None
        self.setMinimumWidth(520)
        self.setWindowTitle(t('Import data') if importing else t('Export data'))
        layout = QVBoxLayout(self)

        self.lbl_hint = QLabel(self)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setText(t('Choose where to take the data from: the folder of another installation (also of the '
                                'original program) or a .zip made with Export data.') if importing else
                              t('Save your data in one .zip file. API keys are never included.'))
        layout.addWidget(self.lbl_hint)

        if importing:
            row = QHBoxLayout()
            self.btn_folder = QPushButton(t('Folder...'), self)
            self.btn_zip = QPushButton(t('Zip file...'), self)
            row.addWidget(self.btn_folder)
            row.addWidget(self.btn_zip)
            row.addStretch(1)
            layout.addLayout(row)
            self.lbl_source = QLabel(self)
            self.lbl_source.setWordWrap(True)
            self.lbl_source.setObjectName('muted')
            layout.addWidget(self.lbl_source)
            self.btn_folder.clicked.connect(self.choose_folder)
            self.btn_zip.clicked.connect(self.choose_zip)

        self.names = {dt.DICTIONARIES: t('Dictionaries'), dt.RULES: t('Translation rules'), dt.GLOSSARY: t('Glossary'),
                      dt.CHOICES: t('Chosen translations'), dt.MARKS: t('Files marked as translated'),
                      dt.SETTINGS: t('Settings (they replace the current ones)')}
        self.boxes = {}
        for category in dt.CATEGORIES:
            box = QCheckBox(self.names[category], self)
            box.setChecked(category != dt.SETTINGS)
            box.toggled.connect(self.refresh)
            layout.addWidget(box)
            self.boxes[category] = box

        self.chk_wins = QCheckBox(t('On duplicates the imported translation wins (otherwise yours is kept)'), self)
        self.chk_wins.setVisible(importing)
        layout.addSpacing(8)
        layout.addWidget(self.chk_wins)

        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_ok = QPushButton(t('Import') if importing else t('Export'), self)
        self.btn_close = QPushButton(t('Cancel'), self)
        row.addWidget(self.btn_ok)
        row.addWidget(self.btn_close)
        layout.addLayout(row)
        self.btn_ok.clicked.connect(self.run_import if importing else self.run_export)
        self.btn_close.clicked.connect(self.reject)

        if importing:
            for box in self.boxes.values():
                box.setEnabled(False)
        self.refresh()

    def selected(self) -> list:
        return [c for c, box in self.boxes.items() if box.isEnabled() and box.isChecked()]

    def refresh(self) -> None:
        self.btn_ok.setEnabled(bool(self.selected()))

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, t('Import data'))
        if path:
            self.set_source(path)

    def choose_zip(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t('Import data'), '', 'Zip (*.zip)')
        if path:
            self.set_source(path)

    def set_source(self, path: str) -> None:
        self.close_source()
        try:
            self.source = dt.open_source(path)
            found = dt.inventory(self.source)
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            log.warning('Importa dati: origine non leggibile (%s)', type(e).__name__)
            found = {}
        self.lbl_source.setText(os.path.normpath(path) if found else t('No data to import was found there.'))
        for category, box in self.boxes.items():
            count = found.get(category, 0)
            box.setEnabled(bool(count))
            many = category == dt.DICTIONARIES and count
            box.setText(f'{self.names[category]} ({count})' if many else self.names[category])
        self.refresh()

    def close_source(self) -> None:
        if self.source is not None:
            self.source.close()
            self.source = None

    def done(self, result: int) -> None:
        self.close_source()
        super().done(result)

    def _progress(self):
        bar = QProgressDialog(self.windowTitle(), '', 0, 100, self)
        bar.setCancelButton(None)
        bar.setWindowModality(Qt.WindowModality.WindowModal)
        bar.setMinimumDuration(400)

        def step(done: int, total: int) -> None:
            if done % 25 == 0 or done == total:
                bar.setMaximum(total)
                bar.setValue(done)
                QApplication.processEvents()

        return bar, step

    def run_import(self) -> None:
        if QMessageBox.question(self, self.windowTitle(),
                                t('A safety copy of your data is made first. Import now?')) != QMessageBox.StandardButton.Yes:
            return
        bar, step = self._progress()
        try:
            report = dt.import_data(self.source, self.targets, self.selected(), self.chk_wins.isChecked(), step)
        except OSError as e:
            log.warning('Importa dati non riuscito: %s', type(e).__name__)
            QMessageBox.warning(self, self.windowTitle(), t('Import failed: nothing was changed.'))
            return
        finally:
            bar.close()
        log.info('Importa dati: nuovi %d, sostituiti %d, tenuti %d, errori %d', report.added, report.changed,
                 report.kept, len(report.errors))
        text = t('Added: {}. Replaced: {}. Duplicates kept as yours: {}.').format(report.added, report.changed,
                                                                                 report.kept)
        if report.errors:
            text += '\n' + t('Files that could not be read: {}').format(len(report.errors))
        text += '\n\n' + t('Close and reopen the program now to use the imported data.')
        QMessageBox.information(self, self.windowTitle(), text)
        self.accept()

    def run_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, t('Export data'), 'Lingo_dati.zip', 'Zip (*.zip)')
        if not path:
            return
        bar, step = self._progress()
        try:
            count = dt.export_data(self.targets, path, self.selected(), step)
        except OSError as e:
            log.warning('Esporta dati non riuscito: %s', type(e).__name__)
            QMessageBox.warning(self, self.windowTitle(), t('Export failed.'))
            return
        finally:
            bar.close()
        QMessageBox.information(self, self.windowTitle(), t('Exported {} files.').format(count))
        self.accept()
