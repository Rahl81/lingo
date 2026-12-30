# -*- coding: utf-8 -*-

import os
import json
import glob
import shutil
from PySide6.QtCore import QObject, Signal, QThreadPool, QRunnable

from packer import Packer, safe_decompress

from engines import consistency

from models.dictionary import Model, ProxyModel

from singletons.config import config
from singletons.interface import interface
from singletons.signals import progress_signals, storage_signals
from singletons.state import app_state
from storages.recovery import recovery
from utils.app_log import log
from utils.functions import text_to_stbl
from utils.safe_write import keep_backup, replacing
from utils.constants import *


class StorageSignals(QObject):
    updated = Signal()


class UpdaterWorker(QRunnable):

    def __init__(self, item):
        super().__init__()

        self.item = item

        self.signals = StorageSignals()

    def run(self):
        source = text_to_stbl(self.item.source)
        translate = text_to_stbl(self.item.translate)
        found = self._update_or_append(source, translate)
        if not found:
            app_state.dictionaries_storage.model.append(['-', source, translate, len(source)])
        storage_signals.updated.emit()

    @staticmethod
    def _update_or_append(source, translate):
        for model_item in app_state.dictionaries_storage.model.items:
            if model_item[RECORD_DICTIONARY_SOURCE] == source and model_item[RECORD_DICTIONARY_PACKAGE] == '-':
                model_item[RECORD_DICTIONARY_TRANSLATE] = translate
                return True
        return False


