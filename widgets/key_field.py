# -*- coding: utf-8 -*-

from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLineEdit, QLabel, QPushButton

from themes import palettes

from engines import credentials
from singletons.config import config
from singletons.interface import interface


class KeyField(QWidget):
    """Campo per una chiave API salvata nel Gestore credenziali. La chiave non viene mai mostrata."""

    def __init__(self, key_name: str, parent=None):
        super().__init__(parent)
        self.key_name = key_name

        self.edit = QLineEdit(self)
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.btn_remove = QPushButton(self)
        self.btn_remove.setAutoDefault(False)
        self.lbl_status = QLabel(self)
        self.lbl_status.setWordWrap(True)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.edit, 1)
        row.addWidget(self.btn_remove)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addLayout(row)
        layout.addWidget(self.lbl_status)

        self.edit.editingFinished.connect(self.save)
        self.btn_remove.clicked.connect(self.remove)

        self.__error = ''
        self.retranslate()

    def retranslate(self):
        self.btn_remove.setText(interface.text('OptionsDialog', 'Remove key'))
        self.edit.setPlaceholderText(interface.text('OptionsDialog', 'Type the key and press Enter to save it'))
        self.refresh()

    def refresh(self):
        saved = credentials.has_key(self.key_name)
        self.btn_remove.setEnabled(saved)
        if self.__error:
            color = palettes.current().TEXT_ERROR
            self.lbl_status.setStyleSheet(f'color: {color};')
            self.lbl_status.setText(self.__error)
        else:
            self.lbl_status.setStyleSheet('')
            self.lbl_status.setText(interface.text('OptionsDialog', 'Key saved in the Windows Credential Manager')
                                    if saved else interface.text('OptionsDialog', 'No key saved'))

    def save(self):
        text = self.edit.text().strip()
        if not text:
            return
        self.__error = ''
        try:
            credentials.set_key(self.key_name, text)
        except credentials.CredentialError as e:
            self.__error = str(e)
        self.edit.clear()  # la chiave non resta a schermo
        self.refresh()

    def remove(self):
        self.__error = ''
        try:
            credentials.delete_key(self.key_name)
        except credentials.CredentialError as e:
            self.__error = str(e)
        self.edit.clear()
        self.refresh()
