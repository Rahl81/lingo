# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, QObject, Slot
from PySide6.QtWidgets import QApplication, QDialog, QMenu
from PySide6.QtGui import QIcon

from .ui.edit_dialog import Ui_EditDialog

import engines
from windows import mymemory_offer
from themes import palettes

from singletons.config import config
from singletons.interface import interface
from singletons.messages import msg
from singletons.rule_issues import rule_issues
from singletons.signals import color_signals, storage_signals
from singletons.state import app_state
from singletons.translator import translator
from singletons.undo import undo
from utils import app_log
from utils.functions import text_to_edit, text_to_stbl
from utils.constants import *


def commit_translation(item, text, comment, text_on_open):
    """Convalida la traduzione di una riga (finestra di modifica e vista focus fanno la stessa cosa)."""
    undo.wrap(item)
    undo.commit()

    confirmed_as_is = text_to_stbl(text) == text_on_open
    item.translate = text_to_stbl(text)
    item.flag = FLAG_VALIDATED
    item.comment = comment

    item.translate_old = None

    app_state.dictionaries_storage.update(item)
    if confirmed_as_is:
        rule_issues.accept([item])       # OK senza cambiare il testo: i problemi segnalati si considerano visti
    rule_issues.check_item(item)

    color_signals.update.emit()


class EditDialog(QDialog, Ui_EditDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)

        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)

        self.item = None
        self.__text_on_open = ''

        self.tableview.clicked.connect(self.tableview_click)
        self.tableview.customContextMenuRequested.connect(self.generate_item_context_menu)

        self.btn_ok.clicked.connect(self.ok_click)
        self.btn_cancel.clicked.connect(self.cancel_click)

        self.cb_api.currentIndexChanged.connect(self.change_api)

        self.btn_translate.clicked.connect(self.translate_click)

        self.txt_original.selected.connect(self.selection_change)
        self.txt_original_diff.selected.connect(self.selection_change)

        app_state.dictionaries_storage.signals.updated.connect(self.__dictionaries_updated)
        storage_signals.updated.connect(self.__dictionaries_updated)

        self.tableview.set_model()

        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(interface.text('EditWindow', 'Search and Edit'))
        self.btn_translate.setText(interface.text('EditWindow', 'Translate'))
        self.btn_ok.setText(interface.text('EditWindow', 'OK (Ctrl+Enter)'))
        self.lbl_original.setText(interface.text('EditWindow', 'Original text'))
        self.lbl_original_diff.setText(interface.text('EditWindow', 'Different original'))
        self.lbl_translate.setText(interface.text('EditWindow', 'Current translation'))
        self.lbl_translate_diff.setText(interface.text('EditWindow', 'Different translation'))
        self.btn_cancel.setText(interface.text('EditWindow', 'Cancel'))
        self.txt_comment.setPlaceholderText(interface.text('EditWindow', 'Comment...'))

    def showEvent(self, event):
        self.txt_translate.setFocus()

    def keyPressEvent(self, event):
        if event.key() in [Qt.Key.Key_Enter, Qt.Key.Key_Return]:
            if event.modifiers() and Qt.KeyboardModifier.ControlModifier:
                self.ok_click()
        elif event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    @Slot()
    def __dictionaries_updated(self):
        app_state.dictionaries_storage.proxy.process_filter()

    def change_api(self):
        if self.cb_api.currentData():
            config.set_value('api', 'engine', self.cb_api.currentData())

    @Slot(QObject)
    def selection_change(self, sender):
        text = sender.textCursor().selectedText()
        if len(text) >= 3:
            app_state.dictionaries_storage.proxy.filter(text=text)

    def tableview_click(self, index):
        model = self.tableview.model()
        item = model.sourceModel().filtered[model.mapToSource(index).row()]
        if item:
            if index.column() == COLUMN_DICTIONARIES_TRANSLATE:
                text = item[RECORD_DICTIONARY_TRANSLATE]
            else:
                text = item[RECORD_DICTIONARY_SOURCE]
            self.txt_search.setPlainText(text_to_edit(text))

    def prepare(self, item):
        self.item = item
        self.__text_on_open = item.translate

        self.txt_search.setPlainText('')

        self.txt_original.setPlainText(text_to_edit(item.source))
        self.txt_translate.setPlainText(text_to_edit(item.translate))

        self.txt_comment.setText(item.comment)

        engine = config.value('api', 'engine')
        self.cb_api.clear()
        for name in translator.engines:
            self.cb_api.addItem(engines.engine_label(name), name)
        engine_index = self.cb_api.findData(engine)
        self.cb_api.setCurrentIndex(engine_index if engine_index >= 0 else 0)

        if item.source_old:
            self.txt_original_diff.setPlainText(text_to_edit(item.source_old))
            self.txt_original_diff.setVisible(True)
            self.lbl_original_diff.setVisible(True)
        else:
            self.txt_original_diff.setVisible(False)
            self.lbl_original_diff.setVisible(False)

        if item.translate_old:
            self.txt_translate_diff.setPlainText(text_to_edit(item.translate_old))
            self.txt_translate_diff.setVisible(True)
            self.lbl_translate_diff.setVisible(True)
        else:
            self.txt_translate_diff.setVisible(False)
            self.lbl_translate_diff.setVisible(False)

        issues = rule_issues.check_item(item)              # che cosa non va in questa riga si legge subito
        self.show_status(msg('Check the translation: {}', '; '.join(i.message for i in issues)) if issues else '', bool(issues))

        self.txt_resource.setText('Record: STBL - 0x{instance:016x}[0x{id:08x}]'.format(instance=item.resource.instance,
                                                                                        id=item.id))

    def show_status(self, text: str, problem: bool = False):
        self.lbl_status.setStyleSheet(f'color: {palettes.current().TEXT_ERROR};' if problem else '')
        self.lbl_status.setText(text)

    def ok_click(self):
        commit_translation(self.item, self.txt_translate.toPlainText(), self.txt_comment.text(), self.__text_on_open)
        self.close()

    def translate_click(self):
        self.show_status(msg('Translating with {}...', engines.engine_label(self.cb_api.currentData() or 'google')))
        QApplication.processEvents()
        engine = self.cb_api.currentData() or 'google'
        response = translator.translate(engine, self.item.source)
        if response.status_code != 200 and mymemory_offer.possible(engine) and mymemory_offer.ask(self):
            response = translator.translate(mymemory_offer.TO, self.item.source)
        if response.status_code != 200:
            app_log.row_problem(self.item, 'Riga non tradotta', response.text)
        elif response.warnings:
            app_log.row_problem(self.item, 'Riga da rivedere', '; '.join(map(str, response.warnings)))
        if response.status_code == 200:
            self.txt_translate.setPlainText(text_to_edit(response.text))
            self.show_status(msg('Check the translation: {}', '; '.join(response.warnings)) if response.warnings else '', True)
        else:
            self.show_status(response.text, True)

    def cancel_click(self):
        self.close()

    def generate_item_context_menu(self, position):
        index = self.sender().indexAt(position)
        if not index.isValid():
            return

        position.setY(position.y() + 22)

        context_menu = QMenu()

        use_action = context_menu.addAction(QIcon(':/images/validate_2.png'),
                                            interface.text('EditWindow', 'Use this translation'))

        action = context_menu.exec_(self.sender().mapToGlobal(position))
        if action is None:
            return

        if action == use_action:
            item = self.tableview.selected_item()
            self.txt_translate.setPlainText(text_to_edit(item[RECORD_DICTIONARY_TRANSLATE]))
