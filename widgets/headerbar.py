# -*- coding: utf-8 -*-

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy, QVBoxLayout

from singletons.interface import interface
from themes import palettes
from utils import icons


class QHeaderBar(QFrame):
    """Intestazione sopra la tabella: nome del file, righe tradotte e barra di avanzamento."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName('headerbar')
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        self.btn_close = QPushButton(self)           # chiude il file aperto (compare solo a file aperto)
        self.btn_close.setObjectName('headerclose')
        self.btn_close.setIcon(QIcon(icons.pixmap('close', palettes.current().TEXT, 20)))     # ben visibile
        self.btn_close.setIconSize(QSize(20, 20))
        self.btn_close.setFlat(True)
        self.btn_close.setAutoDefault(False)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.btn_close.setVisible(False)

        self.lbl_title = QLabel(self)
        self.lbl_title.setObjectName('headertitle')
        self.lbl_title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_title.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)      # niente menu Copia/Seleziona tutto

        self.lbl_counts = QLabel(self)
        self.lbl_counts.setObjectName('muted')
        self.lbl_counts.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.progress = QProgressBar(self)
        self.progress.setObjectName('headerprogress')
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 1000)
        self.progress.setFixedHeight(6)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        top.addWidget(self.btn_close)
        top.addWidget(self.lbl_title, 1)
        top.addWidget(self.lbl_counts)

        self.__top = top
        self.__tools = []          # (pulsante, azione, icona): Annulla e Ripeti

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 4)
        layout.setSpacing(6)
        layout.addLayout(top)
        layout.addWidget(self.progress)

        self.__title = None      # None = nessun file aperto
        self.__files = 0
        self.__counts = (0, 0, 0, 0)

        self.refresh()

    def add_action(self, action, name):
        """Un pulsante con la sola freccia, grande e sempre in vista, che segue l'azione del menu (attivo o no). Il nome
        e la scorciatoia si leggono passandoci sopra."""
        button = QPushButton(self)
        button.setObjectName('headerclose')
        button.setFixedSize(40, 32)              # misura fissa: non si schiaccia mai, qualunque sia la finestra
        button.setStyleSheet('padding: 0')
        button.setIconSize(QSize(24, 24))
        button.setAutoDefault(False)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.clicked.connect(lambda _checked=False: action.trigger())
        self.__top.insertWidget(self.__top.count() - 1, button)      # prima del conteggio delle righe
        self.__tools.append((button, action, name))
        action.changed.connect(self.__sync_tools)
        self.__sync_tools()
        return button

    def __sync_tools(self):
        for button, action, name in self.__tools:
            text = action.text().replace('&', '')
            keys = action.shortcut().toString()
            button.setAccessibleName(text)
            button.setIcon(QIcon(icons.pixmap(name, palettes.current().TEXT, 24, 1.0 if action.isEnabled() else 0.45)))
            button.setEnabled(action.isEnabled())
            button.setToolTip(f'{text} ({keys})' if keys else text)

    def set_title(self, title, files=1):
        """title: nome del file in mostra (None se non c'e' nulla di aperto); files: quanti file sono aperti."""
        self.__title = title
        self.__files = files
        self.refresh()

    def set_counts(self, translated, validated, progress, unvalidated):
        self.__counts = (translated, validated, progress, unvalidated)
        self.refresh()

    def refresh(self):
        translated, validated, progress, unvalidated = self.__counts
        total = sum(self.__counts)
        done = translated + validated

        self.btn_close.setVisible(self.__title is not None)
        self.__sync_tools()
        self.btn_close.setToolTip(interface.text('MainWindow', 'Close'))

        if self.__title is None:
            self.lbl_title.setText(interface.text('MainWindow', 'No file open'))
            self.lbl_counts.setText('')
            self.progress.setValue(0)
            return

        title = self.__title
        if self.__files > 1:
            title = interface.text('MainWindow', '{} files open').format(self.__files)
        self.lbl_title.setText(title)
        self.lbl_title.setToolTip(self.__title)

        percent = (100.0 * done / total) if total else 0.0
        self.lbl_counts.setText(interface.text('MainWindow', '{} of {} strings ({}%)').format(done, total, round(percent)))
        self.progress.setValue(int(1000 * done / total) if total else 0)
