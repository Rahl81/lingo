# -*- coding: utf-8 -*-
"""Finestra «Quali file devo tradurre?»: si scelgono i file di un mod e Lingo risponde in parole semplici."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from singletons.interface import interface
from utils import mod_scan, translation_need as tn
from utils.app_log import log


def _t(text: str) -> str:
    return interface.text('Needed', text)


def describe(report: tn.Report) -> str:
    """Il risultato in parole semplici."""
    name = os.path.basename
    lines = []
    if not report.needed and not report.scripts:
        lines.append(_t('No texts to translate found in these files.'))
    elif len(report.needed) == 1:
        lines.append(_t('You only need to translate this file: {}').format(name(report.needed[0].path)))
    elif report.needed:
        lines.append(_t('You need to translate these files: {}').format(', '.join(name(e.path) for e in report.needed)))
    lines.append('')
    for number, extra in enumerate(report.needed):
        text = _t('{}: {} texts') if number == 0 else _t('{}: {} more texts that are not in the files above.')
        lines.append('• ' + text.format(name(extra.path), extra.count))
    for path in report.covered:
        lines.append('• ' + _t('{}: all its texts are also in the files above, you do not need to translate it.').format(name(path)))
    for path in report.translations:
        lines.append('• ' + _t('{}: it is already a translation.').format(name(path)))
    for script in report.scripts:
        lines.append('')
        lines.append(_t('Script {}: {} texts are already in the text files (spare copies).').format(name(script.path), script.copies))
        if script.only:
            lines.append(_t('Script {}: {} sentences are only in the script. Some may be technical messages. To see and '
                            'translate them, open the script too.').format(name(script.path), len(script.only)))
        if script.doubtful:
            lines.append(_t('Script {}: {} other texts are probably technical, or single words: I cannot be sure.')
                         .format(name(script.path), len(script.doubtful)))
    if report.different:
        lines += ['', _t('{} texts have the same code but a different text in different files: check them.').format(report.different)]
    if report.unreadable:
        lines += ['', _t('Could not read: {}').format(', '.join(map(name, report.unreadable)))]
    lines += ['', _t('I compare the texts I find in the files. I cannot guarantee that the mod shows nothing else.')]
    for script in report.scripts:
        if script.only:
            lines += ['', _t('Sentences only in the script {}:').format(name(script.path))]
            lines += ['  - ' + ' '.join(t.split()) for t in script.only]
    return '\n'.join(lines)


class NeededDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_t('Which files do I need to translate?'))
        self.resize(760, 520)
        self.files, self.report = [], None

        layout = QVBoxLayout(self)
        intro = QLabel(_t('Choose the files of one mod: the main .package, its .ts4script and any separate file of texts.'))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        top = QHBoxLayout()
        self.btn_files = QPushButton(_t('Choose files...'))
        self.btn_folder = QPushButton(_t('Choose a folder...'))
        top.addWidget(self.btn_files)
        top.addWidget(self.btn_folder)
        top.addStretch()
        layout.addLayout(top)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        layout.addWidget(self.result)
        self.btn_open = QPushButton(_t('Open the files to translate'))
        self.btn_open.setEnabled(False)
        layout.addWidget(self.btn_open, alignment=Qt.AlignmentFlag.AlignRight)

        self.btn_files.clicked.connect(self.choose_files)
        self.btn_folder.clicked.connect(self.choose_folder)
        self.btn_open.clicked.connect(self.open_needed)

    def choose_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, self.windowTitle(), mod_scan.default_mods_folder() or '',
                                                'The Sims 4 (*.package *.ts4script)')
        if files:
            self.check(files)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.windowTitle(), mod_scan.default_mods_folder() or '')
        if folder:
            self.check(tn.files_in(folder))

    def check(self, files: list):
        self.btn_open.setEnabled(False)
        if len(files) > tn.MAX_FILES:
            self.result.setPlainText(_t('Too many files: choose the folder of a single mod.'))
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.report = tn.analyze(files)
        finally:
            QApplication.restoreOverrideCursor()
        log.info('Controllo dei file di un mod: %d file, %d da tradurre', len(files), len(self.report.needed))
        self.result.setPlainText(describe(self.report))
        self.btn_open.setEnabled(bool(self.report.needed))

    def open_needed(self):
        window = self.parent()
        if window is not None and window.check_modified(True):
            self.accept()
            window.load([e.path for e in self.report.needed])
