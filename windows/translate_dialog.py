# -*- coding: utf-8 -*-

from PySide6.QtCore import Qt, QObject, QThreadPool, QRunnable, Signal, Slot
from PySide6.QtWidgets import QDialog
from typing import Union, List

from windows.ui.translate_dialog import Ui_TranslateDialog

from storages.records import MainRecord

from themes import palettes

import engines
from engines import check_placeholders, memory, fallback
from engines.ai_base import AiEngine
from engines.http import cancel_event, CODICE_ANNULLATO
from singletons.config import config
from singletons.interface import interface
from singletons.rule_issues import rule_issues
from singletons.signals import progress_signals, color_signals
from singletons.state import app_state
from singletons.translator import translator
from singletons.undo import undo
from utils.app_log import log
from utils.functions import text_to_stbl, text_to_edit
from utils.constants import *


def split_by_char_limit(items: List[MainRecord], char_limit: int = 256) -> list:
    result = []
    current_chunk = []
    current_length = 0

    for item in items:
        text_length = len(item.source)
        if current_length + text_length > char_limit:
            result.append(current_chunk)
            current_chunk = [item]
            current_length = text_length
        else:
            current_chunk.append(item)
            current_length += text_length

    if current_chunk:
        result.append(current_chunk)

    return result


def auto_flag() -> int:
    """Stato di una riga appena tradotta in automatico: convalidata (come nel programma originale) o solo 'tradotta'.
    Le righe con problemi (segnaposto rovinati...) diventano comunque 'da rivedere'."""
    return FLAG_VALIDATED if config.value('translation', 'auto_validate') else FLAG_TRANSLATED


class TranslateSignals(QObject):
    finished = Signal()
    warning = Signal(str)
    error = Signal(str)


class BatchTranslateWorker(QRunnable):

    def __init__(self, chunk: Union[MainRecord, List[MainRecord]], engine: str):
        super().__init__()

        self.chunk = chunk
        self.engine = engine

        self.signals = TranslateSignals()

    def __flag_problems(self, item: MainRecord, problems: list):
        """Segnaposto alterati: la riga resta 'da rivedere' (non convalidata) e l'utente viene avvisato."""
        if problems:
            item.flag = FLAG_PROGRESS
            anteprima = item.source[:40] + ('...' if len(item.source) > 40 else '')
            self.signals.warning.emit(f'Da rivedere "{anteprima}": ' + '; '.join(problems))

    def run(self):
        chunk = self.chunk
        is_fast = not isinstance(chunk, MainRecord)

        if is_fast:
            text_strings = []

            for item in chunk:
                text_string = text_to_edit(item.source)
                hex_replacement_n = r"\x0a"
                hex_replacement_r = r"\x0d"
                text_string = text_string.replace("\n", hex_replacement_n)
                text_string = text_string.replace("\r", hex_replacement_r)
                text_strings.append(text_string)

            combined_text = '\n'.join(text_strings)

        else:
            combined_text = text_to_edit(chunk.source)

        response = translator.translate(self.engine, combined_text)

        if response.status_code == 200:
            translated_text = response.text

            if is_fast:
                # engines.translate() restituisce gli a capo come \n letterale (formato STBL): si divide su quello
                translated_texts = translated_text.split('\\n')

                if len(translated_texts) == len(chunk):
                    for i, item in enumerate(chunk):
                        undo.wrap(item)
                        translated_text = translated_texts[i]
                        problems = check_placeholders(text_strings[i], translated_text)
                        hex_replacement_n = bytes(r"\x0a", 'utf-8').decode('unicode-escape')
                        hex_replacement_r = bytes(r"\x0d", 'utf-8').decode('unicode-escape')
                        translated_text = translated_text.replace("\\x0a", hex_replacement_n)
                        translated_text = translated_text.replace("\\x0d", hex_replacement_r)
                        item.translate = text_to_stbl(translated_text)
                        item.flag = auto_flag()
                        self.__flag_problems(item, problems)
                else:
                    self.signals.warning.emit(interface.text('TranslateDialog', 'Some lines could not be translated.'))

            else:
                undo.wrap(chunk)
                chunk.translate = text_to_stbl(translated_text)
                chunk.flag = auto_flag()
                self.__flag_problems(chunk, list(response.warnings))

        elif response.status_code != CODICE_ANNULLATO:
            self.signals.error.emit(response.text)

        self.signals.finished.emit()


