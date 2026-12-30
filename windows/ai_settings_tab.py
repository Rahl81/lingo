# -*- coding: utf-8 -*-

import os
import subprocess

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QGroupBox, QLabel, QLineEdit, QComboBox, \
    QDoubleSpinBox, QScrollArea, QFrame, QPushButton, QHBoxLayout

import engines
from engines import ai_config, credentials, prompt
from singletons.config import config
from singletons.interface import interface
from themes import palettes
from utils import winpaths
from widgets.key_field import KeyField
from windows.ollama_panel import OllamaPanel
from windows.teach_dialog import AddedRulesDialog


class AiSettingsTab(QWidget):
    """Scheda 'Motori IA' delle Opzioni: servizio compatibile OpenAI, Claude, tetto di spesa, motore di riserva."""

    def __init__(self, parent=None):
        super().__init__(parent)

        # Il contenuto sta in un'area scorrevole: se la finestra è bassa i campi non si schiacciano
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(8)

        # --- Ollama (locale): scheda video, modelli consigliati, scaricamento
        self.ollama = OllamaPanel(self)
        layout.addWidget(self.ollama)

        # --- servizio compatibile OpenAI
        self.gb_openai = QGroupBox(self)
        form = QVBoxLayout(self.gb_openai)
        self.lbl_preset = QLabel(self.gb_openai)
        self.cb_preset = QComboBox(self.gb_openai)
        self.lbl_url = QLabel(self.gb_openai)
        self.txt_url = QLineEdit(self.gb_openai)
        self.lbl_model = QLabel(self.gb_openai)
        self.txt_model = QLineEdit(self.gb_openai)
        self.lbl_key_openai = QLabel(self.gb_openai)
        self.key_openai = KeyField(credentials.KEY_OPENAI, self.gb_openai)
        self.lbl_hint = QLabel(self.gb_openai)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('muted')
        for w in (self.lbl_preset, self.cb_preset, self.lbl_url, self.txt_url, self.lbl_model, self.txt_model,
                  self.lbl_key_openai, self.key_openai, self.lbl_hint):
            form.addWidget(w)
        layout.addWidget(self.gb_openai)

        # --- regole di traduzione
        self.gb_rules = QGroupBox(self)
        form = QVBoxLayout(self.gb_rules)
        self.lbl_rules = QLabel(self.gb_rules)
        self.lbl_rules.setWordWrap(True)
        self.lbl_rules.setObjectName('muted')
        self.lbl_rules_problem = QLabel(self.gb_rules)
        self.lbl_rules_problem.setWordWrap(True)
        self.btn_rules = QPushButton(self.gb_rules)
        self.btn_rules_check = QPushButton(self.gb_rules)
        row_rules = QHBoxLayout()
        row_rules.addWidget(self.btn_rules)
        row_rules.addWidget(self.btn_rules_check)
        self.btn_rules_added = QPushButton(self.gb_rules)
        self.btn_rules_added.clicked.connect(self.added_rules)
        row_rules.addWidget(self.btn_rules_added)
        row_rules.addStretch()
        form.addWidget(self.lbl_rules)
        form.addWidget(self.lbl_rules_problem)
        form.addLayout(row_rules)
        self.btn_rules.clicked.connect(self.open_rules)
        self.btn_rules_check.clicked.connect(self.check_rules)
        layout.addWidget(self.gb_rules)

        # --- Claude
        self.gb_claude = QGroupBox(self)
        form = QVBoxLayout(self.gb_claude)
        self.lbl_model_claude = QLabel(self.gb_claude)
        self.txt_model_claude = QLineEdit(self.gb_claude)
        self.lbl_key_claude = QLabel(self.gb_claude)
        self.key_claude = KeyField(credentials.KEY_CLAUDE, self.gb_claude)
        for w in (self.lbl_model_claude, self.txt_model_claude, self.lbl_key_claude, self.key_claude):
            form.addWidget(w)
        layout.addWidget(self.gb_claude)

        # --- spesa e riserva
        self.gb_budget = QGroupBox(self)
        row = QVBoxLayout(self.gb_budget)
        self.lbl_budget = QLabel(self.gb_budget)
        self.sp_budget = QDoubleSpinBox(self.gb_budget)
        self.sp_budget.setRange(0.0, 10000.0)
        self.sp_budget.setDecimals(2)
        self.sp_budget.setSingleStep(1.0)
        self.sp_budget.setSuffix(' $')
        self.lbl_price = QLabel(self.gb_budget)
        self.lbl_price.setWordWrap(True)
        self.sp_price_in, self.sp_price_out = QDoubleSpinBox(self.gb_budget), QDoubleSpinBox(self.gb_budget)
        prices = QHBoxLayout()
        for spin in (self.sp_price_in, self.sp_price_out):
            spin.setRange(0.0, 1000.0)
            spin.setDecimals(3)
            prices.addWidget(spin)
        self.lbl_fallback = QLabel(self.gb_budget)
        self.cb_fallback = QComboBox(self.gb_budget)
        for w in (self.lbl_budget, self.sp_budget, self.lbl_price):
            row.addWidget(w)
        row.addLayout(prices)
        for w in (self.lbl_fallback, self.cb_fallback):
            row.addWidget(w)
        layout.addWidget(self.gb_budget)

        layout.addStretch()

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # valori salvati (prima di collegare i segnali, così il caricamento non riscrive nulla)
        for p in ai_config.PRESETS:
            self.cb_preset.addItem(ai_config.preset_label(p), p.id)
        self.cb_preset.setCurrentIndex(max(0, self.cb_preset.findData(ai_config.openai_settings()['preset'])))
        self.txt_url.setText(config.value('ai_openai', 'base_url') or '')
        self.txt_model.setText(ai_config.openai_settings()['model'])
        self.txt_model_claude.setText(config.value('ai_claude', 'model') or '')
        self.sp_budget.setValue(ai_config.budget_usd())
        own = ai_config.own_price()
        self.sp_price_in.setValue(own.input if own else 0)
        self.sp_price_out.setValue(own.output if own else 0)
        self.fill_fallback()

        self.ollama.set_current_tag(self.txt_model.text() if ai_config.openai_settings()['preset'] == 'ollama' else '')
        self.ollama.model_chosen.connect(self.use_ollama_model)
        self.cb_preset.currentIndexChanged.connect(self.preset_changed)
        self.txt_url.textChanged.connect(lambda t: config.set_value('ai_openai', 'base_url', t.strip()))
        self.txt_model.textChanged.connect(lambda t: config.set_value('ai_openai', 'model', t.strip()))
        self.txt_model_claude.textChanged.connect(lambda t: config.set_value('ai_claude', 'model', t.strip()))
        self.sp_budget.valueChanged.connect(ai_config.set_budget_usd)
        self.sp_price_in.valueChanged.connect(lambda v: config.set_value('ai_openai', 'price_in', f'{v:.3f}'))
        self.sp_price_out.valueChanged.connect(lambda v: config.set_value('ai_openai', 'price_out', f'{v:.3f}'))
        self.cb_fallback.currentIndexChanged.connect(
            lambda: config.set_value('ai', 'fallback', self.cb_fallback.currentData() or ''))

        self.retranslate()

    def fill_fallback(self):
        self.cb_fallback.blockSignals(True)
        self.cb_fallback.clear()
        self.cb_fallback.addItem(interface.text('OptionsDialog', 'None'), '')
        for name in engines.available_engines():
            self.cb_fallback.addItem(engines.engine_label(name), name)
        self.cb_fallback.setCurrentIndex(max(0, self.cb_fallback.findData(ai_config.fallback_engine())))
        self.cb_fallback.blockSignals(False)

    def use_ollama_model(self, tag):
        """'Usa questo modello': il servizio diventa Ollama con quel modello."""
        self.cb_preset.setCurrentIndex(max(0, self.cb_preset.findData('ollama')))      # mette indirizzo e azzera il modello
        self.txt_model.setText(tag)

    def preset_changed(self):
        preset = ai_config.preset_by_id(self.cb_preset.currentData())
        config.set_value('ai_openai', 'preset', preset.id)
        self.sp_price_in.setValue(0)               # il prezzo scritto era dell'altro servizio
        self.sp_price_out.setValue(0)
        if preset.id == 'ollama':
            self.ollama.ensure_ollama()            # se Ollama non c'e', propone di installarlo (chiede il permesso)
        if preset.id != 'other':
            self.txt_url.setText(preset.base_url)
            self.txt_model.setText(preset.model)
        self.fill_fallback()                       # il nome del servizio cambia anche nell'elenco dei motori

    def showEvent(self, event):
        super().showEvent(event)
        self.check_rules()

    def check_rules(self):
        """Dice se i file delle regole e del glossario si leggono; se no, che cosa non va e in quale riga."""
        t = lambda s: interface.text('OptionsDialog', s)
        exists = os.path.isfile(prompt.rules_file())
        self.btn_rules.setText(t('Open my rules') if exists else t('Create my rules'))
        found = prompt.problems()
        palette = palettes.current()
        self.lbl_rules_problem.setStyleSheet(f'color: {palette.TEXT_ERROR};' if found else '')
        self.lbl_rules_problem.setText('\n'.join(found) if found else
                                       t('Your rules are read correctly.') if exists else
                                       t('You have no rules of your own: the default ones for your language are used.'))

    def added_rules(self):
        AddedRulesDialog(self).exec()
        self.check_rules()

    def open_rules(self):
        path = prompt.rules_file()
        try:
            if not os.path.isfile(path):
                path = prompt.create_user_rules()
            subprocess.Popen([winpaths.system32('notepad'), os.path.abspath(path)])
        except OSError as e:
            self.lbl_rules_problem.setText(str(e))
            return
        self.check_rules()

    def retranslate(self):
        t = lambda s: interface.text('OptionsDialog', s)
        self.gb_openai.setTitle(t('OpenAI-compatible service (DeepSeek, OpenRouter, Ollama, LM Studio)'))
        self.lbl_preset.setText(t('Service'))
        for i in range(self.cb_preset.count()):
            self.cb_preset.setItemText(i, ai_config.preset_label(ai_config.preset_by_id(self.cb_preset.itemData(i))))
        self.lbl_url.setText(t('Address'))
        self.lbl_model.setText(t('Model'))
        self.lbl_key_openai.setText(t('API key'))
        self.lbl_hint.setText(t('For local services (Ollama, LM Studio) the key can stay empty.'))
        self.gb_rules.setTitle(t('Translation rules'))
        self.lbl_rules.setText(t('Every language of the game already has default rules (tone, capital letters, compound words). '
                                 'Your own rules are added to them and win.'))
        self.btn_rules_check.setText(t('Check the rules'))
        self.btn_rules_added.setText(t('Rules I added...'))
        self.check_rules()
        self.gb_claude.setTitle(t('Claude (Anthropic)'))
        self.lbl_model_claude.setText(t('Model'))
        self.lbl_key_claude.setText(t('API key'))
        self.gb_budget.setTitle(t('Spending and fallback'))
        self.lbl_budget.setText(t('Spending limit per translation'))
        self.sp_budget.setSpecialValueText(t('No limit'))
        self.lbl_price.setText(t('Price of the OpenAI-compatible service, in dollars per million tokens (only if Lingo does not know it)'))
        for spin, name in ((self.sp_price_in, t('Texts sent:')), (self.sp_price_out, t('Translations received:'))):
            spin.setPrefix(name + ' ')
            spin.setSuffix(' $')
        self.lbl_fallback.setText(t('Fallback engine'))
        self.cb_fallback.setItemText(0, t('None'))
        self.key_openai.retranslate()
        self.ollama.retranslate()
        self.key_claude.retranslate()
