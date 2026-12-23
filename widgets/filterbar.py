# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from singletons.interface import interface
from themes import palettes


class QFilterBar(QFrame):
    """Striscia sopra la tabella: dice quali righe si stanno vedendo e, con un clic, le rimostra tutte."""

    show_all_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName('filterbar')
        palette = palettes.current()
        background, text = palette.CHIP_PROGRESS
        self.setStyleSheet(f'#filterbar {{ background: {background}; border: none; border-radius: 8px; }}'
                           f'#filterbar QLabel {{ background: transparent; color: {text}; }}')

        self.label = QLabel(self)
        self.label.setWordWrap(True)
        self.button = QPushButton(self)
        self.button.setAutoDefault(False)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(self.__clicked)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 5, 6, 5)
        layout.setSpacing(10)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.button)

        self.__notice = False
        self.setVisible(False)

    def show_filter(self, text):
        """Un filtro e' acceso: il pulsante rimostra tutte le righe."""
        self.__show(text, False)

    def show_notice(self, text):
        """Solo un messaggio (le righe si vedono gia' tutte): il pulsante lo chiude."""
        self.__show(text, True)

    def __show(self, text, notice):
        self.__notice = notice
        self.label.setText(text)
        self.button.setText(interface.text('AboutDialog', 'OK') if notice
                            else interface.text('FilterBar', 'Show all rows'))
        self.setVisible(True)

    def __clicked(self):
        self.setVisible(False)
        if not self.__notice:
            self.show_all_clicked.emit()
