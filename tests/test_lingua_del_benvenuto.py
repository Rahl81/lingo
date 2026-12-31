# -*- coding: utf-8 -*-
"""Nella prima finestra, scelta la lingua del programma, le scritte cambiano subito."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication

from singletons.config import config
from singletons.interface import interface
from windows.welcome_dialog import WelcomeDialog


def test_la_finestra_cambia_lingua_appena_la_si_sceglie():
    app = QApplication.instance() or QApplication([])
    prima = config.value('interface', 'language')
    try:
        config.set_value('interface', 'language', 'en_US')
        interface.reload()
        d = WelcomeDialog()
        for lang in interface.languages:
            d.cb_interface.setCurrentIndex(d.cb_interface.findData(lang.code))
            assert d.lbl_title.text() == lang.get('WelcomeDialog', 'Welcome to Lingo')
            assert d.btn_next.text() == lang.get('WelcomeDialog', 'Continue')
        d.cb_interface.setCurrentIndex(d.cb_interface.findData('it_IT'))
        assert d.lbl_hint.text() != 'Which language should the program use?'
        d.reject()                                                    # chiusa senza finire: torna com'era
        assert config.value('interface', 'language') == 'en_US'
    finally:
        config.set_value('interface', 'language', prima)
        interface.reload()
