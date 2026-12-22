# -*- coding: utf-8 -*-

"""Pulsanti standard di Qt (Yes, No, Cancel...) nella lingua dell'interfaccia.

Un filtro unico sull'applicazione: ogni volta che si mostra un QDialogButtonBox (domande, avvisi, scelta file
non nativa) i suoi pulsanti standard prendono il testo tradotto. Vale anche per le finestre future.
"""

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from singletons.interface import interface


def labels() -> dict:
    SB = QDialogButtonBox.StandardButton
    t = interface.text
    return {
        SB.Yes: t('Buttons', 'Yes'),
        SB.No: t('Buttons', 'No'),
        SB.Ok: t('Buttons', 'OK'),
        SB.Cancel: t('Buttons', 'Cancel'),
        SB.Save: t('Buttons', 'Save'),
        SB.Discard: t('Buttons', 'Discard'),
        SB.Close: t('Buttons', 'Close'),
        SB.Open: t('Buttons', 'Open'),
        SB.Apply: t('Buttons', 'Apply'),
        SB.Retry: t('Buttons', 'Retry'),
        SB.Ignore: t('Buttons', 'Ignore'),
        SB.Abort: t('Buttons', 'Abort'),
        SB.Help: t('Buttons', 'Help'),
        SB.YesToAll: t('Buttons', 'Yes to All'),
        SB.NoToAll: t('Buttons', 'No to All'),
    }


def relabel(box: QDialogButtonBox) -> None:
    names = labels()
    for button in box.buttons():
        standard = box.standardButton(button)
        if standard in names:
            button.setText(names[standard])


class ButtonLabelFilter(QObject):

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and isinstance(obj, QDialogButtonBox):
            try:
                relabel(obj)
            except Exception:       # mai bloccare una finestra per un'etichetta
                pass
        return False


_filter = None


def install(app: QApplication) -> None:
    global _filter
    if _filter is None:
        _filter = ButtonLabelFilter(app)
        app.installEventFilter(_filter)
