# -*- coding: utf-8 -*-

from engines import invented
import os
import re
import sys
import pyperclip
import time
from PySide6.QtCore import QItemSelectionModel, Qt, QTimer, QUrl, Slot
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QHeaderView, QMainWindow, QMenu, QMessageBox, QProgressDialog, QPushButton
from PySide6.QtGui import QAction, QDesktopServices, QIcon

from .ui.main_window import Ui_MainWindow

from .edit_dialog import EditDialog
from .consistency_dialog import ConsistencyDialog
from windows import needed_dialog, put_in_game, script_glue, teach_dialog
from windows.chat_dialog import ChatDialog
from windows.first_mod import FirstModMixin
from windows.data_dialog import DataDialog
from .glossary_dialog import GlossaryDialog
from .review_dialog import ReviewDialog
from .options_dialog import OptionsDialog
from .replace_dialog import ReplaceDialog
from .export_dialog import ExportDialog
from .import_dialog import ImportDialog
from .guide_dialog import GuideDialog
from .help_dialog import HelpDialog
from themes import palettes
from .scan_dialog import ScanDialog
from .translation_update_dialog import TranslationUpdateDialog
from .about_dialog import AboutDialog
from .privacy_dialog import PrivacyDialog
from .assistant_glue import AssistantMixin
from .update_glue import UpdateMixin
from .translate_dialog import TranslateDialog
from .edit_dialog import commit_translation

from engines import backup, prompt
from singletons.config import config
from utils import app_log, game_guard, icons, mod_scan
from utils.app_log import log
from singletons.interface import interface
from singletons.messages import msg
from singletons.translator import translator
from singletons.rule_issues import rule_issues
from singletons.signals import progress_signals, window_signals
from singletons.state import app_state
from engines.http import cancel_event
from storages.recovery import KEEP_DAYS, orphans, recovery, row_key
from singletons.undo import undo
from utils.functions import open_supported, open_xml, save_package, save_xml
from utils.constants import *


def clean_name(key):
    """Nome del file senza il prefisso [codice] che il programma mette davanti alle chiavi."""
    return re.sub(r'^\[[0-9a-fA-F]+\]\s*', '', os.path.basename(str(key))) if key else ''


class ColumnAction(QAction):

    def __init__(self, parent=None, text=None, index=0) -> None:
        super().__init__(parent)

        self.main_window = parent

        self.setCheckable(True)

        self.__text = text
        self.__index = index

        name = self.config_name
        self.__checked = config.value('view', name) if name else False

        self.setChecked(self.__checked)

        self.triggered.connect(self.clicked)

    def retranslate(self):
        self.setText(interface.text('MainTableView', self.__text))

    @property
    def config_name(self):
        if self.__index == COLUMN_MAIN_ID:
            return 'id'
        elif self.__index == COLUMN_MAIN_INSTANCE:
            return 'instance'
        elif self.__index == COLUMN_MAIN_GROUP:
            return 'group'
        elif self.__index == COLUMN_MAIN_SOURCE:
            return 'source'
        elif self.__index == COLUMN_MAIN_COMMENT:
            return 'comment'
        return None

    def clicked(self):
        self.__checked = not self.__checked
        self.setChecked(self.__checked)
        self.main_window.tableview.setColumnHidden(self.__index, not self.__checked)
        name = self.config_name
        if name:
            config.set_value('view', name, self.__checked)


