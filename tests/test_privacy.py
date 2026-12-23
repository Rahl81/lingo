# -*- coding: utf-8 -*-

from pathlib import Path

from singletons.config import config
from singletons.interface import interface
from windows.privacy_dialog import TEXT, PrivacyDialog, privacy_html


def test_informativa_tradotta_per_intero_in_italiano():
    config.set_value('interface', 'language', 'it_IT')
    interface.reload()
    mancanti = [s for _, s in TEXT if interface.text('Privacy', s) == s]
    assert mancanti == []
    assert 'DeepL' in privacy_html() and 'GitHub' in privacy_html()


def test_finestra(qtbot=None):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    config.set_value('interface', 'language', 'en_US')
    interface.reload()
    dialog = PrivacyDialog()
    assert 'Privacy notice' in dialog.browser.toPlainText()


def test_file_privacy_incluso_nella_compilazione():
    radice = Path(__file__).resolve().parent.parent
    assert (radice / 'PRIVACY.md').is_file()
    assert "'PRIVACY.md'" in (radice / 'build.ps1').read_text(encoding='utf-8-sig')
