# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, QCoreApplication, QObject, QTimer, QAbstractTableModel, \
    Signal, Slot, QThreadPool, QRunnable
import os
from PySide6.QtWidgets import QFileDialog, QCheckBox, QHeaderView, QStyledItemDelegate, QDialog, QMessageBox, \
    QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from PySide6.QtGui import QColor, QIcon, QPixmap
from utils import app_icons

from windows.ui.options_dialog import Ui_OptionsDialog
from windows.ai_settings_tab import AiSettingsTab
from windows.assistant_glue import room_labels
from widgets import room

from packer.dbpf import DbpfPackage
from packer.stbl import Stbl

from storages.records import MainRecord

import themes.dark as dark
from themes import palettes
from utils import shell_menu

from engines.network import PROXY_MODES, PROXY_MANUAL
from engines import backup, proxy_secret
from singletons.config import config
from singletons.expansions import expansions, Expansion
from singletons.interface import interface
from singletons.languages import languages
from singletons.signals import progress_signals
from singletons.state import app_state
from utils import dlc_update
from utils.functions import opendir
from utils.constants import *



def icon_labels():
    """Icone del programma selezionabili: nome interno -> testo nella lingua dell'interfaccia."""
    return {
        'lingo': interface.text('OptionsDialog', 'Lingo, the robot'),
        'bubbles': interface.text('OptionsDialog', 'Speech bubbles'),
        'book': interface.text('OptionsDialog', 'Open book'),
        'globe': interface.text('OptionsDialog', 'Globe'),
        'xmas': interface.text('OptionsDialog', 'Lingo with Santa hat'),
    }


def theme_labels():
    """Temi selezionabili: nome interno -> testo nella lingua dell'interfaccia."""
    return {
        'auto': interface.text('OptionsDialog', 'Follow Windows'),
        'light': interface.text('OptionsDialog', 'Light'),
        'dark': interface.text('OptionsDialog', 'Dark'),
        'plumbob': interface.text('OptionsDialog', 'Plumbob (light, green)'),
        'midnight': interface.text('OptionsDialog', 'Midnight (dark, blue)'),
        'paper': interface.text('OptionsDialog', 'Warm paper (light, beige)'),
        'xmas': interface.text('OptionsDialog', 'Christmas (light, red and green)'),
        'contrast': interface.text('OptionsDialog', 'High contrast (black and yellow)'),
    }


class DictSignals(QObject):
    finished = Signal()


class DictWorker(QRunnable):

    __slots__ = ()

    def __init__(self, expansion: Expansion):
        super().__init__()

        self.expansion = expansion

        self.signals = DictSignals()

    def run(self):
        file_source = self.expansion.file_source
        file_dest = self.expansion.file_dest

        _strings = {}

        items = []

        language_source = config.value('translation', 'source')
        language_dest = config.value('translation', 'destination')

        with DbpfPackage.read(file_source) as dbfile:
            for rid in dbfile.search_stbl():
                if rid.language == language_source:
                    stbl = Stbl(rid=rid, value=dbfile[rid].content)
                    for sid, value in stbl.strings.items():
                        QCoreApplication.processEvents()
                        if value:
                            _strings[sid] = value

        with DbpfPackage.read(file_dest) as dbfile:
            for rid in dbfile.search_stbl():
                if rid.language == language_dest:
                    stbl = Stbl(rid=rid, value=dbfile[rid].content)
                    for sid, value in stbl.strings.items():
                        QCoreApplication.processEvents()
                        if sid in _strings and _strings[sid] and value:
                            items.append(
                                MainRecord(0, sid, 0, 0, _strings[sid], value, FLAG_TRANSLATED, rid, rid, None, None,
                                           None, [], ''))

        app_state.dictionaries_storage.save_standalone(self.expansion.dictionary, items)

        self.signals.finished.emit()