class MainWindow(AssistantMixin, FirstModMixin, UpdateMixin, QMainWindow, Ui_MainWindow):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)

        self.setAcceptDrops(True)

        self.tableview.doubleClicked.connect(self.edit_string)
        self.tableview.customContextMenuRequested.connect(self.generate_item_context_menu)

        self.action_load_file.triggered.connect(self.load_file)
        self.action_add_file.triggered.connect(self.add_file)
        self.action_save.triggered.connect(self.save)
        self.action_save_as.triggered.connect(self.save_as)
        self.action_put_in_game.triggered.connect(lambda: put_in_game.run(self))
        self.action_finalize.triggered.connect(self.finalize)
        self.action_finalize_as.triggered.connect(self.finalize_as)
        self.action_load_bundle.triggered.connect(self.load_bundle)
        self.action_save_bundle.triggered.connect(self.save_bundle)
        self.action_import_translation.triggered.connect(self.import_translation)
        self.action_import_data = QAction(self)
        self.action_export_data = QAction(self)
        self.menu_file.insertAction(self.action_export_log, self.action_import_data)
        self.menu_file.insertAction(self.action_export_log, self.action_export_data)
        self.action_import_data.triggered.connect(lambda: self.show_data_dialog(True))
        self.action_export_data.triggered.connect(lambda: self.show_data_dialog(False))
        self.action_save_script = QAction(self)
        self.action_save_script.setEnabled(False)
        self.action_save_script.setText(interface.text('Script', 'Save the translated script') + '...')
        self.menu_file.insertAction(self.action_export_log, self.action_save_script)
        self.action_save_script.triggered.connect(lambda: script_glue.save(self))
        self.action_needed_files = QAction(self)
        self.action_needed_files.setText(interface.text('Needed', 'Which files do I need to translate?') + '...')
        self.menu_file.insertAction(self.action_export_log, self.action_needed_files)
        self.action_needed_files.triggered.connect(lambda: needed_dialog.NeededDialog(self).exec())
        self.action_scan_mods.triggered.connect(self.show_scan)
        self.action_export_log.triggered.connect(self.export_log)
        for action in self.menuBar().findChildren(QAction):
            if action.text() and not action.menu():
                action.triggered.connect(lambda _checked=False, a=action: log.info('Menu: %s', a.text().replace('&', '')))
        self.action_open_log_folder.triggered.connect(self.open_log_folder)
        self.action_export_stbl.triggered.connect(self.export_translation_stbl)
        self.action_export_xml.triggered.connect(self.export_translation_xml)
        self.action_export_xml_dp.triggered.connect(self.export_translation_xml_dp)
        self.action_export_json_s4s.triggered.connect(self.export_translation_json_s4s)
        self.action_export_binary_s4s.triggered.connect(self.export_translation_binary_s4s)
        self.action_save_dictionary.triggered.connect(self.save_dictionary)
        self.action_close.triggered.connect(self.close_package)
        self.action_exit.triggered.connect(lambda: self.close())       # come la X: prima chiede se salvare

        self.action_replace.triggered.connect(self.replace)
        self.action_translate_from_dictionaries.triggered.connect(self.translate_from_dict)
        self.action_validate_all_translations.triggered.connect(self.validate_2_all)
        self.action_reset_all_translations.triggered.connect(self.validate_0_all)
        self.action_translate.triggered.connect(self.batch_translate)
        self.action_check_translations.triggered.connect(self.check_translations)
        self.action_consistency.triggered.connect(self.show_consistency)
        self.action_ai_review.triggered.connect(self.show_review)
        self.action_chat.triggered.connect(self.show_chat)
        self.action_undo.triggered.connect(self.undo_restore)
        self.action_redo.triggered.connect(self.redo_restore)

        self.action_focus.triggered.connect(self.focus_toggle)
        self.action_menubar.triggered.connect(self.menubar_toggle)
        self.sidebar.wide_toggled.connect(lambda wide: config.set_value('view', 'sidebar_wide', wide))
        self.action_focus.setChecked(bool(config.value('view', 'focus')))
        self.action_colorbar.triggered.connect(self.colorbar_toggle)
        self.action_colorbar.setChecked(config.value('view', 'colorbar'))

        self.action_options.triggered.connect(self.options)
        self.action_glossary.triggered.connect(self.edit_glossary)
        self.action_group_original.triggered.connect(self.group_original)
        self.action_group_highbit.triggered.connect(self.group_highbit)
        self.action_group_lowbit.triggered.connect(self.group_lowbit)

        self.action_group_original.setChecked(config.value('group', 'original'))
        self.action_group_highbit.setChecked(config.value('group', 'highbit'))
        self.action_group_lowbit.setChecked(config.value('group', 'lowbit'))

        self.action_about_qt.triggered.connect(self.about_qt)
        self.action_about.triggered.connect(self.show_about)
        self.action_privacy.triggered.connect(self.show_privacy)
        self.action_guide.triggered.connect(self.show_guide)
        self.action_help.triggered.connect(self.show_help)
        self.action_guide.setShortcut('F1')

        self.action_num_standart.triggered.connect(self.num_standart)
        self.action_num_source.triggered.connect(self.num_source)
        self.action_num_xml_dp.triggered.connect(self.num_xml_dp)

        self.toolbar.cb_search.currentIndexChanged.connect(self.search_where_changed)
        self.toolbar.filter_validate_0.triggered.connect(self.filter_timer_trigger)
        self.toolbar.filter_validate_1.triggered.connect(self.filter_timer_trigger)
        self.toolbar.filter_validate_2.triggered.connect(self.filter_timer_trigger)
        self.toolbar.filter_validate_3.triggered.connect(self.filter_timer_trigger)
        self.toolbar.filter_validate_4.triggered.connect(lambda on: self.exclusive_filter(on, self.toolbar.filter_issues))
        self.toolbar.filter_issues.triggered.connect(lambda on: self.exclusive_filter(on, self.toolbar.filter_validate_4))
        self.filterbar.show_all_clicked.connect(self.show_all_rows)
        self.colorbar.counts.connect(lambda *_: self.refresh_issues())      # dopo ogni modifica alle righe
        self.toolbar.edt_search.textChanged.connect(self.search_timer_trigger)
        self.toolbar.cb_files.currentIndexChanged.connect(self.change_file)
        self.toolbar.cb_instances.currentIndexChanged.connect(self.change_instance)

        self.edit_dialog = EditDialog()
        self.replace_dialog = ReplaceDialog()
        self.export_dialog = ExportDialog(self)
        self.import_dialog = ImportDialog()
        self.guide_dialog = GuideDialog(self)
        self.help_dialog = None                  # si crea la prima volta che serve
        self.scan_dialog = ScanDialog()          # senza genitore: può andare dietro alla finestra principale e ridursi a icona
        self.scan_dialog.open_requested.connect(self.open_from_scan)
        self.scan_dialog.open_in_front.connect(self.open_in_front)
        self.scan_dialog.update_requested.connect(self.update_translations)
        self.about_dialog = AboutDialog(self)
        self.privacy_dialog = PrivacyDialog(self)
        self.translate_dialog = TranslateDialog()

        self.tableview.set_model()
        self.edit_dialog.tableview.set_model()

        self.sidebar.set_wide(bool(config.value('view', 'sidebar_wide')))
        self.menubar_apply()

        self.__focus_item = None
        self.focuspanel.validate_clicked.connect(self.focus_validate)
        self.focuspanel.previous_clicked.connect(lambda: self.focus_move(-1))
        self.focuspanel.skip_clicked.connect(lambda: self.focus_move(1))
        self.focuspanel.propose_clicked.connect(self.focus_propose)
        self.focuspanel.full_editor_clicked.connect(self.focus_full_editor)
        self.tableview.selectionModel().selectionChanged.connect(lambda *_: self.focus_sync())
        self.focus_apply()

        self.num_change()

        self.action_column = [
            ColumnAction(self, 'ID', COLUMN_MAIN_ID),
            ColumnAction(self, 'Instance', COLUMN_MAIN_INSTANCE),
            ColumnAction(self, 'Group', COLUMN_MAIN_GROUP),
            ColumnAction(self, 'Original', COLUMN_MAIN_SOURCE),
            ColumnAction(self, 'Comment', COLUMN_MAIN_COMMENT),
        ]

        for col in self.action_column:
            self.menu_view.insertAction(self.action_insert, col)
        self.menu_view.insertSeparator(self.action_insert)

        self.menu_view.removeAction(self.action_insert)
        self.action_insert = None

        self.filter_timer = QTimer()
        self.filter_timer.setSingleShot(True)
        self.filter_timer.timeout.connect(lambda: self.update_proxy())

        progress_signals.initiate.connect(self.__initiate_progress)
        progress_signals.increment.connect(self.__increment_progress)
        progress_signals.finished.connect(self.__finished_progress)

        window_signals.message.connect(self.__message)

        undo.signals.updated.connect(self.__undo_updated)
        undo.signals.restored.connect(self.__undo_restored)

        app_state.packages_storage.signals.loaded.connect(self.__packages_loaded)
        app_state.packages_storage.signals.closed.connect(self.__packages_closed)
        app_state.packages_storage.signals.cleared.connect(self.__packages_cleared)

        self.assistant_setup()
        self.first_mod_setup()
        self.update_setup()
        self.retranslate()

    def retranslate(self):
        self.action_load_file.setText(interface.text('MainWindow', 'Load file...'))
        self.action_save_as.setText(interface.text('MainWindow', 'Save as...'))
        self.action_close.setText(interface.text('MainWindow', 'Close'))
        self.action_save.setText(interface.text('MainWindow', 'Save'))
        self.action_save_dictionary.setText(interface.text('MainWindow', 'Save dictionary'))
        self.action_replace.setText(interface.text('MainWindow', 'Search and replace...'))
        self.action_validate_all_translations.setText(interface.text('MainWindow', 'Validate all translations'))
        self.action_reset_all_translations.setText(interface.text('MainWindow', 'Reset all translations'))
        self.action_exit.setText(interface.text('MainWindow', 'Exit'))
        self.action_add_file.setText(interface.text('MainWindow', 'Add file...'))
        self.action_undo.setText(interface.text('MainWindow', 'Undo'))
        self.action_redo.setText(interface.text('MainWindow', 'Redo'))
        self.action_help.setText(interface.text('MainWindow', 'Help') + '...')
        self.action_guide.setText(interface.text('MainWindow', 'User guide...'))
        self.action_scan_mods.setText(interface.text('MainWindow', 'Scan mods folder...'))
        self.action_export_log.setText(interface.text('MainWindow', 'Export the log...'))
        self.action_open_log_folder.setText(interface.text('MainWindow', 'Open the log folder'))
        self.action_about.setText(interface.text('MainWindow', 'About...'))
        self.action_privacy.setText(interface.text('Privacy', 'Privacy notice...'))
        self.update_retranslate()
        self.action_about_qt.setText(interface.text('MainWindow', 'About Qt...'))
        self.action_options.setText(interface.text('MainWindow', 'Options...'))
        self.action_glossary.setText(interface.text('MainWindow', 'Glossary...'))
        self.action_export_xml.setText(interface.text('MainWindow', 'To XML...'))
        self.action_translate_from_dictionaries.setText(interface.text('MainWindow', 'Translate from dictionaries'))
        self.action_translate.setText(interface.text('MainWindow', 'Batch translate...'))
        self.action_check_translations.setText(interface.text('MainWindow', 'Check translations'))
        self.action_consistency.setText(interface.text('MainWindow', 'Dictionary inconsistencies...'))
        self.action_ai_review.setText(interface.text('MainWindow', 'AI review...'))
        self.action_put_in_game.setText(interface.text('PutInGame', 'Put it in the game') + '...')
        if hasattr(self, 'action_save_script'):
            self.action_save_script.setText(interface.text('Script', 'Save the translated script') + '...')
        if hasattr(self, 'action_needed_files'):
            self.action_needed_files.setText(interface.text('Needed', 'Which files do I need to translate?') + '...')
        self.action_finalize.setText(interface.text('MainWindow', 'Finalize package'))
        self.action_finalize_as.setText(interface.text('MainWindow', 'Finalize package as...'))
        self.action_export_xml_dp.setText(interface.text('MainWindow', 'To XML (Deaderpool\'s STBL editor)...'))
        self.action_export_json_s4s.setText(interface.text('MainWindow', 'To JSON (Sims 4 Studio format)...'))
        self.action_export_binary_s4s.setText(interface.text('MainWindow', 'To Binary (Sims 4 Studio format)...'))
        self.action_group_original.setText(interface.text('MainWindow', 'Use original group'))
        self.action_group_highbit.setText(interface.text('MainWindow', 'Use high-bit'))
        self.action_export_stbl.setText(interface.text('MainWindow', 'To STBL...'))
        self.action_group_lowbit.setText(interface.text('MainWindow', 'Use low-bit'))
        self.action_import_translation.setText(interface.text('MainWindow', 'Import translation...'))
        self.action_import_data.setText(interface.text('DataTransfer', 'Import data...'))
        self.action_export_data.setText(interface.text('DataTransfer', 'Export data...'))
        self.action_save_bundle.setText(interface.text('MainWindow', 'Save bundle...'))
        self.action_load_bundle.setText(interface.text('MainWindow', 'Load bundle...'))
        self.action_num_standart.setText(interface.text('MainWindow', 'Standart'))
        self.action_num_source.setText(interface.text('MainWindow', 'From the source file'))
        self.action_num_xml.setText(interface.text('MainWindow', 'XML format'))
        self.action_num_xml_dp.setText(interface.text('MainWindow', 'XML format (Deaderpool\'s STBL editor)'))
        self.action_colorbar.setText(interface.text('MainWindow', 'Color visualization'))
        self.action_focus.setText(interface.text('MainWindow', 'Focus view'))
        self.action_chat.setText(interface.text('ChatDialog', 'Translate with the DeepSeek chat...'))
        self.assistant_retranslate()
        self.first_mod_retranslate()
        self.focuspanel.retranslate()
        self.menu_file.setTitle(interface.text('MainWindow', 'File'))
        self.menu_export_translation.setTitle(interface.text('MainWindow', 'Export translation'))
        self.menu_translation.setTitle(interface.text('MainWindow', 'Translation'))
        self.menu_view.setTitle(interface.text('MainWindow', 'View'))
        self.menu_numeration.setTitle(interface.text('MainWindow', 'Numeration'))
        self.menu_options.setTitle(interface.text('MainWindow', 'Options'))
        self.menu_group.setTitle(interface.text('MainWindow', 'Group'))
        self.menu_help.setTitle(interface.text('MainWindow', 'Help'))
        self.menu_all.setTitle(interface.text('MainWindow', 'Menu'))
        self.action_menubar.setText(interface.text('MainWindow', 'Menu bar'))
        self.sidebar.toggle_texts = (interface.text('MainWindow', 'Expand sidebar'),
                                     interface.text('MainWindow', 'Collapse sidebar'))
        self.sidebar.refresh()

        for col in self.action_column:
            col.retranslate()

    def showEvent(self, event):
        app_state.set_tableview(self.tableview)
        app_state.set_monospace(self.monospace)
        self.first_mod_start()             # prima del saluto di Lingo, che segna 'gia' presentato'
        self.assistant_start()
        self.update_start()

    def open_from_windows(self, files: list) -> bool:
        """File arrivati da "Apri con Lingo". False se adesso c'e' una finestra di dialogo aperta (si riprova)."""
        if not self.isVisible():
            return False
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        if QApplication.activeModalWidget() is not None:
            return False
        if self.check_modified(True):              # con modifiche non salvate chiede, come trascinando un file
            self.load(files)
        return True

    def dragEnterEvent(self, event):
        event.setAccepted(False)
        filename = event.mimeData().text().lower()
        if filename.endswith('.package') or filename.endswith('.stbl') or filename.endswith('.xml') or filename.endswith('.json') or filename.endswith('.binary') or filename.endswith('.ts4script'):
            event.setAccepted(True)

    def dragMoveEvent(self, event):
        super().dragMoveEvent(event)

    def dropEvent(self, event):
        if self.check_modified(True):
            self.load(event.mimeData().text().replace('file:///', ''))

    def safety_copy(self) -> None:
        """Alla chiusura: copia di dizionari, glossario, regole e impostazioni nella cartella scelta."""
        if not backup.folder():
            return
        box = QProgressDialog(interface.text('Backup', 'Saving the safety copy...'), '', 0, 0, self)
        box.setCancelButton(None)
        box.setWindowModality(Qt.WindowModality.WindowModal)
        box.setMinimumDuration(0)
        box.show()
        QApplication.processEvents()
        backup.run()
        box.close()

    def closeEvent(self, event):
        undo.commit()                      # con una traduzione in corso le righe gia' pronte contano come modifiche
        if self.check_modified(True):
            if self.translate_dialog.busy:
                cancel_event.set()
            recovery.finish()
            config.save()
            self.safety_copy()
            if self.help_dialog is not None:
                self.help_dialog.close()
            self.scan_dialog.close_check()
            self.scan_dialog.close()       # senza genitore non si chiuderebbe da sola con il programma
            event.accept()
        else:
            event.ignore()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F1:
            if event.modifiers() and Qt.KeyboardModifier.ControlModifier:
                self.validate_2_all()
            else:
                self.validate_2()

        elif event.key() == Qt.Key.Key_F2:
            self.validate_1()

        elif event.key() == Qt.Key.Key_F4:
            if event.modifiers() and Qt.KeyboardModifier.ControlModifier:
                self.validate_0_all()
            else:
                self.validate_0()

        elif event.key() == Qt.Key.Key_C and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.copy()

        elif event.key() == Qt.Key.Key_V and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.paste()

        elif event.key() in [Qt.Key.Key_Enter, Qt.Key.Key_Return]:
            self.edit_string()

        elif event.key() == Qt.Key.Key_O and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.open_file()

        elif event.key() == Qt.Key.Key_S and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.save()

        elif event.key() == Qt.Key.Key_R and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.replace()

        elif event.key() == Qt.Key.Key_Z and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.undo_restore()

        elif event.key() == Qt.Key.Key_Y and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.redo_restore()

        elif event.key() == Qt.Key.Key_T and event.modifiers() and Qt.KeyboardModifier.ControlModifier:
            self.translate()

        else:
            super().keyPressEvent(event)

    def search_where_changed(self):
        if self.toolbar.edt_search.text():
            self.filter_timer_trigger()

    def update_current_file(self):
        key = None
        if self.toolbar.cb_files.currentIndex() > 0:
            key = self.toolbar.cb_files.currentText()
        elif self.toolbar.cb_files.count() == 2:
            key = self.toolbar.cb_files.itemText(1)
        app_state.set_current_package(key)

    def update_current_instance(self):
        instance = None
        if self.toolbar.cb_instances.currentIndex() > 0:
            instance = self.toolbar.cb_instances.currentText()
        elif self.toolbar.cb_instances.count() == 2:
            instance = self.toolbar.cb_instances.itemText(1)
        app_state.set_current_instance(int(instance, 16) if instance else 0)

    def build_instances_list(self):
        self.toolbar.cb_instances.blockSignals(True)
        self.toolbar.cb_instances.clear()
        self.toolbar.cb_instances.addItem(interface.text('ToolBar', '-- All instances --'))
        if app_state.current_package:
            package = app_state.packages_storage.find(app_state.current_package)
            self.toolbar.cb_instances.addItems(package.instances)
        self.toolbar.cb_instances.blockSignals(False)

    def change_file(self):
        self.update_current_file()
        self.build_instances_list()
        self.update_current_instance()
        self.colorbar.resfesh()
        self.update_header()
        self.filter_timer_trigger()

    def change_instance(self):
        self.update_current_instance()
        self.colorbar.resfesh()
        self.filter_timer_trigger()

    def search_timer_trigger(self):
        self.filter_timer.start(250)

    def filter_timer_trigger(self):
        self.filter_timer.start(90)

    def exclusive_filter(self, on, other):
        """'Segnalate' e 'Stringhe diverse' si accendono uno alla volta."""
        if on:
            other.setChecked(False)
        self.filter_timer_trigger()

    def show_all_rows(self):
        """Spegne ogni filtro e svuota la ricerca (il file e l'istanza scelti restano)."""
        toolbar = self.toolbar
        toolbar.edt_search.clear()
        toolbar.cb_search.setCurrentIndex(0)
        toolbar.filter_issues.setChecked(False)
        toolbar.filter_validate_4.setChecked(False)
        for action in (toolbar.filter_validate_0, toolbar.filter_validate_1,
                       toolbar.filter_validate_2, toolbar.filter_validate_3):
            action.setChecked(True)
        self.refilter()

    def show_flagged_rows(self):
        self.toolbar.filter_validate_4.setChecked(False)
        self.toolbar.edt_search.clear()
        self.toolbar.filter_issues.setChecked(True)
        self.update_proxy()

    def refresh_issues(self):
        """Aggiorna il numero delle righe segnalate e, se si vedono solo quelle, toglie le righe appena corrette."""
        storage = app_state.packages_storage
        count = rule_issues.recheck(storage.items())
        self.toolbar.set_issue_count(count)
        self.tableview.viewport().update()
        if not self.toolbar.filter_issues.isChecked():
            return
        if not count:
            self.toolbar.filter_issues.setChecked(False)
            self.refilter(interface.text('FilterBar', 'No flagged rows left: here are all the rows again.'))
        elif [i for i in storage.model.items if storage.proxy.check_filter(i)] != storage.model.filtered:
            self.refilter()

    def refilter(self, notice=''):
        """Rifà il filtro tenendo la riga scelta (o quella che ne ha preso il posto)."""
        table, model = self.tableview, app_state.packages_storage.model
        chosen = {id(i) for i in table.selected_items()}
        rows = [r.row() for r in table.selectionModel().selectedRows()]
        scroll = table.verticalScrollBar().value()
        self.update_proxy(notice)
        table.verticalScrollBar().setValue(scroll)
        if not rows or not model.filtered:
            return
        kept = [n for n, i in enumerate(model.filtered) if id(i) in chosen] or [min(rows[0], len(model.filtered) - 1)]
        table.selectRow(kept[0])
        for n in kept[1:]:
            table.selectionModel().select(table.model().index(n, COLUMN_MAIN_INDEX),
                                          QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)

    def update_proxy(self, notice=''):
        # "Stringhe diverse" e "Segnalate" mostrano da soli le loro righe, qualunque sia il loro stato: i quattro
        # filtri di stato vengono ignorati (e disattivati) finche' uno dei due e' acceso.
        rows = app_state.packages_storage.items()
        if rows and self.toolbar.filter_validate_4.isChecked() and not any(i.source_old or i.translate_old for i in rows):
            self.toolbar.filter_validate_4.setChecked(False)
            notice = interface.text('FilterBar', 'There are no different strings: no original has changed since your '
                                                 'dictionary and no imported translation differs from yours.')
        if rows and self.toolbar.filter_issues.isChecked() and not any(rule_issues.get(i) for i in rows):
            self.toolbar.filter_issues.setChecked(False)
            notice = interface.text('FilterBar', 'There are no flagged rows. Use "{}" to look for problems.').format(
                interface.text('MainWindow', 'Check translations'))

        flagged = self.toolbar.filter_issues.isChecked()
        different = self.toolbar.filter_validate_4.isChecked() and not flagged
        for action in (self.toolbar.filter_validate_0, self.toolbar.filter_validate_1,
                       self.toolbar.filter_validate_2, self.toolbar.filter_validate_3):
            action.setEnabled(not different and not flagged)

        flags = []
        if not different and not flagged:
            if not self.toolbar.filter_validate_0.isChecked():
                flags.append(FLAG_UNVALIDATED)
            if not self.toolbar.filter_validate_1.isChecked():
                flags.append(FLAG_PROGRESS)
                flags.append(FLAG_REPLACED)
            if not self.toolbar.filter_validate_2.isChecked():
                flags.append(FLAG_VALIDATED)
            if not self.toolbar.filter_validate_3.isChecked():
                flags.append(FLAG_TRANSLATED)

        cb_instances = self.toolbar.cb_instances
        cb_files = self.toolbar.cb_files
        storage = app_state.packages_storage
        storage.proxy.filter(package=cb_files.currentText() if cb_files.currentIndex() > 0 else None,
                             instance=cb_instances.currentText() if cb_instances.currentIndex() > 0 else 0,
                             text=self.toolbar.edt_search.text(),
                             mode=self.toolbar.cb_search.mode,
                             flags=flags,
                             different=different,
                             flagged=flagged)

        shown = len(storage.model.filtered)
        if notice:
            self.filterbar.show_notice(notice)
        elif rows and not shown:
            self.filterbar.show_filter(interface.text('FilterBar', 'No row matches the active filters.'))
        elif rows and flagged:
            self.filterbar.show_filter(interface.text('FilterBar', 'Showing only the flagged rows: {} of {}.')
                                       .format(shown, len(rows)))
        elif rows and different:
            self.filterbar.show_filter(interface.text('FilterBar', 'Showing only the different strings: {} of {}.')
                                       .format(shown, len(rows)))
        else:
            self.filterbar.setVisible(False)

    def set_state_menu(self):
        state = app_state.packages_storage.enabled

        self.action_import_translation.setEnabled(state)
        self.menu_export_translation.setEnabled(state)

        self.action_add_file.setEnabled(state)
        self.action_save.setEnabled(state)
        self.action_save_as.setEnabled(state)
        self.action_save_bundle.setEnabled(app_state.packages_storage.multiplied)
        self.action_save_dictionary.setEnabled(state)
        self.action_close.setEnabled(state)
        self.action_replace.setEnabled(state)
        self.action_translate_from_dictionaries.setEnabled(state)
        self.action_validate_all_translations.setEnabled(state)
        self.action_reset_all_translations.setEnabled(state)
        self.action_translate.setEnabled(state)
        self.action_check_translations.setEnabled(state)
        self.action_ai_review.setEnabled(state)
        self.action_chat.setEnabled(state)

        one = state and (not app_state.packages_storage.multiplied or script_glue.main_package() is not None)
        self.action_put_in_game.setEnabled(one)
        self.action_finalize.setEnabled(one)
        self.action_finalize_as.setEnabled(one)
        self.action_save_script.setEnabled(bool(app_state.packages_storage.scripts))

        self.colorbar.resfesh()
        self.colorbar.setVisible(config.value('view', 'colorbar') and state)
        self.update_header()

    def update_header(self):
        """Nome del file (o 'N file aperti') nell'intestazione sopra la tabella."""
        storage = app_state.packages_storage
        if not storage.enabled:
            self.headerbar.set_title(None)
            return
        files = max(0, self.toolbar.cb_files.count() - 1)
        key = app_state.current_package
        if not key and files == 1:
            key = self.toolbar.cb_files.itemText(1)
        if files > 1 and not key:
            self.headerbar.set_title(interface.text('MainWindow', '{} files open').format(files), files)
        else:
            self.headerbar.set_title(clean_name(key), 1)

    def check_modified(self, multi: bool = False):
        if not script_glue.confirm_pending(self):      # ogni chiamata porta a chiudere tutti i file
            return False
        package = app_state.packages_storage.current_package
        if multi and app_state.packages_storage.modified or not multi and package and package.modified:
            flags = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel

            response = QMessageBox.question(self,
                                            self.windowTitle(),
                                            interface.text('Messages', 'Save dictionary for modified packages?'),
                                            flags,
                                            QMessageBox.StandardButton.NoButton)

            if response == QMessageBox.StandardButton.Yes:
                app_state.dictionaries_storage.save(multi=multi)

            return response != QMessageBox.StandardButton.Cancel

        return True

    @staticmethod
    def load(filename: str, added: bool = False, existing: dict = None):
        if filename:
            if not app_state.dictionaries_storage.loaded:
                app_state.dictionaries_storage.load()
            app_state.packages_storage.load(filename, added, existing)
            script_glue.offer(filename if isinstance(filename, list) else [filename])
            script_glue.first_time()

    def open_file(self, added: bool = False):
        filename = open_supported(True)
        if filename and (added or self.check_modified(True)):
            self.load(filename, added)

    def load_file(self):
        self.open_file()

    def add_file(self):
        self.open_file(True)

    def import_translation(self):
        filename = open_supported()
        if filename:
            found = False

            if filename.lower().endswith('.xml'):
                found = app_state.packages_storage.check_xml(filename)
            elif filename.lower().endswith('.stbl'):
                found = app_state.packages_storage.check_stbl(filename)
            elif filename.lower().endswith('.package'):
                found = app_state.packages_storage.check_package(filename)
            elif filename.lower().endswith('.json'):
                found = app_state.packages_storage.check_json(filename)
            elif filename.lower().endswith('.binary'):
                found = app_state.packages_storage.check_binary(filename)

            if found:
                self.import_dialog.filename = filename
                self.import_dialog.exec()
            else:
                QMessageBox.information(self, self.windowTitle(),
                                        interface.text('Messages', 'Not found text records in this file!'))

    def export_translation_stbl(self):
        self.export_dialog.stbl()

    def export_translation_xml(self):
        self.export_dialog.xml()

    def export_translation_xml_dp(self):
        self.export_dialog.xml_dp()

    def export_translation_json_s4s(self):
        self.export_dialog.json_s4s()

    def export_translation_binary_s4s(self):
        self.export_dialog.binary_s4s()

    def translate_from_dict(self):
        for item in app_state.packages_storage.items():
            if item.flag == FLAG_UNVALIDATED:
                translated = app_state.dictionaries_storage.search(source=item.source)
                if translated:
                    undo.wrap(item)
                    item.translate = translated[0]
                    item.flag = FLAG_PROGRESS if len(translated) > 1 or invented.fake_sim(item.source, item.translate) \
                        else FLAG_TRANSLATED

        rule_issues.check_items(app_state.packages_storage.items())
        self.colorbar.resfesh()
        self.tableview.refresh()

        undo.commit()

    def batch_translate(self):
        self.translate_dialog.exec()

    def check_translations(self):
        """Corregge ciò che è certo (tag di genere...) e segnala il resto colorando la colonna Traduzione."""
        items = [i for i in app_state.packages_storage.items() if rule_issues.is_checkable(i)]

        if not items:
            QMessageBox.information(self, self.windowTitle(),
                                    interface.text('Messages', 'Nothing to check: there are no translated strings.'))
            return

        fixed = rule_issues.fix_items(items, on_change=undo.wrap)
        undo.commit()
        errors, warnings = rule_issues.check_items(items)

        self.colorbar.resfesh()
        self.tableview.refresh()
        self.refresh_issues()

        details = []
        for item in items:
            if rule_issues.get(item):
                preview = item.source[:50] + ('...' if len(item.source) > 50 else '')
                details.append(f'{item.id_hex}  "{preview}"\n' + rule_issues.message(item))

        text = interface.text('Messages', 'Check completed.\n\nChecked: {}\nCorrected automatically: {}\n'
                                          'With errors: {}\nWith warnings: {}').format(len(items), fixed, errors, warnings)
        if errors or warnings:
            text += '\n\n' + interface.text('Messages', 'The cells to review are coloured; hover over one to see the problem.')
        else:
            text += '\n\n' + interface.text('Messages', 'No problems found.')

        problems = prompt.problems()
        if problems:
            text += '\n\n' + '\n'.join(problems)

        box = QMessageBox(QMessageBox.Icon.Warning if errors or problems else QMessageBox.Icon.Information,
                          self.windowTitle(), text, QMessageBox.StandardButton.Ok, self)
        if details:
            box.setDetailedText('\n\n'.join(details))
        show = None
        if errors or warnings:
            show = box.addButton(interface.text('Messages', 'Show only the flagged rows'),
                                 QMessageBox.ButtonRole.ActionRole)
        box.exec()
        if show is not None and box.clickedButton() is show:
            self.show_flagged_rows()

    def translate(self):
        """Traduce le righe selezionate: con la finestra della traduzione, che mostra a che punto è e si può fermare."""
        items = self.tableview.selected_items()
        if items:
            log.info('Traduzione delle righe selezionate: motore %s, %d stringhe', config.value('api', 'engine'), len(items))
            self.translate_dialog.translate_selection()

    @staticmethod
    def save_dictionary():
        app_state.dictionaries_storage.save(force=True)

    def confirm_write(self, path: str) -> bool:
        """Prima di scrivere su un file che esiste già: se è bloccato (di solito dal gioco aperto) lo dice,
        invece di lasciare un salvataggio che non parte o resta a metà."""
        if not path or not os.path.isfile(path):
            return True
        name = os.path.basename(path)
        while game_guard.file_locked(path):
            log.warning('Salvataggio fermato: %s è bloccato da un altro programma', name)
            response = QMessageBox.warning(
                self, self.windowTitle(),
                interface.text('Messages', 'The file "{}" is in use by another program (probably The Sims 4 is '
                                           'open), so it cannot be overwritten now.\n\nClose the game and press '
                                           'Retry, or Cancel to stop.').format(name),
                QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Retry)
            if response != QMessageBox.StandardButton.Retry:
                log.info('Salvataggio annullato dall\'utente (file bloccato): %s', name)
                return False
        if game_guard.game_running():
            log.info('Il gioco è aperto mentre si salva su un file esistente: %s', name)
            response = QMessageBox.question(
                self, self.windowTitle(),
                interface.text('Messages', 'The Sims 4 is running and the file "{}" already exists. The game may '
                                           'not see the new version until it is restarted, and it could lock the '
                                           'file.\n\nSave anyway?').format(name),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if response != QMessageBox.StandardButton.Yes:
                log.info('Salvataggio annullato dall\'utente (gioco aperto): %s', name)
                return False
        return True

    def guarded_write(self, path: str, action) -> bool:
        """Esegue un salvataggio con i controlli prima e un messaggio chiaro (e il log) se fallisce. True = salvato."""
        if not self.confirm_write(path):
            return False
        name = os.path.basename(path)
        try:
            action()
            log.info('Salvato: %s', name)
            self.scan_dialog.refresh_after_save()
            self.assistant_saved()
            self.first_mod_saved()
            return True
        except (PermissionError, OSError) as exc:
            log.error('Salvataggio non riuscito: %s (%s)', name, exc)
            QMessageBox.critical(
                self, self.windowTitle(),
                interface.text('Messages', 'The file "{}" could not be saved. If The Sims 4 is open, close it '
                                           'and try again.\n\n{}').format(name, exc))
            return False

    def save(self):
        if app_state.packages_storage.scripts:
            script_glue.save_all(self)
            return
        package = app_state.packages_storage.current_package
        if package:
            path = os.path.join(package.directory, package.filename + '.package')
            self.guarded_write(path, package.save)
        else:
            self.save_as()

    def save_as(self):
        storage = app_state.packages_storage
        scripts = storage.scripts
        others = [p for p in storage.packages if not p.is_script]
        if scripts and not others:
            script_glue.save_all(self)
            return
        package = script_glue.main_package() if scripts else storage.current_package
        filename = save_package(
            package.filename if package else 'translate_merged_' + config.value('translation',
                                                                                'destination'))
        if filename:
            if self.guarded_write(filename, lambda: storage.save(filename)) and scripts:
                script_glue.save(self, script_glue.worth_saving(), filename)

    def finalize(self):
        self.__finalize()

    def finalize_as(self):
        self.__finalize(ask_name=True)

    def __finalize(self, ask_name: bool = False):
        """Il testo dentro il mod e, se ci sono script, anche le loro copie."""
        scripts = app_state.packages_storage.scripts
        package = script_glue.main_package()
        if package is None:
            if scripts:
                script_glue.save(self, script_glue.worth_saving() or scripts)
            return
        if ask_name:
            filename = save_package(package.name)
            if not filename:
                return
            done = self.guarded_write(filename, lambda: package.finalize(filename))
        else:
            filename = os.path.join(package.directory, package.name + '.package')
            done = self.guarded_write(filename, package.finalize)
        if done and scripts:
            script_glue.save(self, script_glue.worth_saving(), filename)

    def export_log(self):
        """Aiuto > Esporta il registro: copia il registro in un file scelto dall'utente, da allegare a una segnalazione."""
        default = os.path.join(os.path.expanduser('~/Documents'), 'sims4translator_log.txt')
        filename, _ = QFileDialog.getSaveFileName(self, interface.text('MainWindow', 'Export the log...'), default,
                                                  'Text (*.txt)')
        if not filename:
            return
        try:
            lines = app_log.export(filename)
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(), str(exc))
            return
        log.info('Registro esportato (%d righe)', lines)
        QMessageBox.information(self, self.windowTitle(), interface.text(
            'Messages', 'Log saved ({} lines).\n\nIt contains no API keys, no mod texts and no personal paths.').format(lines))

    def open_log_folder(self):
        folder = os.path.abspath(app_log.LOG_DIR)
        os.makedirs(folder, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    @staticmethod
    def load_bundle():
        filename = open_xml()
        if filename:
            if not app_state.dictionaries_storage.loaded:
                app_state.dictionaries_storage.load()
            app_state.packages_storage.load_bundle(filename)

    @staticmethod
    def save_bundle():
        filename = save_xml('packages_bundle')
        if filename:
            app_state.packages_storage.save_bundle(filename)

    # --- Barra dei menu e barra laterale -------------------------------------------------------------------------

    def menubar_apply(self):
        visible = bool(config.value('view', 'menubar_shown'))
        self.menubar.setVisible(visible)
        self.action_menubar.setChecked(visible)

    def menubar_toggle(self):
        config.set_value('view', 'menubar_shown', self.action_menubar.isChecked())
        log.info('Barra dei menu: %s', 'visibile' if self.action_menubar.isChecked() else 'nascosta')
        self.menubar_apply()

    # --- Vista focus: una frase alla volta accanto all'elenco -------------------------------------------------

    @property
    def focus_enabled(self):
        return bool(config.value('view', 'focus'))

    def focus_toggle(self):
        config.set_value('view', 'focus', self.action_focus.isChecked())
        log.info('Vista focus: %s', 'attiva' if self.focus_enabled else 'spenta')
        self.focus_apply()

    def focus_apply(self):
        """Mostra o nasconde il pannello; in vista focus l'elenco si restringe a numero, originale e stato."""
        on = self.focus_enabled
        if not on:
            self.focus_keep_draft()
        self.action_focus.setChecked(on)
        self.focuspanel.setVisible(on)

        table = self.tableview
        table.setColumnHidden(COLUMN_MAIN_TRANSLATE, False)        # la vista focus la nasconde, quella normale no
        table.hide_columns()
        table.resize_columns()
        if on:
            header = table.horizontalHeader()
            for column in (COLUMN_MAIN_ID, COLUMN_MAIN_INSTANCE, COLUMN_MAIN_GROUP, COLUMN_MAIN_COMMENT,
                           COLUMN_MAIN_TRANSLATE):
                table.setColumnHidden(column, True)
            table.setColumnHidden(COLUMN_MAIN_SOURCE, False)
            header.setSectionResizeMode(COLUMN_MAIN_TRANSLATE, QHeaderView.ResizeMode.Interactive)
            header.setSectionResizeMode(COLUMN_MAIN_SOURCE, QHeaderView.ResizeMode.Stretch)
            width = max(self.splitter.width(), 800)
            self.splitter.setSizes([int(width * 0.36), int(width * 0.64)])
        self.__focus_item = None
        self.focus_sync()

    def focus_keep_draft(self):
        """Se nell'editor c'e' un testo scritto e non convalidato, lo tiene come 'Parziale' invece di perderlo."""
        item = self.__focus_item
        panel = self.focuspanel
        if item is None or panel.item is not item or not panel.is_dirty():
            return
        undo.wrap(item)
        item.translate = panel.text()
        item.flag = FLAG_PROGRESS
        item.translate_old = None
        undo.commit()
        panel.mark_clean()
        self.colorbar.resfesh()
        self.tableview.refresh()

    def focus_sync(self):
        """La riga scelta nell'elenco passa nel pannello."""
        if not self.focus_enabled:
            return
        items = self.tableview.selected_items() if app_state.packages_storage.enabled else []
        if len(items) == 1 and items[0] is self.__focus_item:
            return
        self.focus_keep_draft()
        if len(items) == 1:
            self.__focus_item = items[0]
            self.focuspanel.set_item(items[0])
        else:
            self.__focus_item = None
            message = interface.text('FocusView', '{} rows selected.').format(len(items)) if len(items) > 1 else None
            self.focuspanel.set_item(None, message)

    def focus_move(self, delta):
        model = self.tableview.model()
        selected = self.tableview.selectionModel().selectedRows()
        if not selected or model.rowCount() == 0:
            return
        row = selected[0].row() + delta
        if row < 0 or row >= model.rowCount():
            self.focuspanel.set_status(interface.text('FocusView', 'End of the list.'))
            return
        self.tableview.selectRow(row)
        self.tableview.scrollTo(model.index(row, COLUMN_MAIN_SOURCE))
        self.focuspanel.focus_editor()

    def focus_validate(self, text, comment):
        panel = self.focuspanel
        item = panel.item
        if item is None:
            return
        commit_translation(item, text, comment, panel.text_on_open())
        panel.mark_clean()
        self.tableview.refresh()
        log.info('Vista focus: riga convalidata')
        self.focus_move(1)

    def focus_propose(self):
        panel = self.focuspanel
        item = panel.item
        if item is None:
            return
        engine = config.value('api', 'engine')
        if engine not in translator.engines:
            engine = translator.engines[0] if translator.engines else ''
        panel.set_status(interface.text('FocusView', 'Loading...'))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            QApplication.processEvents()
            response = translator.translate(engine, item.source)
        finally:
            QApplication.restoreOverrideCursor()
        if response.status_code != 200:
            app_log.row_problem(item, 'Riga non tradotta', response.text)
        elif response.warnings:
            app_log.row_problem(item, 'Riga da rivedere', '; '.join(map(str, response.warnings)))
        if response.status_code == 200:
            panel.set_translation(response.text)
            if response.warnings:
                panel.set_status(msg('Check the translation: {}', '; '.join(response.warnings)), error=True)
            else:
                panel.set_status('')
        else:
            panel.set_status(str(response.text), error=True)

    def focus_full_editor(self):
        item = self.focuspanel.item
        if item:
            self.focus_keep_draft()
            self.edit_dialog.prepare(item)
            self.edit_dialog.exec()
            self.tableview.refresh()
            self.focuspanel.set_item(item)

    def edit_string(self):
        if self.focus_enabled:
            if self.tableview.selected_item():
                self.focuspanel.focus_editor()
            return
        item = self.tableview.selected_item()
        if item:
            self.edit_dialog.prepare(item)
            self.edit_dialog.exec()

    def validate_selected(self, flag):
        if not app_state.packages_storage.enabled:
            return

        items = self.tableview.selected_items()
        for item in items:
            undo.wrap(item)
            item.flag = flag
            item.translate_old = None
            if flag == FLAG_UNVALIDATED:
                item.translate = item.source

        if flag == FLAG_VALIDATED:
            rule_issues.accept(items)      # convalida a mano: i problemi segnalati si considerano visti

        self.colorbar.resfesh()
        self.tableview.refresh()

        undo.commit()

    def validate_all(self, flag):
        if not app_state.packages_storage.enabled:
            return

        for item in app_state.packages_storage.items():
            undo.wrap(item)
            item.flag = flag
            item.translate_old = None
            if flag == FLAG_UNVALIDATED:
                item.translate = item.source

        if flag == FLAG_VALIDATED:
            rule_issues.accept(app_state.packages_storage.items())

        self.colorbar.resfesh()
        self.tableview.refresh()

        undo.commit()

    def validate_0(self):
        self.validate_selected(FLAG_UNVALIDATED)

    def validate_0_all(self):
        self.validate_all(FLAG_UNVALIDATED)

    def validate_1(self):
        self.validate_selected(FLAG_PROGRESS)

    def validate_2(self):
        self.validate_selected(FLAG_VALIDATED)

    def validate_2_all(self):
        self.validate_all(FLAG_VALIDATED)

    def copy(self):
        item = self.tableview.selected_item()
        if item:
            pyperclip.copy(item.translate)

    def paste(self):
        if not app_state.packages_storage.enabled:
            return

        paste = pyperclip.paste()
        for item in self.tableview.selected_items():
            undo.wrap(item)
            item.translate = paste
            item.translate_old = None
            item.flag = FLAG_VALIDATED

        self.colorbar.resfesh()
        self.tableview.refresh()

        undo.commit()

    def close_package(self):
        package = app_state.current_package
        if self.check_modified(package is None):
            app_state.packages_storage.close()

    def replace(self):
        if app_state.packages_storage.enabled:
            self.replace_dialog.exec()

    def show_review(self):
        dlg = ReviewDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def show_chat(self):
        dlg = ChatDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def show_consistency(self):
        dlg = ConsistencyDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def show_data_dialog(self, importing: bool):
        DataDialog(self, importing).exec()

    def edit_glossary(self):
        dlg = GlossaryDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def options(self):
        dlg = OptionsDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def set_up_engine(self):
        """Le Opzioni gia' aperte sui motori IA (e DeepL e' nella prima pagina)."""
        dlg = OptionsDialog(self)
        if config.value('api', 'engine') != 'DeepL':
            dlg.tabs.setCurrentWidget(dlg.tab_ai)
        dlg.exec()
        dlg.deleteLater()

    def colorbar_toggle(self):
        config.set_value('view', 'colorbar', self.action_colorbar.isChecked())
        self.colorbar.setVisible(config.value('view', 'colorbar') and app_state.packages_storage.enabled)

    def group_change(self):
        self.action_group_original.setChecked(config.value('group', 'original'))
        self.action_group_highbit.setChecked(config.value('group', 'highbit'))
        self.action_group_lowbit.setChecked(config.value('group', 'lowbit'))

        for item in app_state.packages_storage.model.items:
            rid = item[RECORD_MAIN_RESOURCE_ORIGINAL]
            if not config.group_original:
                rid = item[RECORD_MAIN_RESOURCE_ORIGINAL].convert_group(highbit=config.group_high)
            item[RECORD_MAIN_GROUP] = rid.group
            item[RECORD_MAIN_RESOURCE] = rid

    def group_original(self):
        config.set_value('group', 'original', True)
        config.set_value('group', 'highbit', False)
        config.set_value('group', 'lowbit', False)
        self.group_change()

    def group_highbit(self):
        config.set_value('group', 'original', False)
        config.set_value('group', 'highbit', True)
        config.set_value('group', 'lowbit', False)
        self.group_change()

    def group_lowbit(self):
        config.set_value('group', 'original', False)
        config.set_value('group', 'highbit', False)
        config.set_value('group', 'lowbit', True)
        self.group_change()

    def num_change(self):
        numeration = config.value('view', 'numeration')
        self.action_num_standart.setChecked(numeration == NUMERATION_STANDART)
        self.action_num_source.setChecked(numeration == NUMERATION_SOURCE)
        self.action_num_xml_dp.setChecked(numeration == NUMERATION_XML_DP)
        self.tableview.refresh()

    def num_standart(self):
        config.set_value('view', 'numeration', NUMERATION_STANDART)
        self.num_change()

    def num_source(self):
        config.set_value('view', 'numeration', NUMERATION_SOURCE)
        self.num_change()

    def num_xml(self):
        config.set_value('view', 'numeration', NUMERATION_XML)
        self.num_change()

    def num_xml_dp(self):
        config.set_value('view', 'numeration', NUMERATION_XML_DP)
        self.num_change()

    @staticmethod
    def undo_restore():
        undo.restore()

    @staticmethod
    def redo_restore():
        undo.redo()

    def show_about(self):
        self.about_dialog.retranslate()      # la lingua puo' essere cambiata
        self.about_dialog.exec()

    def show_privacy(self):
        self.privacy_dialog.retranslate()      # la lingua puo' essere cambiata
        self.privacy_dialog.exec()

    def show_scan(self):
        self.scan_dialog.show_dialog()

    def open_from_scan(self, paths: list):
        """File scelti nell'elenco della scansione: si aprono come con File > Apri. La finestra della scansione
        resta aperta (la chiude l'utente)."""
        if paths and self.check_modified(True):
            self.load(list(paths))

    def open_in_front(self, paths: list, translation: str = ''):
        """Dal controllo della cartella Mods: si apre il mod e si passa subito qui a tradurlo; quella finestra resta aperta."""
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        existing = {}
        if translation:                        # una traduzione "unita" non e' nel dizionario di questo mod: si legge da li'
            try:
                dest = config.value('translation', 'destination')
                existing = mod_scan.read_tables(translation, dest).get(dest, {})
            except Exception as e:
                log.warning('Traduzione non leggibile: %s (%s)', os.path.basename(translation), e)
        if paths and self.check_modified(True):
            self.load(list(paths), existing=existing)

    def update_translations(self, results: list, patterns: list, only: list = ()):
        """Dalla scansione: aggiorna le traduzioni dei mod cambiati. Una traduzione alla volta, e con i dizionari a posto."""
        if self.translate_dialog.busy:
            QMessageBox.information(self.scan_dialog, self.scan_dialog.windowTitle(), interface.text(
                'Messages', 'A translation is in progress: wait for it to finish or stop it, then try again.'))
            return
        if not self.check_modified(True):
            return
        dialog = TranslationUpdateDialog(results, patterns, QApplication.activeWindow() or self.scan_dialog, only)
        dialog.saved.connect(self.scan_dialog.refresh_after_save)
        dialog.ignore_requested.connect(self.scan_dialog.set_ignored)
        dialog.search()
        dialog.exec()
        dialog.deleteLater()

    def after_start(self):
        self.offer_recovery()
        self.offer_first_scan()

    def offer_recovery(self):
        """Se l'ultima volta il programma si e' interrotto, propone di riprendere le righe non salvate."""
        found = orphans()
        if not found:
            return
        files = {}
        for orphan in found:
            for path, rows in orphan.files.items():
                files.setdefault(path, {}).update({tuple(r[:4]): r for r in rows})
        t = lambda s: interface.text('Messages', s)
        names = '\n'.join('• ' + os.path.basename(p) for p in list(files)[:10]) + ('\n...' if len(files) > 10 else '')
        log.info('Copia di recupero trovata: %d file', len(files))
        answer = QMessageBox.question(
            self, self.windowTitle(),
            t('Lingo closed before your work was saved. {} rows can be recovered:').format(sum(map(len, files.values())))
            + '\n\n' + names + '\n\n'
            + t('Do you want to recover them? If you choose No, the copy stays in the "recupero" folder for {} days.').format(KEEP_DAYS),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes)
        if answer != QMessageBox.StandardButton.Yes:
            for orphan in found:
                orphan.set_aside()
            return
        recovered, lost = self.recover(files)
        for orphan in found:
            orphan.set_aside() if lost else orphan.delete()
        text = t('{} rows recovered. Remember to save them.').format(recovered)
        if lost:
            text += '\n\n' + t('{} rows could not be recovered, because the file is missing or has changed.').format(lost)
        QMessageBox.information(self, self.windowTitle(), text)

    def recover(self, files: dict) -> tuple:
        """Riapre i file e rimette le righe. Restituisce (righe rimesse, righe che non si sono potute rimettere)."""
        storage = app_state.packages_storage
        present = [p for p in files if os.path.isfile(p)]
        if present:
            self.load(present)
        paths = {p.key: os.path.abspath(p.path) for p in storage.packages}
        done = 0
        for item in storage.model.items:
            row = files.get(paths.get(item.package), {}).get(row_key(item))
            if row is None:
                continue
            undo.wrap(item)
            item.translate, item.translate_old, item.flag, item.comment = row.translate, row.translate_old, row.flag, row.comment
            done += 1
        undo.commit()
        rule_issues.check_items(storage.model.items)
        self.colorbar.resfesh()
        self.tableview.refresh()
        return done, sum(map(len, files.values())) - done

    def offer_first_scan(self):
        """Al primo avvio propone di scansionare la cartella dei mod (una volta sola)."""
        if config.value('scan', 'asked'):
            return
        config.set_value('scan', 'asked', True)
        config.save()
        response = QMessageBox.question(
            self, self.windowTitle(),
            interface.text('Messages', 'Do you want to scan your mods folder now to see which files have text to '
                                       'translate or update?\n\nYou can do it later from File > Scan mods folder...'),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if response == QMessageBox.StandardButton.Yes:
            self.show_scan()

    def show_help(self):
        if self.help_dialog is not None and self.help_dialog.theme != palettes.current().NAME:
            self.help_dialog.close()             # i colori si decidono quando nasce: con un altro tema si rifa'
            self.help_dialog.deleteLater()
            self.help_dialog = None
        if self.help_dialog is None:
            self.help_dialog = HelpDialog(self)
        elif not self.help_dialog.isVisible():
            self.help_dialog.retranslate()       # la lingua puo' essere cambiata
        self.help_dialog.show_help()

    def show_guide(self):
        self.guide_dialog.show_guide()

    @staticmethod
    def about_qt():
        QApplication.instance().aboutQt()

    def teach(self, mode):
        """Le righe scelte diventano regole o voci del glossario: valgono subito, per tutti i motori."""
        items = self.tableview.selected_items()
        if not items:
            return
        dialog = teach_dialog.TeachDialog(items, mode, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        log.info('Aggiunte %d righe: %s', len(items), mode)
        rule_issues.check_items(app_state.packages_storage.items())       # si vede subito quali righe non le rispettano
        self.refresh_issues()
        self.tableview.refresh()

    def generate_item_context_menu(self, position):
        index = self.sender().indexAt(position)
        if not index.isValid():
            return

        position.setY(position.y() + 22)

        context_menu = QMenu()

        edit_action = context_menu.addAction(QIcon(':/images/edit.png'), interface.text('MainWindow', 'Edit String'))
        edit_action.setShortcut('Enter')

        context_menu.addSeparator()

        validate_2_action = context_menu.addAction(QIcon(':/images/validate_2.png'),
                                                   interface.text('MainWindow', 'Validate as [translated]'))
        validate_2_action.setShortcut('F1')

        validate_1_action = context_menu.addAction(QIcon(':/images/validate_1.png'),
                                                   interface.text('MainWindow', 'Validate as [work in progress]'))
        validate_1_action.setShortcut('F2')

        validate_0_action = context_menu.addAction(QIcon(':/images/validate_0.png'),
                                                   interface.text('MainWindow', 'Cancel translation'))
        validate_0_action.setShortcut('F4')

        context_menu.addSeparator()

        copy_action = context_menu.addAction(QIcon(':/images/copy.png'), interface.text('MainWindow', 'Copy'))
        copy_action.setShortcut('Ctrl+C')

        paste_action = context_menu.addAction(QIcon(':/images/paste.png'), interface.text('MainWindow', 'Paste'))
        paste_action.setShortcut('Ctrl+V')

        context_menu.addSeparator()

        translate_action = context_menu.addAction(QIcon(':/images/api.png'), interface.text('MainWindow', 'Translate'))
        translate_action.setShortcut('Ctrl+T')

        context_menu.addSeparator()
        rules_action = context_menu.addAction(interface.text('MainWindow', 'Add to the rules...'))
        glossary_action = context_menu.addAction(interface.text('MainWindow', 'Add to the glossary...'))

        action = context_menu.exec_(self.sender().mapToGlobal(position))
        if action is None:
            return

        if action == edit_action:
            self.edit_string()

        if action == copy_action:
            self.copy()

        if action == paste_action:
            self.paste()

        if action == translate_action:
            self.translate()

        if action == rules_action:
            self.teach(teach_dialog.RULES)

        if action == glossary_action:
            self.teach(teach_dialog.GLOSSARY)

        if action == validate_2_action:
            self.validate_2()

        if action == validate_1_action:
            self.validate_1()

        if action == validate_0_action:
            self.validate_0()

    @Slot(str)
    def __message(self, text: str):
        QMessageBox.information(self, self.windowTitle(), text)

    @Slot(str, int)
    def __initiate_progress(self, message: str, value: int):
        if value > 0:
            self.progress_bar.setMaximum(value)
            self.progress_bar.setValue(0)
        else:
            self.progress_bar.setMaximum(0)
            self.progress_bar.setValue(-1)
        self.progress_label.setText(message)
        self.percent_label.setText(self.progress_bar.text())
        self.progress_widget.setVisible(True)
        QApplication.processEvents()

    @Slot()
    def __increment_progress(self):
        maximum = self.progress_bar.maximum()
        value = self.progress_bar.value() + 1
        if maximum and value <= maximum:
            self.progress_bar.setValue(value)
            self.percent_label.setText(self.progress_bar.text())
            QApplication.processEvents()

    @Slot()
    def __finished_progress(self):
        self.progress_bar.setValue(0)
        self.percent_label.setText(self.progress_bar.text())
        self.progress_widget.setVisible(False)

    @Slot()
    def __undo_updated(self):
        self.action_undo.setEnabled(undo.available)
        self.action_redo.setEnabled(undo.redo_available)

    @Slot()
    def __undo_restored(self):
        self.action_undo.setEnabled(undo.available)
        self.action_redo.setEnabled(undo.redo_available)
        self.colorbar.resfesh()
        self.tableview.refresh()

    @Slot(list)
    def __packages_loaded(self, keys: list):
        self.toolbar.cb_files.blockSignals(True)
        self.toolbar.cb_files.addItems(keys)
        if len(keys) == 1:
            # uno script aggiunto ai file già aperti non li nasconde: si resta su "Tutti i file"
            added_script = keys[0].lower().endswith('.ts4script') and self.toolbar.cb_files.count() > 2
            self.toolbar.cb_files.setCurrentIndex(0 if added_script else self.toolbar.cb_files.count() - 1)
        self.toolbar.cb_files.blockSignals(False)

        self.update_current_file()
        self.build_instances_list()
        self.update_current_instance()

        self.filter_timer.start()

        self.set_state_menu()

    @Slot(str)
    def __packages_closed(self, key: str):
        self.toolbar.cb_files.blockSignals(True)
        self.toolbar.cb_files.removeItem(self.toolbar.cb_files.findText(key))
        self.toolbar.cb_files.setCurrentIndex(0)
        self.toolbar.cb_files.blockSignals(False)

        self.update_current_file()
        self.build_instances_list()
        self.update_current_instance()

        self.filter_timer.start()

        self.set_state_menu()

    @Slot()
    def __packages_cleared(self):
        rule_issues.clear()                    # le segnalazioni valgono per i file aperti
        self.toolbar.filter_issues.setChecked(False)
        self.toolbar.cb_files.blockSignals(True)
        self.toolbar.cb_files.clear()
        self.toolbar.cb_files.addItem(interface.text('ToolBar', '-- All files --'))
        self.toolbar.cb_files.setCurrentIndex(0)
        self.toolbar.cb_files.blockSignals(False)

        self.toolbar.cb_instances.blockSignals(True)
        self.toolbar.cb_instances.clear()
        self.toolbar.cb_instances.addItem(interface.text('ToolBar', '-- All instances --'))
        self.toolbar.cb_instances.setCurrentIndex(0)
        self.toolbar.cb_instances.blockSignals(False)

        self.update_current_file()
        self.update_current_instance()

        self.filter_timer.start()

        self.set_state_menu()
