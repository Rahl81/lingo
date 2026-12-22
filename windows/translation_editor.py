# -*- coding: utf-8 -*-
"""Editor delle traduzioni dell'interfaccia: chi vuole correggere una lingua o aggiungerne una nuova lo fa da qui,
senza toccare file a mano, e puo' proporre il risultato al progetto (viene inclusa negli aggiornamenti)."""

import os
import sys
from typing import List, Optional

from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from engines import translation_file as tf
from singletons.interface import interface
from utils import winpaths

C_CONTEXT, C_SOURCE, C_TRANSLATION = 0, 1, 2
TINT_EMPTY = QBrush(QColor(235, 175, 40, 55))        # da tradurre
TINT_PROBLEM = QBrush(QColor(225, 70, 60, 90))       # codici {} diversi dall'originale


class NewLanguageDialog(QDialog):
    """Codice, nome e autori della lingua da creare."""

    def __init__(self, parent=None):
        super().__init__(parent)
        t = lambda s: interface.text('TranslationEditor', s)
        self.setWindowTitle(t('New language'))
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        hint = QLabel(t('Code like es_ES (language and country). Name like "Español (Spanish)".'))
        hint.setWordWrap(True)
        hint.setObjectName('muted')
        layout.addWidget(hint)
        form = QFormLayout()
        self.edit_code, self.edit_name, self.edit_authors = QLineEdit(), QLineEdit(), QLineEdit()
        self.edit_code.setPlaceholderText('es_ES')
        form.addRow(t('Code'), self.edit_code)
        form.addRow(t('Name'), self.edit_name)
        form.addRow(t('Authors'), self.edit_authors)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.btn_ok = QPushButton('OK')
        self.btn_ok.setDefault(True)
        self.btn_cancel = QPushButton(interface.text('Buttons', 'Cancel'))
        self.btn_ok.clicked.connect(self.check)
        self.btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(self.btn_ok)
        buttons.addWidget(self.btn_cancel)
        layout.addLayout(buttons)

    def meta(self) -> tf.Meta:
        return tf.Meta(self.edit_code.text().strip(), self.edit_name.text().strip(), self.edit_authors.text().strip())

    def check(self) -> None:
        t = lambda s: interface.text('TranslationEditor', s)
        m = self.meta()
        if not tf.valid_code(m.code):
            QMessageBox.warning(self, self.windowTitle(), t('The code must look like es_ES: two or three lowercase letters, an underscore and two capital letters.'))
        elif not m.name:
            QMessageBox.warning(self, self.windowTitle(), t('Fill in the language name first.'))
        else:
            self.accept()


