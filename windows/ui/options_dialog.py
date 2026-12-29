# -*- coding: utf-8 -*-

from PySide6.QtCore import QMetaObject, Qt
from PySide6.QtWidgets import QWidget, QAbstractItemView, QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel, \
    QLineEdit, QPushButton, QTableView, QVBoxLayout, QTabWidget, QHeaderView

from widgets.key_field import KeyField


class Ui_OptionsDialog(object):

    def setupUi(self, OptionsDialog):
        OptionsDialog.resize(600, 620)
        OptionsDialog.setMinimumWidth(545)          # l'altezza minima la decide il contenuto

        layout = QVBoxLayout(OptionsDialog)

        self.tab_general = QWidget()
        self.tab_dictionaries = QWidget()

        self.tabs = QTabWidget(OptionsDialog)
        self.tabs.addTab(self.tab_general, '')
        self.tabs.addTab(self.tab_dictionaries, '')

        layout.addWidget(self.tabs)

        self.build_general_tab()
        self.build_dictionaries_tab()

        QMetaObject.connectSlotsByName(OptionsDialog)

    def build_general_tab(self):
        vlayout = QVBoxLayout(self.tab_general)

        self.gb_interface = QGroupBox(self.tab_general)

        layout_group = QVBoxLayout(self.gb_interface)

        layout_lang = QHBoxLayout()
        layout_theme = QHBoxLayout()
        layout_icon = QHBoxLayout()

        self.lbl_icon = QLabel(self.gb_interface)
        self.cb_icon = QComboBox(self.gb_interface)
        self.lbl_icon.setMinimumHeight(26)
        self.lbl_icon.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_icon.setMinimumWidth(95)
        layout_icon.addWidget(self.lbl_icon)
        layout_icon.addWidget(self.cb_icon)
        layout_icon.addStretch()

        self.lbl_language = QLabel(self.gb_interface)
        self.lbl_language_authors = QLabel(self.gb_interface)
        self.lbl_language_hint = QLabel(self.gb_interface)
        self.cb_language = QComboBox(self.gb_interface)
        self.btn_translation = QPushButton(self.gb_interface)
        self.btn_translation.setAutoDefault(False)

        self.lbl_theme = QLabel(self.gb_interface)
        self.lbl_theme_hint = QLabel(self.gb_interface)
        self.cb_theme = QComboBox(self.gb_interface)

        self.lbl_language_hint.setWordWrap(True)
        self.lbl_language_hint.setObjectName('muted')

        self.lbl_language.setMinimumHeight(26)
        self.lbl_theme.setMinimumHeight(26)

        self.lbl_theme_hint.setVisible(False)
        self.lbl_theme_hint.setWordWrap(True)

        layout_lang_lbl = QVBoxLayout()
        layout_lang_authors = QHBoxLayout()
        layout_lang_hint = QVBoxLayout()

        layout_theme_lbl = QVBoxLayout()
        layout_theme_plug = QHBoxLayout()
        layout_theme_hint = QVBoxLayout()

        layout_lang_authors.addWidget(self.cb_language)
        layout_lang_authors.addWidget(self.btn_translation)
        layout_lang_authors.addWidget(self.lbl_language_authors)
        layout_lang_authors.addStretch()

        layout_lang_lbl.addWidget(self.lbl_language)
        layout_lang_lbl.addStretch()

        layout_lang_hint.addLayout(layout_lang_authors)
        layout_lang_hint.addWidget(self.lbl_language_hint)

        layout_lang.addLayout(layout_lang_lbl)
        layout_lang.addLayout(layout_lang_hint)

        layout_theme_lbl.addWidget(self.lbl_theme)
        layout_theme_lbl.addStretch()

        layout_theme_plug.addWidget(self.cb_theme)
        layout_theme_plug.addStretch()

        layout_theme_hint.addLayout(layout_theme_plug)
        layout_theme_hint.addWidget(self.lbl_theme_hint)

        layout_theme.addLayout(layout_theme_lbl)
        layout_theme.addLayout(layout_theme_hint)

        self.lbl_language.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_theme.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.lbl_language.setMinimumWidth(95)
        self.lbl_theme.setMinimumWidth(95)

        layout_group.addLayout(layout_lang)
        layout_group.addLayout(layout_theme)
        layout_group.addLayout(layout_icon)

        layout_room = QHBoxLayout()
        self.lbl_room = QLabel(self.gb_interface)
        self.lbl_room.setMinimumHeight(26)
        self.lbl_room.setMinimumWidth(95)
        self.lbl_room.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.cb_room = QComboBox(self.gb_interface)
        self.btn_room = QPushButton(self.gb_interface)
        self.btn_room.setAutoDefault(False)
        layout_room.addWidget(self.lbl_room)
        layout_room.addWidget(self.cb_room)
        layout_room.addWidget(self.btn_room)
        self.btn_robot = QPushButton(self.gb_interface)
        self.btn_robot.setAutoDefault(False)
        layout_room.addStretch()
        layout_group.addLayout(layout_room)
        layout_robot = QHBoxLayout()                 # una riga sua: in alcune lingue il testo è lungo
        layout_robot.addSpacing(102)
        layout_robot.addWidget(self.btn_robot)
        layout_robot.addStretch()
        layout_group.addLayout(layout_robot)
        self.cb_update = QCheckBox(self.gb_interface)
        layout_group.addWidget(self.cb_update)
        self.cb_splash = QCheckBox(self.gb_interface)
        layout_group.addWidget(self.cb_splash)
        self.cb_donate = QCheckBox(self.gb_interface)
        layout_group.addWidget(self.cb_donate)

        vlayout.addWidget(self.gb_interface)

        gbox = QGroupBox(self.tab_general)
        layout_group = QVBoxLayout(gbox)

        self.cb_backup = QCheckBox(gbox)
        self.cb_experemental = QCheckBox(gbox)
        self.cb_strong = QCheckBox(gbox)
        self.cb_ignore_existing = QCheckBox(gbox)
        self.cb_auto_validate = QCheckBox(gbox)

        layout_group.addWidget(self.cb_backup)
        layout_group.addWidget(self.cb_experemental)
        layout_group.addWidget(self.cb_strong)
        layout_group.addWidget(self.cb_ignore_existing)
        layout_group.addWidget(self.cb_auto_validate)

        vlayout.addWidget(gbox)

        self.gb_lang = QGroupBox(self.tab_general)

        layout_lang = QHBoxLayout(self.gb_lang)

        self.label_source = QLabel(self.gb_lang)
        self.label_dest = QLabel(self.gb_lang)

        self.cb_source = QComboBox(self.gb_lang)
        self.cb_dest = QComboBox(self.gb_lang)

        layout_lang.addStretch()
        layout_lang.addWidget(self.label_source)
        layout_lang.addWidget(self.cb_source)
        layout_lang.addStretch()
        layout_lang.addWidget(self.label_dest)
        layout_lang.addWidget(self.cb_dest)
        layout_lang.addStretch()

        vlayout.addWidget(self.gb_lang)

        self.gb_deepl = QGroupBox(self.tab_general)

        layout_deepl = QVBoxLayout(self.gb_deepl)

        self.txt_deepl_key = KeyField('deepl', self.gb_deepl)

        layout_deepl.addWidget(self.txt_deepl_key)

        vlayout.addWidget(self.gb_deepl)

        self.gb_proxy = QGroupBox(self.tab_general)

        layout_proxy = QHBoxLayout(self.gb_proxy)

        self.cb_proxy_mode = QComboBox(self.gb_proxy)
        self.txt_proxy_url = QLineEdit(self.gb_proxy)
        self.txt_proxy_url.setPlaceholderText('http://127.0.0.1:8080')

        layout_proxy.addWidget(self.cb_proxy_mode)
        layout_proxy.addWidget(self.txt_proxy_url, 1)

        vlayout.addWidget(self.gb_proxy)

        vlayout.addStretch()

    def build_dictionaries_tab(self):
        vlayout = QVBoxLayout(self.tab_dictionaries)
        vlayout.setSpacing(8)

        self.gb_path = QGroupBox(self.tab_dictionaries)

        layout_path = QHBoxLayout(self.gb_path)

        self.txt_path = QLineEdit(self.gb_path)

        self.btn_path = QPushButton(self.gb_path)
        self.btn_path.setText('...')
        self.btn_path.setAutoDefault(False)

        layout_path.addWidget(self.txt_path)
        layout_path.addWidget(self.btn_path)

        vlayout.addWidget(self.gb_path)

        self.tableview = QTableView(self.tab_dictionaries)
        self.tableview.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tableview.setAutoScroll(False)
        self.tableview.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tableview.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tableview.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tableview.setShowGrid(False)
        self.tableview.setGridStyle(Qt.PenStyle.NoPen)
        self.tableview.setWordWrap(False)
        self.tableview.horizontalHeader().setVisible(False)

        header = self.tableview.verticalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultSectionSize(26)
        header.setVisible(False)
        
        self.btn_build = QPushButton(self.tab_dictionaries)
        self.btn_build.setAutoDefault(False)
        self.btn_update_dlc = QPushButton(self.tab_dictionaries)
        self.btn_update_dlc.setAutoDefault(False)

        self.label_hint = QLabel(self.tab_dictionaries)
        self.label_hint.setWordWrap(True)
        self.label_hint.setVisible(False)
        vlayout.addWidget(self.label_hint)
        vlayout.addWidget(self.tableview)
        vlayout.addWidget(self.btn_update_dlc)
        vlayout.addWidget(self.btn_build)
