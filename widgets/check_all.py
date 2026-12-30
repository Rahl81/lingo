# -*- coding: utf-8 -*-
"""Casella "tutti / nessuno" nell'intestazione di una colonna con le caselle di spunta."""

from typing import List

from PySide6.QtCore import QRect, QTimer, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QCheckBox, QStyle, QStyleOptionViewItem, QTableWidget, QTableWidgetItem

from singletons.interface import interface

SIDE, MARGIN = 16, 2


class CheckAll(QCheckBox):
    """Segue da sola le caselle della colonna: piena, vuota, o a meta' se ne sono spuntate solo alcune."""

    def __init__(self, table: QTableWidget, column: int = 0):
        header = table.horizontalHeader()
        super().__init__(header.viewport())
        self.table, self.column = table, column
        self.setTristate(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(SIDE + 2, SIDE + 2)
        self.setToolTip(interface.text('CheckAll', 'Select or deselect all'))
        self.later = QTimer(self)                  # un elenco lungo si riempie una casella alla volta: si guarda alla fine
        self.later.setSingleShot(True)
        self.later.timeout.connect(self.follow)
        model = table.model()
        for signal in (model.dataChanged, model.rowsInserted, model.rowsRemoved, model.modelReset, header.sectionResized,
                       header.geometriesChanged, table.horizontalScrollBar().valueChanged):
            signal.connect(self.__soon)
        self.clicked.connect(lambda _checked=False: self.set_all(self.checkState() == Qt.CheckState.Checked))
        self.follow()

    def __soon(self, *_args) -> None:
        self.later.start(0)

    def items(self) -> List[QTableWidgetItem]:
        found = (self.table.item(row, self.column) for row in range(self.table.rowCount()))
        return [i for i in found if i is not None and i.flags() & Qt.ItemFlag.ItemIsUserCheckable]

    def follow(self) -> None:
        items = self.items()
        ticked = sum(i.checkState() == Qt.CheckState.Checked for i in items)
        self.setCheckState(Qt.CheckState.Unchecked if not ticked else Qt.CheckState.Checked if ticked == len(items)
                           else Qt.CheckState.PartiallyChecked)
        self.setEnabled(bool(items))
        header = self.table.horizontalHeader()
        x = header.sectionViewportPosition(self.column)
        margin = min(MARGIN, max(0, (header.sectionSize(self.column) - self.width()) // 2))
        self.move(x + margin, (header.viewport().height() - self.height()) // 2)

    def nextCheckState(self) -> None:
        self.setCheckState(Qt.CheckState.Unchecked if self.checkState() == Qt.CheckState.Checked else Qt.CheckState.Checked)

    def set_all(self, on: bool) -> None:
        state = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
        changed = [i for i in self.items() if i.checkState() != state]
        self.table.blockSignals(True)              # la finestra rifa' i conti una volta sola, alla fine
        for item in changed:
            item.setCheckState(state)
        self.table.blockSignals(False)
        if changed:
            self.table.itemChanged.emit(changed[-1])

    def paintEvent(self, event) -> None:
        """Identica alle caselle delle righe, in tutti i temi; con solo alcune spuntate, un trattino."""
        painter = QPainter(self)
        option = QStyleOptionViewItem()
        option.rect = QRect(1, 1, SIDE, SIDE)
        option.state = QStyle.StateFlag.State_On if self.checkState() == Qt.CheckState.Checked else QStyle.StateFlag.State_Off
        if self.isEnabled():
            option.state |= QStyle.StateFlag.State_Enabled
        self.table.style().drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck, option, painter, self.table)
        if self.checkState() == Qt.CheckState.PartiallyChecked:
            painter.fillRect(QRect(5, 8, SIDE - 8, 2), self.table.palette().text().color())