class AiBatchWorker(QRunnable):
    """Traduce un gruppo di righe con un motore IA (più stringhe per richiesta)."""

    def __init__(self, items: List[MainRecord], engine: AiEngine):
        super().__init__()
        self.items = items
        self.engine = engine
        self.signals = TranslateSignals()

    @staticmethod
    def __preview(text: str) -> str:
        return text[:40] + ('...' if len(text) > 40 else '')

    def run(self):
        sources = [item.source for item in self.items]
        result = self.engine.translate_texts(
            sources, should_stop=lambda: 'Traduzione interrotta.' if cancel_event.is_set() else None)
        note = fallback.translate_refused(result, self.engine.name)
        if note:
            self.signals.warning.emit(note)

        for item in self.items:
            translation = result.translations.get(item.source)
            if translation is None:
                if item.source.strip() and item.source in result.failed:
                    self.signals.warning.emit(
                        f'Non tradotta "{self.__preview(item.source)}": {result.failed[item.source]}')
                continue
            undo.wrap(item)
            item.translate = translation
            problems = result.warnings.get(item.source)
            item.flag = FLAG_PROGRESS if problems else auto_flag()
            if problems:
                self.signals.warning.emit(f'Da rivedere "{self.__preview(item.source)}": ' + '; '.join(problems))

        if result.error and result.status_code != CODICE_ANNULLATO and not cancel_event.is_set():
            self.signals.error.emit(result.error)

        self.signals.finished.emit()


AI_GROUP_SIZE = 60


