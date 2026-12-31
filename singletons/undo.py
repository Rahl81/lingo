# -*- coding: utf-8 -*-

from collections import namedtuple
from PySide6.QtCore import QObject, Signal

from storages.records import MainRecord

from singletons.state import app_state
from storages.recovery import recovery


class UndoSignals(QObject):
    updated = Signal()
    restored = Signal()


class UndoRecord(namedtuple('UndoRecord', 'items modified')):

    def restore(self):
        for item in reversed(self.items):      # la stessa riga due volte: vince lo stato piu' vecchio
            item[0].translate = item[1]
            item[0].translate_old = item[2]
            item[0].comment = item[3]
            item[0].flag = item[4]


class Undo:

    def __init__(self):
        self.__records = []
        self.__redo = []
        self.__wrapper = []

        self.signals = UndoSignals()

    @property
    def available(self) -> bool:
        return len(self.__records) > 0

    @property
    def redo_available(self) -> bool:
        return len(self.__redo) > 0

    def wrap(self, item: MainRecord) -> None:
        self.__wrapper.append((item, item.translate, item.translate_old, item.comment, item.flag))

    def commit(self) -> None:
        if not self.__wrapper:
            return

        wrapped, self.__wrapper = self.__wrapper, []        # una traduzione in corso puo' aggiungerne altre intanto
        packages = {}
        for item in wrapped:
            package_key = item[0].package
            packages.setdefault(package_key, []).append(item)

        records = {}
        for key, items in packages.items():
            package = app_state.packages_storage.find(key)
            records[key] = UndoRecord(items=items, modified=package.modified)
            package.modify()

        self.__records = self.__records[-49:] + [records]
        self.__redo = []                        # dopo una modifica nuova non c'e' piu' niente da ripetere
        recovery.record([item[0] for item in wrapped])

        self.signals.updated.emit()

    def restore(self) -> None:
        """Annulla l'ultimo passaggio."""
        self.__step(self.__records, self.__redo)

    def redo(self) -> None:
        """Ripete l'ultimo passaggio annullato."""
        self.__step(self.__redo, self.__records)

    def __step(self, taken: list, kept: list) -> None:
        if not taken:
            return
        opposite = {}
        for key, record in taken.pop().items():
            package = app_state.packages_storage.find(key)
            if not package:
                continue
            now, seen = [], set()
            for item in record.items:
                if id(item[0]) not in seen:
                    seen.add(id(item[0]))
                    now.append((item[0], item[0].translate, item[0].translate_old, item[0].comment, item[0].flag))
            opposite[key] = UndoRecord(items=now, modified=package.modified)
            record.restore()
            recovery.record([item[0] for item in record.items])
            package.modify(record.modified if package.modified else True)
        kept.append(opposite)
        self.signals.restored.emit()

    def clean(self, key: str = None) -> None:
        def without(steps: list) -> list:
            if not key:
                return []
            for records in steps:
                records.pop(key, None)
            return [records for records in steps if records]

        self.__records = without(self.__records)
        self.__redo = without(self.__redo)

        self.signals.updated.emit()


undo = Undo()