class TranslationEditor(QDialog):

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.resize(980, 640)
        self.rows: List[tf.Row] = []
        self.path: Optional[str] = None
        self.dirty = False
        self.__filling = False

        layout = QVBoxLayout(self)

        head = QHBoxLayout()
        self.lbl_code, self.lbl_name, self.lbl_authors = QLabel(), QLabel(), QLabel()
        self.edit_code, self.edit_name, self.edit_authors = QLineEdit(), QLineEdit(), QLineEdit()
        self.edit_code.setMaximumWidth(90)
        self.edit_code.setPlaceholderText('es_ES')
        for lbl, edit, stretch in ((self.lbl_code, self.edit_code, 0), (self.lbl_name, self.edit_name, 2),
                                   (self.lbl_authors, self.edit_authors, 1)):
            head.addWidget(lbl)
            head.addWidget(edit, stretch)
            edit.textEdited.connect(self.mark_dirty)
        layout.addLayout(head)

        buttons = QHBoxLayout()
        self.btn_current = QPushButton()
        self.btn_open = QPushButton()
        self.btn_save = QPushButton()
        self.btn_save_as = QPushButton()
        self.btn_new = QPushButton()
        self.btn_send = QPushButton()
        self.btn_send.setDefault(False)
        for b in (self.btn_current, self.btn_open, self.btn_save, self.btn_save_as, self.btn_new):
            b.setAutoDefault(False)
            buttons.addWidget(b)
        buttons.addStretch()
        self.btn_send.setAutoDefault(False)
        buttons.addWidget(self.btn_send)
        layout.addLayout(buttons)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.only_empty = QCheckBox()
        self.lbl_stats = QLabel()
        self.bar = QProgressBar()
        self.bar.setObjectName('modernbar')
        self.bar.setFixedHeight(10)
        self.bar.setTextVisible(False)
        self.bar.setMinimumWidth(160)
        filters.addWidget(self.search, 2)
        filters.addWidget(self.only_empty)
        filters.addStretch()
        filters.addWidget(self.lbl_stats)
        filters.addWidget(self.bar)
        layout.addLayout(filters)

        self.table = QTableWidget(0, 3)
        self.table.setWordWrap(True)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(C_CONTEXT, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(C_SOURCE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(C_TRANSLATION, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.lbl_status = QLabel()
        self.lbl_status.setObjectName('muted')
        self.lbl_status.setWordWrap(True)
        self.btn_close = QPushButton()
        self.btn_close.setAutoDefault(False)
        bottom.addWidget(self.lbl_status, 1)
        bottom.addWidget(self.btn_close)
        layout.addLayout(bottom)

        self.btn_current.clicked.connect(self.load_current)
        self.btn_open.clicked.connect(self.open_file)
        self.btn_save.clicked.connect(lambda: self.save())
        self.btn_save_as.clicked.connect(self.save_as)
        self.btn_new.clicked.connect(self.new_language)
        self.btn_send.clicked.connect(self.send)
        self.btn_close.clicked.connect(self.close)
        self.search.textChanged.connect(self.apply_filter)
        self.only_empty.toggled.connect(self.apply_filter)
        self.table.itemChanged.connect(self.on_item_changed)

        self.retranslate()
        self.load_current()

    # --- testi ---------------------------------------------------------------------------------------------------

    def retranslate(self) -> None:
        t = lambda s: interface.text('TranslationEditor', s)
        self.setWindowTitle(t('Interface translation editor'))
        self.lbl_code.setText(t('Code'))
        self.lbl_name.setText(t('Name'))
        self.lbl_authors.setText(t('Authors'))
        self.btn_current.setText(t('Load current translation'))
        self.btn_open.setText(t('Open...'))
        self.btn_save.setText(t('Save'))
        self.btn_save_as.setText(t('Save as...'))
        self.btn_new.setText(t('New language...'))
        self.btn_send.setText(t('Send to the project...'))
        self.search.setPlaceholderText(t('Search...'))
        self.only_empty.setText(t('Only untranslated'))
        self.table.setHorizontalHeaderLabels([t('Context'), t('Original'), t('Translation')])
        self.btn_close.setText(t('Close'))
        self.refresh_stats()

    # --- caricamento ---------------------------------------------------------------------------------------------

    def meta(self) -> tf.Meta:
        return tf.Meta(self.edit_code.text().strip(), self.edit_name.text().strip(), self.edit_authors.text().strip())

    def set_content(self, meta: tf.Meta, rows: List[tf.Row], path: Optional[str]) -> None:
        self.rows, self.path = rows, path
        self.edit_code.setText(meta.code)
        self.edit_name.setText(meta.name)
        self.edit_authors.setText(meta.authors)
        self.fill_table()
        self.dirty = False
        self.lbl_status.setText(path or '')

    def fill_table(self) -> None:
        self.__filling = True
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(self.rows))
        muted = QBrush(self.palette().color(self.palette().ColorRole.PlaceholderText))
        for i, r in enumerate(self.rows):
            ctx = QTableWidgetItem(r.context)
            src = QTableWidgetItem(r.source)
            tr = QTableWidgetItem(r.translation)
            for item in (ctx, src):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            ctx.setForeground(muted)
            self.table.setItem(i, C_CONTEXT, ctx)
            self.table.setItem(i, C_SOURCE, src)
            self.table.setItem(i, C_TRANSLATION, tr)
            self.tint(i)
        self.table.resizeRowsToContents()
        self.table.setUpdatesEnabled(True)
        self.__filling = False
        self.apply_filter()
        self.refresh_stats()

    def tint(self, i: int) -> None:
        r = self.rows[i]
        item = self.table.item(i, C_TRANSLATION)
        if tf.has_problem(r):
            item.setBackground(TINT_PROBLEM)
        elif not r.translation.strip():
            item.setBackground(TINT_EMPTY)
        else:
            item.setBackground(QBrush())

    def load_current(self) -> None:
        """Carica la lingua in uso nel programma (o, se non ha un file, una vuota)."""
        if not self.maybe_save():
            return
        path = tf.find_by_code(interface.code)
        if path:
            meta, rows = tf.load(path)
            self.set_content(meta, rows, path)
        else:
            self.set_content(tf.Meta(), tf.master_rows(), None)

    def open_file(self) -> None:
        if not self.maybe_save():
            return
        path, _ = QFileDialog.getOpenFileName(self, self.btn_open.text(), tf.interface_dir(), 'XML (*.xml)')
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> bool:
        t = lambda s: interface.text('TranslationEditor', s)
        try:
            meta, rows = tf.load(path)
        except ValueError:
            QMessageBox.warning(self, self.windowTitle(), t('This file is not a translation of the program.'))
            return False
        self.set_content(meta, rows, path)
        return True

    def new_language(self) -> None:
        t = lambda s: interface.text('TranslationEditor', s)
        if not self.maybe_save():
            return
        dlg = NewLanguageDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        meta = dlg.meta()
        existing = tf.find_by_code(meta.code)
        if existing:                                   # non si copre una lingua che c'e' gia'
            QMessageBox.information(self, self.windowTitle(), t('This language already exists: it has been opened for you.'))
            self.open_path(existing)
            return
        meta, rows = tf.new_language(meta)
        self.set_content(meta, rows, None)
        self.dirty = True

    # --- modifica ------------------------------------------------------------------------------------------------

    def mark_dirty(self, *args) -> None:
        self.dirty = True

    def on_item_changed(self, item: QTableWidgetItem) -> None:
        if self.__filling or item.column() != C_TRANSLATION:
            return
        i = item.row()
        self.rows[i].translation = item.text()
        self.__filling = True
        self.tint(i)
        self.__filling = False
        self.dirty = True
        self.refresh_stats()

    def refresh_stats(self) -> None:
        t = lambda s: interface.text('TranslationEditor', s)
        done, total = tf.count(self.rows)
        percent = int(100 * done / total) if total else 0
        self.lbl_stats.setText(t('{} of {} strings translated ({}%)').format(done, total, percent))
        self.bar.setMaximum(max(1, total))
        self.bar.setValue(done)

    def apply_filter(self, *args) -> None:
        needle = self.search.text().strip().lower()
        only_empty = self.only_empty.isChecked()
        for i, r in enumerate(self.rows):
            show = True
            if only_empty and r.translation.strip():
                show = False
            if show and needle and needle not in r.source.lower() and needle not in r.translation.lower() \
                    and needle not in r.context.lower():
                show = False
            self.table.setRowHidden(i, not show)

    # --- salvataggio ---------------------------------------------------------------------------------------------

    def check_meta(self) -> bool:
        t = lambda s: interface.text('TranslationEditor', s)
        m = self.meta()
        if not tf.valid_code(m.code):
            QMessageBox.warning(self, self.windowTitle(), t('The code must look like es_ES: two or three lowercase letters, an underscore and two capital letters.'))
            return False
        if not m.name:
            QMessageBox.warning(self, self.windowTitle(), t('Fill in the language name first.'))
            return False
        return True

    def save(self) -> Optional[str]:
        """Salva nel file della lingua (creandolo se serve) e lo rende subito noto al programma."""
        if not self.check_meta():
            return None
        meta = self.meta()
        path = tf.path_for(meta) if (not self.path or tf.find_by_code(meta.code) != self.path) else self.path
        return self.write(path, meta)

    def save_as(self) -> Optional[str]:
        if not self.check_meta():
            return None
        meta = self.meta()
        start = os.path.join(tf.interface_dir(), tf.file_name_for(meta.name, meta.code))
        path, _ = QFileDialog.getSaveFileName(self, self.btn_save_as.text(), start, 'XML (*.xml)')
        return self.write(path, meta) if path else None

    def write(self, path: str, meta: tf.Meta) -> Optional[str]:
        t = lambda s: interface.text('TranslationEditor', s)
        try:
            tf.write_file(path, meta, self.rows)
        except OSError as e:
            QMessageBox.warning(self, self.windowTitle(), str(e))
            return None
        self.path = path
        self.dirty = False
        if os.path.dirname(os.path.abspath(path)) == os.path.abspath(tf.interface_dir()):
            interface.refresh()
        self.lbl_status.setText(t('Saved: {}. The new texts appear the next time you start the program.').format(path))
        return path

    def maybe_save(self) -> bool:
        """Se ci sono modifiche chiede cosa farne. False = annullato."""
        if not self.dirty:
            return True
        t = lambda s: interface.text('TranslationEditor', s)
        box = QMessageBox.question(self, self.windowTitle(), t('Save the changes to the translation?'),
                                   QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                   | QMessageBox.StandardButton.Cancel)
        if box == QMessageBox.StandardButton.Cancel:
            return False
        if box == QMessageBox.StandardButton.Save:
            return self.save() is not None
        return True

    def closeEvent(self, event):
        if self.maybe_save():
            event.accept()
        else:
            event.ignore()

    # --- invio al progetto ---------------------------------------------------------------------------------------

    def send(self) -> None:
        """Salva, poi apre la pagina GitHub del progetto per caricare il file: GitHub propone la modifica (Pull Request)
        da solo. Il programma non invia nulla per conto suo e non usa nessuna chiave."""
        t = lambda s: interface.text('TranslationEditor', s)
        if not self.check_meta():
            return
        done, _total = tf.count(self.rows)
        if not done:
            QMessageBox.information(self, self.windowTitle(), t('Nothing is translated yet.'))
            return
        if any(tf.has_problem(r) for r in self.rows):
            ask = QMessageBox.question(self, self.windowTitle(), t('Some rows (in red) lose or change the codes in curly brackets of the original, so they would break the text on screen. Send anyway?'))
            if ask != QMessageBox.StandardButton.Yes:
                return
        ask = QMessageBox.question(self, t('Send your translation to the project'),
                                   t('The program sends nothing by itself. It will now save the file, copy a title to the clipboard, show the file in Explorer and open the project page on GitHub. There, drag the file into the page, paste the title as the description of the change and press the green button: GitHub proposes your translation to the project. You need a free GitHub account. Continue?'))
        if ask != QMessageBox.StandardButton.Yes:
            return
        path = self.save()
        if not path:
            return
        meta = self.meta()
        QApplication.clipboard().setText(tf.suggested_title(meta))
        self.reveal(path)
        QDesktopServices.openUrl(QUrl(tf.upload_url()))
        self.lbl_status.setText(t('Title copied to the clipboard. Drop "{}" on the GitHub page.').format(os.path.basename(path)))

    @staticmethod
    def reveal(path: str) -> None:
        """Mostra il file in Esplora risorse (solo Windows)."""
        if sys.platform == 'win32':
            QProcess.startDetached(winpaths.explorer(), [f'/select,{os.path.abspath(path)}'])