class DictionariesStorage:

    def __init__(self) -> None:
        self.model = Model()
        self.proxy = ProxyModel()
        self.proxy.setSourceModel(self.model)

        self.directory = config.value('dictionaries', 'dictpath')
        if not self.directory:
            self.directory = os.path.abspath('./dictionary')

        self.loaded = False
        self.damaged = []          # nomi dei .dct illeggibili trovati all'ultimo caricamento

        self.signals = StorageSignals()

        self.__sid = {}
        self.__sources = {}
        self.__hash = {}

        self.__pool = QThreadPool()

    def search(self, sid: int = None, source: str = None) -> list:
        if sid:
            return self.__sid.get(sid, [])
        elif source:
            # se l'utente ha scelto una traduzione tra più note (Incoerenze dei dizionari), vale solo quella
            return consistency.apply_choice(source, self.__sources.get(source, []))
        return []

    def load(self):
        dictionary_files = glob.glob(os.path.join(self.directory, '*.dct'))

        if dictionary_files:
            progress_signals.initiate.emit(interface.text('System', 'Loading dictionaries...'), len(dictionary_files))

            self.damaged = []
            for filename in dictionary_files:
                dictionary_name = os.path.splitext(os.path.basename(filename))[0]

                try:
                    version, items = self.read_file(filename)
                    self.read_dictionary(dictionary_name, version, items)
                except Exception as e:      # un dizionario rovinato non deve bloccare tutti gli altri
                    self.damaged.append(os.path.basename(filename))
                    log.warning('Dizionario illeggibile, lo salto: %s (%s)', os.path.basename(filename), e)

                progress_signals.increment.emit()

            if self.damaged:
                log.warning('%d dizionari illeggibili su %d (file danneggiati o vuoti)', len(self.damaged),
                            len(dictionary_files))

            self.model.append(list(self.__hash.values()))
            self.signals.updated.emit()

            self.__hash.clear()

            progress_signals.finished.emit()

        self.loaded = True

    @staticmethod
    def read_file(filename: str):
        """(versione, voci) di un file .dct; solleva un errore se il file e' rovinato."""
        with open(filename, 'rb') as fp:
            packer = Packer(fp.read(), mode='r')

        if packer.get_raw_bytes(3) == b'DCT':
            version = packer.get_byte()
            items = packer.get_json()
        else:
            content = safe_decompress(packer.get_content()).decode('utf-8')
            version = 1
            items = json.loads(content)
        return version, items

    def read_dictionary(self, dictionary_name: str, version: int, items: list) -> None:
        name = dictionary_name.lower()

        for item in self.current_format(version, items):
            if item[1] and item[1] != item[2]:
                self.update_hash(name, item)

    @staticmethod
    def current_format(version: int, items: list) -> list:
        """Le voci di un dizionario di qualunque versione come [id, originale, traduzione, commento]."""
        for item in items:
            if version == 1:
                item[0] = int(item[0], 16)
                item.append(0)

            if version < 3:
                item.append('')

            if version < 4:
                item.pop(3)
        return items

    def rows_of(self, name: str) -> list:
        """Tutte le voci del dizionario di un mod, anche quelle lasciate uguali all'originale; [] se non c'e' o e' rovinato."""
        path = os.path.join(self.directory, name + '.dct')
        if not os.path.isfile(path):
            return []
        try:
            return self.current_format(*self.read_file(path))
        except Exception as e:
            log.warning('Dizionario illeggibile, lo salto: %s (%s)', os.path.basename(path), e)
            return []

    def merge(self, name: str, rows: dict) -> None:
        """Aggiunge o aggiorna righe {id: (originale, traduzione)} nel dizionario di un mod; le altre voci restano."""
        path = os.path.join(self.directory, name + '.dct')
        items = self.rows_of(name)
        if not items and os.path.isfile(path):
            keep_backup(path)                      # rovinato o vuoto: si rifa', ma il file di prima resta
        left = dict(rows)
        for item in items:
            if item[0] in rows:
                source, translation = rows[item[0]]
                item[1], item[2] = text_to_stbl(source), text_to_stbl(translation)
                left.pop(item[0], None)
        items += [[sid, text_to_stbl(source), text_to_stbl(translation), ''] for sid, (source, translation) in left.items()]
        self.__write(name, items)

        key = name.lower()                         # e subito in memoria, senza ricaricare tutti i dizionari
        for sid, (source, translation) in rows.items():
            source, translation = text_to_stbl(source), text_to_stbl(translation)
            self.__sid[sid] = [v for v in self.__sid.get(sid, []) if v[0] != key]
            if source and source != translation:
                self.__sid[sid].insert(0, (key, source, translation, ''))
                known = self.__sources.setdefault(source, [])
                if translation not in known:
                    known.append(translation)
                    self.model.append([[key, source, translation, len(source)]])

    def update_hash(self, name: str, item: list):
        self.__sid.setdefault(item[0], []).append((name, item[1], item[2], item[3]))

        if item[1] not in self.__sources:
            self.__sources[item[1]] = []
        if item[2] not in self.__sources[item[1]]:
            self.__sources[item[1]].append(item[2])

        k = f'{item[1]}__{item[2]}'
        if k not in self.__hash:
            self.__hash[k] = [name, item[1], item[2], len(item[1])]

    def update(self, item):
        if not item.compare():
            worker = UpdaterWorker(item)
            worker.setAutoDelete(True)
            self.__pool.start(worker)

    def save(self, force: bool = False, multi: bool = False):
        storage = app_state.packages_storage
        package = storage.current_package
        if multi or package is None:
            for p in storage.packages:
                if p.modified or force:
                    self.save_standalone(p.name, storage.items(key=p.key))
                    p.modify(False)
                    recovery.forget(p.key)
        elif package is not None and (package.modified or force):
            self.save_standalone(package.name, storage.items(key=package.key))
            package.modify(False)
            recovery.forget(package.key)

    def save_standalone(self, name, items):
        _items = []

        for item in items:
            if item.flag != FLAG_UNVALIDATED and item.source:
                _items.append([
                    item.id,
                    text_to_stbl(item.source),
                    text_to_stbl(item.translate),
                    item.comment
                ])

        self.__write(name, _items)

    def __write(self, name: str, items: list) -> None:
        if not os.path.isdir(self.directory):
            os.mkdir(self.directory)

        path = os.path.join(self.directory, name + '.dct')

        f = Packer(b'', mode='w')

        f.put_raw_bytes(b'DCT')
        f.put_byte(DICTIONARY_VERSION)

        f.put_json(items)

        self.__keep_previous(path)
        with replacing(path) as tmp:
            with open(tmp, 'wb') as fp:
                fp.write(f.get_content())

    def __keep_previous(self, path: str) -> None:
        """Il dizionario com'era prima resta accanto (.dct.bak); uno rovinato non prende il posto di una copia buona."""
        if not os.path.exists(path):
            return
        try:
            self.read_file(path)
        except Exception as e:
            log.warning('Dizionario illeggibile, non ne faccio la copia: %s (%s)', os.path.basename(path), e)
            return
        with replacing(path + '.bak') as tmp:
            shutil.copy2(path, tmp)
