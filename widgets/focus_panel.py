# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from widgets.editor import QTextEditor

from singletons.interface import interface
from singletons.rule_issues import rule_issues
from themes import palettes
from utils.functions import text_to_edit, text_to_stbl


class QFocusPanel(QFrame):
    """Vista focus: una frase alla volta, con originale, traduzione e i pulsanti per andare avanti."""

    validate_clicked = Signal(str, str)     # testo della traduzione, commento
    previous_clicked = Signal()
    skip_clicked = Signal()
    propose_clicked = Signal()
    full_editor_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName('focuspanel')

        self.__item = None
        self.__text_on_open = ''

        self.lbl_original = QLabel(self)
        self.lbl_original.setObjectName('muted')
        self.txt_original = QTextEditor()
        self.txt_original.setReadOnly(True)

        self.lbl_original_diff = QLabel(self)
        self.lbl_original_diff.setObjectName('muted')
        self.txt_original_diff = QTextEditor()
        self.txt_original_diff.setReadOnly(True)
        self.txt_original_diff.setMaximumHeight(80)

        self.lbl_translate = QLabel(self)
        self.lbl_translate.setObjectName('muted')
        self.txt_translate = QTextEditor()

        self.txt_comment = QLineEdit(self)

        self.lbl_status = QLabel(self)
        self.lbl_status.setWordWrap(True)

        self.btn_previous = QPushButton(self)
        self.btn_skip = QPushButton(self)
        self.btn_propose = QPushButton(self)
        self.btn_full = QPushButton(self)
        self.btn_validate = QPushButton(self)
        self.btn_validate.setDefault(True)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(self.btn_previous)
        buttons.addWidget(self.btn_skip)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_propose)
        buttons.addWidget(self.btn_full)
        buttons.addWidget(self.btn_validate)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 6, 2, 0)
        layout.setSpacing(6)
        layout.addWidget(self.lbl_original)
        layout.addWidget(self.txt_original, 2)
        layout.addWidget(self.lbl_original_diff)
        layout.addWidget(self.txt_original_diff)
        layout.addWidget(self.lbl_translate)
        layout.addWidget(self.txt_translate, 3)
        layout.addWidget(self.txt_comment)
        layout.addWidget(self.lbl_status)
        layout.addLayout(buttons)

        self.btn_validate.clicked.connect(self.__validate)
        self.btn_previous.clicked.connect(self.previous_clicked)
        self.btn_skip.clicked.connect(self.skip_clicked)
        self.btn_propose.clicked.connect(self.propose_clicked)
        self.btn_full.clicked.connect(self.full_editor_clicked)

        for keys in ('Ctrl+Return', 'Ctrl+Enter'):
            QShortcut(QKeySequence(keys), self, self.__validate, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence('Alt+Left'), self, self.previous_clicked,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence('Alt+Right'), self, self.skip_clicked,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)

        self.retranslate()
        self.set_item(None)

    def retranslate(self):
        self.lbl_original.setText(interface.text('FocusView', 'Original'))
        self.lbl_original_diff.setText(interface.text('FocusView', 'Different original'))
        self.lbl_translate.setText(interface.text('FocusView', 'Translation'))
        self.txt_comment.setPlaceholderText(interface.text('FocusView', 'Comment...'))
        self.btn_previous.setText(interface.text('FocusView', 'Previous'))
        self.btn_previous.setToolTip('Alt+Left')
        self.btn_skip.setText(interface.text('FocusView', 'Skip'))
        self.btn_skip.setToolTip('Alt+Right')
        self.btn_propose.setText(interface.text('FocusView', 'Propose'))
        self.btn_propose.setToolTip(interface.text('FocusView', 'Ask the translation engine for a proposal'))
        self.btn_full.setText(interface.text('FocusView', 'Full editor...'))
        self.btn_validate.setText(interface.text('FocusView', 'Validate and next'))
        self.btn_validate.setToolTip('Ctrl+Enter')

    @property
    def item(self):
        return self.__item

    def set_item(self, item, message=None):
        """Mostra la riga 'item' (None = nessuna riga: il pannello si spegne e mostra 'message' se c'e')."""
        self.__item = item
        enabled = item is not None
        for widget in (self.txt_original, self.txt_translate, self.txt_comment, self.btn_previous, self.btn_skip,
                       self.btn_propose, self.btn_full, self.btn_validate):
            widget.setEnabled(enabled)

        if not enabled:
            self.__text_on_open = ''
            self.txt_original.setPlainText('')
            self.txt_translate.setPlainText('')
            self.txt_comment.setText('')
            self.lbl_original_diff.setVisible(False)
            self.txt_original_diff.setVisible(False)
            self.set_status(message or interface.text('FocusView', 'Select a row to translate it.'))
            return

        self.__text_on_open = item.translate
        self.txt_original.setPlainText(text_to_edit(item.source))
        self.txt_translate.setPlainText(text_to_edit(item.translate))
        self.txt_translate.document().setModified(False)
        self.txt_comment.setText(item.comment or '')

        has_old = bool(item.source_old)
        self.lbl_original_diff.setVisible(has_old)
        self.txt_original_diff.setVisible(has_old)
        if has_old:
            self.txt_original_diff.setPlainText(text_to_edit(item.source_old))

        issue = rule_issues.message(item)
        self.set_status(issue or '', error=bool(issue))

    def set_status(self, text, error=False):
        color = palettes.current().TEXT_ERROR if error else ''
        self.lbl_status.setStyleSheet(f'color: {color};' if color else '')
        self.lbl_status.setText(text)

    def set_translation(self, text):
        """Mette nell'editor il testo proposto (resta da convalidare)."""
        self.txt_translate.setPlainText(text_to_edit(text))

    def text(self):
        return text_to_stbl(self.txt_translate.toPlainText())

    def is_dirty(self):
        return self.__item is not None and self.text() != self.__text_on_open

    def mark_clean(self):
        self.__text_on_open = self.text()

    def focus_editor(self):
        self.txt_translate.setFocus()

    def __validate(self):
        if self.__item is not None:
            self.validate_clicked.emit(self.txt_translate.toPlainText(), self.txt_comment.text())

    def text_on_open(self):
        return self.__text_on_open
