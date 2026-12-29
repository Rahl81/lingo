# -*- coding: utf-8 -*-

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QStyledItemDelegate, QProxyStyle, QStyleOptionHeader, QStyle
from PySide6.QtGui import QColor, QIcon, QPainter

from themes import palettes

from singletons.interface import interface
from singletons.rule_issues import rule_issues
from singletons.state import app_state
from utils.constants import *


class MainDelegatePaint(QStyledItemDelegate):
    """Righe neutre; lo stato di ogni riga e' un'etichetta colorata nella colonna dello stato."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.model = app_state.packages_storage.model
        self.proxy = app_state.packages_storage.proxy

        palette = palettes.current()
        self.__palette = palette

        base = [QColor(palette.TRANSLATED_TABLEVIEW), QColor(palette.TRANSLATED_TABLEVIEW_ODD)]
        self.__base = base
        self.__diffirent = [QColor(palette.DIFFERENT_TABLEVIEW), QColor(palette.DIFFERENT_TABLEVIEW_ODD)]
        self.__rules = {
            'errore': [QColor(palette.RULE_ERROR_TABLEVIEW), QColor(palette.RULE_ERROR_TABLEVIEW_ODD)],
            'avviso': [QColor(palette.RULE_WARNING_TABLEVIEW), QColor(palette.RULE_WARNING_TABLEVIEW_ODD)]
        }
        self.__selection = QColor(palette.SELECTION)

        self.__chips = {
            FLAG_UNVALIDATED: palette.CHIP_UNVALIDATED,
            FLAG_PROGRESS: palette.CHIP_PROGRESS,
            FLAG_VALIDATED: palette.CHIP_VALIDATED,
            FLAG_TRANSLATED: palette.CHIP_TRANSLATED,
            FLAG_REPLACED: palette.CHIP_REPLACED,
        }
        self.__labels = chip_labels()

    def paint(self, painter, option, index):
        try:
            row = self.proxy.mapToSource(index).row()
            column = index.column()

            if 0 <= row < len(self.model.filtered):
                item = self.model.filtered[row]

                remainder = index.row() % 2
                color = self.__base[remainder]
                if (column == COLUMN_MAIN_SOURCE and item.source_old or
                        column == COLUMN_MAIN_TRANSLATE and item.translate_old):
                    color = self.__diffirent[remainder]

                # Problemi trovati dalle regole: si colora solo la cella della traduzione
                if column == COLUMN_MAIN_TRANSLATE:
                    worst = rule_issues.worst(item)
                    if worst:
                        color = self.__rules[worst][remainder]

                selected = bool(option.state & QStyle.StateFlag.State_Selected)

                if column == COLUMN_MAIN_FLAG:
                    painter.fillRect(option.rect, self.__selection if selected else color)
                    self.__paint_chip(painter, option.rect, item.flag, selected)
                    return

                painter.fillRect(option.rect, color)

        except IndexError:
            pass

        super().paint(painter, option, index)

    def __paint_chip(self, painter, rect, flag, selected=False):
        colors = self.__chips.get(flag)
        if not colors:
            return
        background, text_color = colors
        if selected:
            # sulla riga selezionata l'etichetta diventa un velo chiaro con il colore del testo selezionato
            text_color = self.__palette.SELECTION_TEXT
            veil = QColor(text_color)
            veil.setAlpha(55)
            background = veil

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        chip = rect.adjusted(5, 4, -5, -4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(chip, chip.height() / 2, chip.height() / 2)

        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(QColor(text_color))
        label = painter.fontMetrics().elidedText(self.__labels.get(flag, ''), Qt.TextElideMode.ElideRight,
                                                 chip.width() - 8)
        painter.drawText(chip, Qt.AlignmentFlag.AlignCenter, label)

        painter.restore()


def chip_labels():
    """Testi delle etichette di stato, nella lingua dell'interfaccia."""
    return {
        FLAG_UNVALIDATED: interface.text('TableView', 'To translate'),
        FLAG_PROGRESS: interface.text('TableView', 'Partial'),
        FLAG_VALIDATED: interface.text('TableView', 'Validated'),
        FLAG_TRANSLATED: interface.text('TableView', 'To validate'),
        FLAG_REPLACED: interface.text('TableView', 'Replaced'),
    }


class DictionaryDelegatePaint(QStyledItemDelegate):

    def __init__(self, parent=None):
        super().__init__(parent)

        palette = palettes.current()
        self.__colors = [QColor(palette.TRANSLATED_TABLEVIEW), QColor(palette.TRANSLATED_TABLEVIEW_ODD)]

    def paint(self, painter, option, index):
        painter.fillRect(option.rect, self.__colors[index.row() % 2])
        super().paint(painter, option, index)


class HeaderProxy(QProxyStyle):

    def __init__(self, parent=None):
        super().__init__(parent)

        palette = palettes.current()
        self.theme_name = palette.BASE

        self.text_color = QColor(palette.TEXT)

    def drawControl(self, element, option, painter, widget=None):
        if element == QStyle.ControlElement.CE_HeaderLabel:
            sort_option = option.sortIndicator
            rect = option.rect

            text_width = option.fontMetrics.horizontalAdvance(option.text)
            text_height = option.fontMetrics.height()
            text_rect = QRect(rect.left() + (rect.width() - text_width) / 2,
                              rect.top() + 1 + (rect.height() - text_height) / 2,
                              text_width, text_height)
            painter.setPen(self.text_color)
            painter.drawText(text_rect, option.text)

            sort_icon = None
            if sort_option == QStyleOptionHeader.SortIndicator.SortDown:
                sort_icon = QIcon(f':/images/{self.theme_name}/arrow_down.png').pixmap(10, 6)
            elif sort_option == QStyleOptionHeader.SortIndicator.SortUp:
                sort_icon = QIcon(f':/images/{self.theme_name}/arrow_up.png').pixmap(10, 6)

            if sort_icon:
                sort_rect = QRect(rect.left() + (rect.width() - sort_icon.width()) / 2,
                                  rect.top(), sort_icon.width(), sort_icon.height())
                painter.drawPixmap(sort_rect, sort_icon)

        else:
            super().drawControl(element, option, painter, widget)