class TranslateDialog(QDialog, Ui_TranslateDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)

        self.cb_api.currentTextChanged.connect(self.change_api)
        self.cb_skip_dict.clicked.connect(self.change_skip_dict)

        self.btn_translate.clicked.connect(self.translate_click)
        self.btn_cancel.clicked.connect(self.cancel_click)

        # Una sola richiesta alla volta: più thread insieme fanno scattare il blocco 429 di Google
        self.__pool = QThreadPool()
        self.__pool.setMaxThreadCount(1)

        self.__progress = 0
        self.__translating = False
        self.__error = False
        self.__log = []
        self.__ai_engine = None

        self.check_api()

        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(interface.text('TranslateDialog', 'Batch translate'))
        self.rb_all.setText(interface.text('ImportDialog', 'Everything'))
        self.rb_validated.setText(interface.text('ImportDialog', 'Everything but already validated strings'))
        self.rb_validated_partial.setText(interface.text('ImportDialog',
                                                         'Everything but already validated and partial strings'))
        self.rb_partial.setText(interface.text('ImportDialog', 'Partial strings'))
        self.rb_selection.setText(interface.text('ImportDialog', 'Selection only'))
        self.btn_cancel.setText(interface.text('TranslateDialog', 'Cancel'))
        self.btn_translate.setText(interface.text('TranslateDialog', 'Translate'))
        self.rb_slow.setText(interface.text('TranslateDialog', 'Line-by-line translation'))
        self.rb_fast.setText(interface.text('TranslateDialog', 'Multiline translation'))
        self.lbl_slow.setText(interface.text('TranslateDialog', 'Slow but more accurate translation.'))
        self.lbl_fast.setText(interface.text('TranslateDialog', 'A faster, but perhaps less accurate translation.'))
        self.log_box.setTitle(interface.text('TranslateDialog', 'Log'))
        self.cb_skip_dict.setText(interface.text('TranslateDialog', 'Translate from scratch (do not use the dictionaries)'))
        self.cb_skip_dict.setToolTip(interface.text('TranslateDialog', 'The engine translates every selected string, ignoring what the dictionaries already know. The dictionaries are not changed.'))

    def showEvent(self, event):
        engine = config.value('api', 'engine')
        self.cb_api.clear()
        self.cb_api.addItems(translator.engines)
        engine_index = self.cb_api.findText(engine)
        self.cb_api.setCurrentIndex(engine_index if engine_index >= 0 else 0)
        self.cb_skip_dict.setChecked(bool(config.value('translation', 'skip_dictionaries')))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def change_skip_dict(self):
        config.set_value('translation', 'skip_dictionaries', self.cb_skip_dict.isChecked())

    def change_api(self):
        config.set_value('api', 'engine', self.cb_api.currentText())
        self.check_api()

    def check_api(self):
        api = self.cb_api.currentText().lower()
        if api == 'deepl':
            self.rb_fast.setEnabled(True)
        else:
            self.rb_fast.setEnabled(False)
            self.rb_slow.setChecked(True)

    def translate(self):
        progress_signals.initiate.emit(interface.text('System', 'Translating...'), 0)

        if self.rb_selection.isChecked():
            items = app_state.tableview.selected_items()
        else:
            items = app_state.packages_storage.items()
            if self.rb_validated.isChecked():
                items = [i for i in items if i.flag in (FLAG_UNVALIDATED, FLAG_PROGRESS, FLAG_REPLACED)]
            elif self.rb_validated_partial.isChecked():
                items = [i for i in items if i.flag == FLAG_UNVALIDATED]
            elif self.rb_partial.isChecked():
                items = [i for i in items if i.flag in (FLAG_PROGRESS, FLAG_REPLACED)]

        if not items:
            progress_signals.finished.emit()
            return

        self.__log = []
        self.edt_log.clear()

        # Memoria di traduzione, per tutti i motori: quello che i dizionari già sanno non si manda al motore
        if self.cb_skip_dict.isChecked():
            found = memory.MemoryLookup(to_translate=[i.source for i in items])    # traduzione da zero: nessuna ricerca nei dizionari
            self.__log.append(interface.text('TranslateDialog', 'Translating from scratch: the dictionaries are not used.'))
        else:
            found = memory.lookup([i.source for i in items])
        items = memory.apply_to_items(items, found, on_change=undo.wrap)
        if not self.cb_skip_dict.isChecked():
            self.__log.append(found.summary())
        self.print_log()

        if not items:
            undo.commit()
            rule_issues.check_items(app_state.packages_storage.items())
            color_signals.update.emit()
            app_state.tableview.refresh()
            progress_signals.finished.emit()
            return

        self.btn_translate.setText(interface.text('TranslateDialog', 'Stop translate'))

        engine = engines.get_engine(self.cb_api.currentText())
        self.__ai_engine = engine if isinstance(engine, AiEngine) else None

        if self.__ai_engine:
            chunk_items = [items[i:i + AI_GROUP_SIZE] for i in range(0, len(items), AI_GROUP_SIZE)]
        elif self.rb_fast.isChecked():
            chunk_items = split_by_char_limit(items, 1024)
        else:
            chunk_items = items

        self.__progress = len(chunk_items)
        self.__translating = True
        self.__error = False
        self.__warn_count = 0
        log.info('Traduzione avviata: motore %s, %d stringhe in %d gruppi%s', self.cb_api.currentText(), len(items),
                 len(chunk_items), ', da zero (senza dizionari)' if self.cb_skip_dict.isChecked() else '')
        cancel_event.clear()

        progress_signals.initiate.emit(interface.text('System', 'Translating...'), self.__progress)

        for chunk in chunk_items:
            if not self.__error:
                if self.__ai_engine:
                    worker = AiBatchWorker(chunk, self.__ai_engine)
                else:
                    worker = BatchTranslateWorker(chunk, self.cb_api.currentText())
                worker.setAutoDelete(True)
                worker.signals.warning.connect(self.__warning_translate_chunk)
                worker.signals.error.connect(self.__error_translate_chunk)
                worker.signals.finished.connect(self.__finished_translate_chunk)
                self.__pool.start(worker)

    def stop_translate(self):
        cancel_event.set()  # interrompe subito le pause di attesa del thread in corso
        self.__progress = self.__pool.activeThreadCount()
        self.__pool.clear()
        progress_signals.initiate.emit(interface.text('System',
                                                      'Stopping translate, waiting for the finish of the threads...'),
                                       self.__progress)
        self.__pool.waitForDone()

    @Slot()
    def __finished_translate_chunk(self):
        self.__progress -= 1
        if self.__progress == 0:
            undo.commit()
            rule_issues.check_items(app_state.packages_storage.items())   # colora le righe con problemi
            self.__progress = 0
            self.__translating = False
            log.info('Traduzione finita: %d avvisi%s', getattr(self, '_TranslateDialog__warn_count', 0),
                     ', interrotta da un errore' if self.__error else '')
            self.btn_translate.setText(interface.text('TranslateDialog', 'Translate'))
            color_signals.update.emit()
            progress_signals.finished.emit()

        app_state.tableview.refresh()
        progress_signals.increment.emit()

    @Slot(str)
    def __error_translate_chunk(self, text: str):
        log.error('Traduzione: errore del motore: %s', str(text)[:300])
        if not self.__error:
            self.__error = True
            color = palettes.current().TEXT_ERROR
            self.__log.append(f'<span style="color: {color};">{text}</span>')
            self.print_log()
            self.stop_translate()

    @Slot(str)
    def __warning_translate_chunk(self, text: str):
        self.__warn_count = getattr(self, '_TranslateDialog__warn_count', 0) + 1     # nel registro solo il numero, non i testi
        self.__log.append(text)
        self.print_log()

    def print_log(self):
        self.edt_log.setText('<br>'.join(self.__log))
        self.edt_log.verticalScrollBar().setValue(self.edt_log.verticalScrollBar().maximum())

    def translate_click(self):
        if not self.__translating:
            self.translate()
        else:
            self.stop_translate()

    def cancel_click(self):
        self.close()