class Model(QAbstractTableModel):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.items = []
        self.count = 0

        self.is_dark_theme = palettes.current().IS_DARK

        self.color_found = QColor(dark.EDITOR_SIMNAME)
        self.color_not_found = QColor(dark.TEXT_ERROR)

        self.color_null = QColor(palettes.current().TEXT_MUTED)

    def rowCount(self, parent=None):
        return self.count

    def columnCount(self, parent=None):
        return 3

    def data(self, index, role=None):
        if not index.isValid():
            return None

        row = index.row()
        column = index.column()

        if row < 0 or row >= self.count:
            return None

        item = self.items[row]
        extension = isinstance(item, tuple)

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if column == 2:
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        elif role == Qt.ItemDataRole.ForegroundRole:
            if extension:
                if not item.exists:
                    return self.color_null
                elif self.is_dark_theme:
                    return self.color_found if item.exists_strings else self.color_not_found

        elif role == Qt.ItemDataRole.DisplayRole:
            if not column:
                return None

            if column == 1:
                return item.offset + item.name if extension else interface.text('OptionsDialog', item)

            elif column == 2:
                return item.status + ' ' if extension else None

        return None


class DelegatePaint(QStyledItemDelegate):

    def __init__(self, parent=None, model=None):
        super().__init__(parent)

        self.__model = model

        self.__found = QColor('#dceedd')
        self.__not_found = QColor('#f2c3c2')

    def paint(self, painter, option, index):
        try:
            row = index.row()
            if 0 <= row < self.__model.count:
                item = self.__model.items[row]
                extension = isinstance(item, tuple)
                if extension and item.exists:
                    painter.fillRect(option.rect, self.__found if item.exists_strings else self.__not_found)
        except IndexError:
            pass
        super().paint(painter, option, index)


