# -*- coding: utf-8 -*-

"""Google a volte smette di rispondere: invece di fermarsi, Lingo chiede se provare con MyMemory."""

from PySide6.QtWidgets import QMessageBox

from singletons.interface import interface
from singletons.translator import translator

FROM, TO = 'google', 'MyMemory'


def possible(engine_name: str) -> bool:
    return (engine_name or '').lower() == FROM and TO in translator.engines


def ask(parent) -> bool:
    """True = l'utente vuole provare con MyMemory."""
    t = lambda s: interface.text('TranslateDialog', s)
    box = QMessageBox(QMessageBox.Icon.Question, t('Google is not answering'),
                      t('Google is not answering right now. Do you want to try with MyMemory, another free translator? '
                        'The texts will be sent to MyMemory. Your usual engine stays the same.'), parent=parent)
    yes = box.addButton(t('Try with MyMemory'), QMessageBox.ButtonRole.AcceptRole)
    box.addButton(t('Not now'), QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes
