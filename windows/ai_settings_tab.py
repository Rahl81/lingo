# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QGroupBox, QLabel, QLineEdit, QComboBox, \
    QDoubleSpinBox, QScrollArea, QFrame

import engines
from engines import ai_config, credentials
from singletons.config import config
from singletons.interface import interface
from widgets.key_field import KeyField
from windows.ollama_panel import OllamaPanel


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
        self.lbl_fallback = QLabel(self.gb_budget)
        self.cb_fallback = QComboBox(self.gb_budget)
        for w in (self.lbl_budget, self.sp_budget, self.lbl_fallback, self.cb_fallback):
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
            self.cb_preset.addItem(p.name, p.id)
        self.cb_preset.setCurrentIndex(max(0, self.cb_preset.findData(ai_config.openai_settings()['preset'])))
        self.txt_url.setText(config.value('ai_openai', 'base_url') or '')
        self.txt_model.setText(config.value('ai_openai', 'model') or '')
        self.txt_model_claude.setText(config.value('ai_claude', 'model') or '')
        self.sp_budget.setValue(ai_config.budget_usd())
        self.fill_fallback()

        self.ollama.set_current_tag(self.txt_model.text() if ai_config.openai_settings()['preset'] == 'ollama' else '')
        self.ollama.model_chosen.connect(self.use_ollama_model)
        self.cb_preset.currentIndexChanged.connect(self.preset_changed)
        self.txt_url.textChanged.connect(lambda t: config.set_value('ai_openai', 'base_url', t.strip()))
        self.txt_model.textChanged.connect(lambda t: config.set_value('ai_openai', 'model', t.strip()))
        self.txt_model_claude.textChanged.connect(lambda t: config.set_value('ai_claude', 'model', t.strip()))
        self.sp_budget.valueChanged.connect(ai_config.set_budget_usd)
        self.cb_fallback.currentIndexChanged.connect(
            lambda: config.set_value('ai', 'fallback', self.cb_fallback.currentData() or ''))

        self.retranslate()

    def fill_fallback(self):
        self.cb_fallback.blockSignals(True)
        self.cb_fallback.clear()
        self.cb_fallback.addItem(interface.text('OptionsDialog', 'None'), '')
        for name in engines.available_engines():
            self.cb_fallback.addItem(name, name)
        self.cb_fallback.setCurrentIndex(max(0, self.cb_fallback.findData(ai_config.fallback_engine())))
        self.cb_fallback.blockSignals(False)

    def use_ollama_model(self, tag):
        """'Usa questo modello': il servizio diventa Ollama con quel modello."""
        self.cb_preset.setCurrentIndex(max(0, self.cb_preset.findData('ollama')))      # mette indirizzo e azzera il modello
        self.txt_model.setText(tag)

    def preset_changed(self):
        preset = ai_config.preset_by_id(self.cb_preset.currentData())
        config.set_value('ai_openai', 'preset', preset.id)
        if preset.id == 'ollama':
            self.ollama.ensure_ollama()            # se Ollama non c'e', propone di installarlo (chiede il permesso)
        if preset.id != 'other':
            self.txt_url.setText(preset.base_url)
            self.txt_model.setText(preset.model)

    def retranslate(self):
        t = lambda s: interface.text('OptionsDialog', s)
        self.gb_openai.setTitle(t('OpenAI-compatible service (DeepSeek, OpenRouter, Ollama, LM Studio)'))
        self.lbl_preset.setText(t('Service'))
        self.lbl_url.setText(t('Address'))
        self.lbl_model.setText(t('Model'))
        self.lbl_key_openai.setText(t('API key'))
        self.lbl_hint.setText(t('For local services (Ollama, LM Studio) the key can stay empty.'))
        self.gb_claude.setTitle(t('Claude (Anthropic)'))
        self.lbl_model_claude.setText(t('Model'))
        self.lbl_key_claude.setText(t('API key'))
        self.gb_budget.setTitle(t('Spending and fallback'))
        self.lbl_budget.setText(t('Spending limit per translation'))
        self.sp_budget.setSpecialValueText(t('No limit'))
        self.lbl_fallback.setText(t('Fallback engine'))
        self.cb_fallback.setItemText(0, t('None'))
        self.key_openai.retranslate()
        self.ollama.retranslate()
        self.key_claude.retranslate()