class OptionsDialog(QDialog, Ui_OptionsDialog):

    def __init__(self, parent):
        super().__init__(parent)
        self.setupUi(self)

        self.main_window = parent

        self.tab_ai = AiSettingsTab(self)
        self.tabs.addTab(self.tab_ai, '')

        self.cb_backup.setChecked(config.value('save', 'backup'))
        self.cb_experemental.setChecked(config.value('save', 'experemental'))
        self.cb_strong.setChecked(config.value('dictionaries', 'strong'))
        self.cb_ignore_existing.setChecked(config.value('translation', 'ignore_existing'))
        self.cb_auto_validate.setChecked(config.value('translation', 'auto_validate'))

        self.fill_languages()

        for k in languages.locales:
            self.cb_source.addItem(k)
            self.cb_dest.addItem(k)

        self.cb_source.setCurrentText(config.value('translation', 'source'))
        self.cb_dest.setCurrentText(config.value('translation', 'destination'))

        self.cb_backup.clicked.connect(self.checkbox_click)
        self.cb_experemental.clicked.connect(self.checkbox_click)
        self.cb_strong.clicked.connect(self.checkbox_click)
        self.cb_ignore_existing.clicked.connect(self.checkbox_click)
        self.cb_auto_validate.clicked.connect(self.checkbox_click)

        self.txt_path.setText(config.value('dictionaries', 'gamepath'))

        for mode in PROXY_MODES:
            self.cb_proxy_mode.addItem('', mode)
        self.cb_proxy_mode.setCurrentIndex(max(0, self.cb_proxy_mode.findData(config.value('proxy', 'mode'))))
        self.txt_proxy_url.setText(proxy_secret.url_for_display())
        self.txt_proxy_url.setEnabled(self.cb_proxy_mode.currentData() == PROXY_MANUAL)
        self.cb_proxy_mode.currentIndexChanged.connect(self.change_proxy_mode)
        self.txt_proxy_url.editingFinished.connect(self.change_proxy_url)
        self.finished.connect(lambda _result: self.change_proxy_url())

        self.cb_language.currentIndexChanged.connect(self.interface_change)
        self.btn_translation.clicked.connect(self.edit_translation)
        self.cb_theme.currentIndexChanged.connect(self.theme_change)
        self.cb_icon.currentIndexChanged.connect(self.icon_change)
        self.cb_room.activated.connect(lambda _i: self.room_change(self.cb_room.currentData()))
        self.btn_room.clicked.connect(self.room_add)
        self.btn_robot.clicked.connect(self.robot_choose)
        self.btn_robot.setVisible(hasattr(self.parent(), 'robot_dialog'))
        self.__add_holiday_row()
        self.__add_shell_row()
        self.__add_backup_row()
        self.cb_update.setChecked(bool(config.value('update', 'check')))
        self.cb_update.toggled.connect(lambda on: config.set_value('update', 'check', bool(on)))
        self.cb_splash.setChecked(bool(config.value('scan', 'on_start')))
        self.cb_splash.toggled.connect(lambda on: config.set_value('scan', 'on_start', bool(on)))
        self.cb_donate.setChecked(bool(config.value('assistant', 'donations')))
        self.cb_donate.toggled.connect(lambda on: config.set_value('assistant', 'donations', bool(on)))
        self.cb_source.currentIndexChanged.connect(self.language_change)
        self.cb_dest.currentIndexChanged.connect(self.language_change)

        self.txt_path.textChanged.connect(self.change_path)
        self.btn_path.clicked.connect(self.select_path)


        self.btn_build.clicked.connect(self.build_click)
        self.btn_update_dlc.clicked.connect(self.update_dlc_click)

        self.culling_timer = QTimer()
        self.culling_timer.setSingleShot(True)
        self.culling_timer.timeout.connect(self.refresh)

        self.start_culling_timer()
        self.blank = Model()
        self.model = Model()
        self.model.items = expansions.items
        self.model.count = len(self.model.items)
        self.tableview.setModel(self.model)

        header = self.tableview.verticalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultSectionSize(26)

        self.tableview.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

        self.tableview.setColumnWidth(2, 150)
        self.tableview.setColumnHidden(0, True)

        if not palettes.current().IS_DARK:
            self.tableview.setItemDelegate(DelegatePaint(model=self.model))

        self.__pool = QThreadPool()
        self.__progress = 0

        self.retranslate()

    def __add_holiday_row(self):
        self.cb_holidays = QCheckBox(self)
        self.cb_holidays.setChecked(bool(config.value('assistant', 'holidays')))
        self.cb_update.parentWidget().layout().addWidget(self.cb_holidays)
        self.cb_holidays.toggled.connect(self.holidays_toggle)

    def holidays_toggle(self, on):
        if hasattr(self.parent(), 'room_holidays'):
            self.parent().room_holidays(on)
        else:
            config.set_value('assistant', 'holidays', bool(on))

    def __add_shell_row(self):
        """La voce "Apri con Lingo": solo nel programma compilato."""
        self.cb_shell = QCheckBox(self)
        self.cb_shell.setChecked(shell_menu.is_registered(shell_menu.program()))
        self.cb_update.parentWidget().layout().addWidget(self.cb_shell)
        self.cb_shell.setVisible(bool(shell_menu.program()))
        self.cb_shell.toggled.connect(self.shell_toggle)

    def shell_toggle(self, on):
        try:
            if on:
                shell_menu.register(shell_menu.program(), interface.text('ShellMenu', 'Open with Lingo'))
            else:
                shell_menu.unregister()
        except OSError:
            QMessageBox.warning(self, self.windowTitle(),
                                interface.text('ShellMenu', 'Windows did not allow changing the menu.'))

    def __add_backup_row(self):
        """La cartella della copia di sicurezza, sotto le altre scelte dell'interfaccia."""
        box = QWidget(self)
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 6, 0, 0)
        self.lbl_safety = QLabel(box)
        self.lbl_safety.setWordWrap(True)
        row = QHBoxLayout()
        self.btn_safety = QPushButton(box)
        self.btn_safety_off = QPushButton(box)
        for button in (self.btn_safety, self.btn_safety_off):
            button.setAutoDefault(False)
            row.addWidget(button)
        row.addStretch(1)
        column.addWidget(self.lbl_safety)
        column.addLayout(row)
        self.cb_update.parentWidget().layout().addWidget(box)
        self.btn_safety.clicked.connect(self.choose_safety_folder)
        self.btn_safety_off.clicked.connect(lambda: (backup.set_folder(''), self.show_safety_folder()))

    def show_safety_folder(self):
        t = lambda s: interface.text('Backup', s)
        path = backup.folder()
        self.lbl_safety.setText(t('Safety copy when you close: {}').format(path or t('off')))
        self.lbl_safety.setToolTip(t('To get your data back use Import data and choose the .zip file.'))
        self.btn_safety.setText(t('Choose folder...'))
        self.btn_safety_off.setText(t('Turn off'))
        self.btn_safety_off.setEnabled(bool(path))

    def choose_safety_folder(self):
        path = QFileDialog.getExistingDirectory(self, interface.text('Backup', 'Choose folder...'), backup.folder())
        if path and not backup.set_folder(path):
            QMessageBox.warning(self, self.windowTitle(),
                                interface.text('Backup', 'Choose a folder outside the program folder.'))
        self.show_safety_folder()

    def retranslate(self):
        self.show_safety_folder()
        self.setWindowTitle(interface.text('OptionsDialog', 'Options and dictionaries'))
        self.gb_interface.setTitle(interface.text('OptionsDialog', 'Interface'))
        self.cb_update.setText(interface.text('OptionsDialog', 'Check for updates when the program starts'))
        self.cb_splash.setText(interface.text('OptionsDialog', 'Startup screen that scans the mods folder'))
        self.cb_donate.setText(interface.text('OptionsDialog', 'Lingo may remind you now and then that you can donate or leave a star'))
        self.cb_backup.setText(interface.text('OptionsDialog', 'Create backup package before finalization'))
        self.cb_experemental.setText(interface.text('OptionsDialog',
                                                    'Saving translation without conflicts (experemental)'))
        self.cb_strong.setText(interface.text('OptionsDialog',
                                              'Do not use automatic translation from other dictionaries'))
        self.cb_auto_validate.setText(interface.text('OptionsDialog', 'Validate automatic translations right away'))
        self.cb_auto_validate.setToolTip(interface.text('OptionsDialog', 'On: the rows translated by the engines are marked as validated, as in the original program. Off: they stay marked as translated, to be checked. Rows with problems always stay to be reviewed.'))
        self.cb_ignore_existing.setText(interface.text('OptionsDialog', 'Ignore the translation already inside the file'))
        self.cb_ignore_existing.setToolTip(interface.text('OptionsDialog', 'Applies the next time you open a file: the strings start from the original text, as if the mod had no translation in the destination language.'))
        self.gb_path.setTitle(interface.text('OptionsDialog', 'Game path'))
        self.gb_lang.setTitle(interface.text('OptionsDialog', 'Languages'))
        self.label_source.setText(interface.text('OptionsDialog', 'Source'))
        self.label_dest.setText(interface.text('OptionsDialog', 'Destination'))
        self.btn_build.setText(interface.text('OptionsDialog', 'Build dictionaries'))
        self.btn_update_dlc.setText(interface.text('OptionsDialog', 'Update the pack list from the game'))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_general), interface.text('OptionsDialog', 'General'))
        self.tabs.setTabText(self.tabs.indexOf(self.tab_dictionaries), interface.text('OptionsDialog', 'Dictionaries'))
        self.gb_deepl.setTitle(interface.text('OptionsDialog', 'DeepL API key'))
        self.txt_deepl_key.retranslate()
        self.tab_ai.retranslate()
        self.tabs.setTabText(self.tabs.indexOf(self.tab_ai), interface.text('OptionsDialog', 'AI engines'))
        self.gb_proxy.setTitle(interface.text('OptionsDialog', 'Proxy for translation'))
        self.cb_proxy_mode.setItemText(0, interface.text('OptionsDialog', 'Automatic (system proxy)'))
        self.cb_proxy_mode.setItemText(1, interface.text('OptionsDialog', 'None (direct connection)'))
        self.cb_proxy_mode.setItemText(2, interface.text('OptionsDialog', 'Manual'))

        self.lbl_language.setText(interface.text('OptionsDialog', 'Language'))
        self.lbl_theme.setText(interface.text('OptionsDialog', 'Theme'))
        self.lbl_icon.setText(interface.text('OptionsDialog', 'Icon'))
        self.lbl_room.setText(interface.text('OptionsDialog', 'Lingo\'s room'))
        self.btn_room.setText(interface.text('OptionsDialog', 'Add an image...'))
        self.btn_robot.setText(interface.text('RobotDialog', 'Choose your assistant...'))
        self.cb_holidays.setText(interface.text('Room', 'Change the background for holidays'))
        self.cb_shell.setText(interface.text('ShellMenu', 'Add "Open with Lingo" to the right-click menu of mod files'))
        self.fill_rooms()
        self.btn_translation.setText(interface.text('OptionsDialog', 'Translate the interface...'))

        version = interface.version
        if version and version != APP_VERSION:
            self.lbl_language_hint.setText(interface.text('OptionsDialog', 'The translation version differs from the application version, so the interface may not be fully translated'))
            self.lbl_language_hint.setVisible(True)
        else:
            self.lbl_language_hint.setVisible(False)

        authors = interface.authors
        if authors:
            self.lbl_language_authors.setText(interface.text('OptionsDialog', 'by {}').format(authors))
            self.lbl_language_authors.setVisible(True)
        else:
            self.lbl_language_authors.setVisible(False)

        self.cb_theme.blockSignals(True)
        self.cb_theme.clear()
        for name, label in theme_labels().items():
            self.cb_theme.addItem(label, name)
        self.cb_theme.setCurrentIndex(max(0, self.cb_theme.findData(config.palette_name)))
        self.cb_theme.blockSignals(False)

        self.cb_icon.blockSignals(True)
        self.cb_icon.clear()
        for name, label in icon_labels().items():
            self.cb_icon.addItem(QIcon(QPixmap.fromImage(app_icons.image(name, 32))), label, name)
        self.cb_icon.setCurrentIndex(max(0, self.cb_icon.findData(app_icons.valid(config.value('interface', 'icon')))))
        self.cb_icon.blockSignals(False)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def start_culling_timer(self):
        self.culling_timer.start(50)

    def refresh(self):
        self.tableview.setModel(self.blank)

        self.model = Model()
        self.model.items = expansions.items
        self.model.count = len(self.model.items)

        self.tableview.setModel(self.model)

        hint = expansions.missing_hint()
        self.label_hint.setText(hint)
        self.label_hint.setVisible(bool(hint))

    def change_proxy_mode(self):
        mode = self.cb_proxy_mode.currentData()
        config.set_value('proxy', 'mode', mode)
        self.txt_proxy_url.setEnabled(mode == PROXY_MANUAL)

    def change_proxy_url(self):
        text = self.txt_proxy_url.text().strip()
        if text != proxy_secret.url_for_display():
            if proxy_secret.store(text):
                self.txt_proxy_url.setText(proxy_secret.url_for_display())

    def change_path(self):
        config.set_value('dictionaries', 'gamepath', self.txt_path.text())
        self.start_culling_timer()

    def select_path(self):
        directory = opendir(config.value('dictionaries', 'gamepath'))
        if directory:
            self.txt_path.setText(directory)

    def language_change(self):
        config.set_value('translation', 'source', self.cb_source.currentText())
        config.set_value('translation', 'destination', self.cb_dest.currentText())
        self.start_culling_timer()

    def fill_rooms(self):
        self.cb_room.clear()
        for name, label in room_labels().items():
            self.cb_room.addItem(label, name)
        self.cb_room.setCurrentIndex(max(0, self.cb_room.findData(config.value('assistant', 'room'))))

    def room_change(self, name):
        """Si vede subito, senza riavviare."""
        config.set_value('assistant', 'room', name)
        if hasattr(self.parent(), 'room_choose'):
            self.parent().room_choose(name)

    def robot_choose(self):
        self.parent().robot_dialog(self)

    def room_add(self):
        path, _filter = QFileDialog.getOpenFileName(
            self, interface.text('OptionsDialog', 'Add an image...'), '',
            interface.text('OptionsDialog', 'Images') + ' (*' + ' *'.join(room.EXTENSIONS) + ')')
        if not path:
            return
        try:
            name = room.add_image(path)
        except (OSError, ValueError):
            QMessageBox.warning(self, self.windowTitle(), interface.text('OptionsDialog', 'I cannot read this image: choose another one.'))
            return
        self.room_change(name)
        self.fill_rooms()

    def theme_change(self):
        config.set_value('interface', 'theme', self.cb_theme.currentData())
        self.lbl_theme_hint.setText(interface.text('OptionsDialog', 'The application needs to be restarted'))
        self.lbl_theme_hint.setVisible(True)

    def fill_languages(self):
        """Elenco delle lingue dell'interfaccia (si rifa dopo aver creato o salvato una traduzione)."""
        self.cb_language.blockSignals(True)
        self.cb_language.clear()
        for lang in interface.languages:
            self.cb_language.addItem(lang.name, lang.code)
        self.cb_language.setCurrentIndex(interface.current_index)
        self.cb_language.blockSignals(False)

    def edit_translation(self):
        """Editor delle traduzioni dell'interfaccia (correggere una lingua o aggiungerne una)."""
        from windows.translation_editor import TranslationEditor
        TranslationEditor(self).exec()
        self.fill_languages()

    def icon_change(self):
        """L'icona cambia subito (finestre e barra delle applicazioni); l'icona del file .exe resta quella di Lingo."""
        config.set_value('interface', 'icon', self.cb_icon.currentData())
        app_icons.apply(self.cb_icon.currentData(), self.parent())

    def interface_change(self):
        config.set_value('interface', 'language', self.cb_language.currentData())
        interface.reload()
        self.retranslate()
        self.model.layoutChanged.emit()
        self.main_window.edit_dialog.retranslate()
        self.main_window.export_dialog.retranslate()
        self.main_window.import_dialog.retranslate()
        self.main_window.replace_dialog.retranslate()
        self.main_window.translate_dialog.retranslate()
        self.main_window.retranslate()
        self.main_window.toolbar.retranslate()
        self.main_window.tableview.refresh()
 
    def checkbox_click(self):
        config.set_value('save', 'backup', self.cb_backup.isChecked())
        config.set_value('save', 'experemental', self.cb_experemental.isChecked())
        config.set_value('dictionaries', 'strong', self.cb_strong.isChecked())
        config.set_value('translation', 'ignore_existing', self.cb_ignore_existing.isChecked())
        config.set_value('translation', 'auto_validate', self.cb_auto_validate.isChecked())

    def update_dlc_click(self):
        t = lambda s: interface.text('OptionsDialog', s)
        gamepath = config.value('dictionaries', 'gamepath')
        if not gamepath or not os.path.isdir(gamepath):
            QMessageBox.warning(self, self.windowTitle(), t('Set the game path first.'))
            return
        try:
            result = dlc_update.update_dlc_ini(gamepath, './prefs/dlc.ini')
        except OSError as exc:
            QMessageBox.critical(self, self.windowTitle(), t('Cannot update the pack list: {}').format(exc))
            return
        expansions.reload()
        self.refresh()
        if result.added:
            text = t('Packs added to the list: {}').format(', '.join(result.added))
        else:
            text = t('The list is already up to date: every installed pack is in it.')
        if result.skipped:
            text += '\n\n' + t('Not added (name not found): {}').format(', '.join(c for c, _ in result.skipped))
        QMessageBox.information(self, self.windowTitle(), text)

    def build_click(self):
        exists = expansions.exists()

        if exists:
            self.__progress = len(exists)

            progress_signals.initiate.emit(interface.text('System', 'Build dictionaries...'), self.__progress)

            for exp in exists:
                worker = DictWorker(exp)
                worker.setAutoDelete(True)
                worker.signals.finished.connect(self.__finished)
                self.__pool.start(worker)
        else:
            hint = expansions.missing_hint() or interface.text('OptionsDialog', 'No game packs were found: check the game path.')
            QMessageBox.warning(self, self.windowTitle(), hint)

    @Slot()
    def __finished(self):
        progress_signals.increment.emit()
        self.__progress -= 1
        if self.__progress <= 0:
            self.__progress = 0
            progress_signals.finished.emit()

    def close_click(self):
        self.close()
