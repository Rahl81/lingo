# -*- coding: utf-8 -*-

import html

from PySide6.QtCore import Qt, QElapsedTimer, QObject, QThreadPool, QRunnable, QTimer, Signal, Slot
from PySide6.QtWidgets import QDialog, QLabel
from typing import Union, List

from windows.ui.translate_dialog import Ui_TranslateDialog

from storages.records import MainRecord

from themes import palettes

import engines
from engines import check_placeholders, genders, leftover, memory, fallback, obey, prompt, spending
from engines.ai_base import AiEngine
from engines.http import cancel_event, CODICE_ANNULLATO
from engines.rules import fix_text
from singletons.config import config
from singletons.interface import interface
from singletons.messages import msg
from singletons.rule_issues import rule_issues
from singletons.signals import progress_signals, color_signals
from singletons.state import app_state
from singletons.translator import translator
from singletons.undo import undo
from storages.recovery import recovery
from windows import mymemory_offer, spending_question
from utils import app_log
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
    progress = Signal(int, int)       # numero del gruppo, righe già pronte
    outcome = Signal(int, int, int)   # righe tradotte, da rivedere, non tradotte
    warning = Signal(str)
    error = Signal(str)
    limit = Signal(str)               # raggiunto il tetto di spesa
    rows_done = Signal(object)        # righe per cui il motore ha risposto


class BatchTranslateWorker(QRunnable):

    def __init__(self, chunk: Union[MainRecord, List[MainRecord]], engine: str, number: int = 0):
        super().__init__()

        self.number = number

        self.chunk = chunk
        self.engine = engine
        self.common = None                # parole comuni di tutto il mod (engines/leftover.py)

        self.signals = TranslateSignals()

    def __flag_problems(self, item: MainRecord, problems: list):
        """Segnaposto alterati, o riga rimasta nella lingua originale: resta 'da rivedere' e l'utente viene avvisato."""
        if not problems and obey.without_engine(text_to_edit(item.source)) is None:
            if obey.left_as_is(item.source, item.translate):
                problems = [msg('left in the original language: check it')]
            else:
                english = leftover.left(text_to_edit(item.source), text_to_edit(item.translate), self.common)
                if english:
                    problems = [leftover.message(english)]
        if problems:
            item.flag = FLAG_PROGRESS
            anteprima = item.source[:40] + ('...' if len(item.source) > 40 else '')
            self.signals.warning.emit(msg('To review "{}": {}', anteprima, '; '.join(problems)))

    def __obeyed(self, source: str, translated: str) -> tuple:
        """Più righe in una richiesta: ognuna si controlla da sola, e quella che non rispetta codici o glossario si rifà."""
        decided = obey.without_engine(source)
        if decided is not None:
            return decided, []
        translated = fix_text(source, translated)
        problems = check_placeholders(source, translated) + obey.problems(source, translated) \
            + genders.problems(translated, source=source)
        ignored = translated == source and obey.only_genders(source)     # per il gruppo i tag di genere sono codici
        if (problems or ignored or obey.lost_numbers(source, translated)) and not cancel_event.is_set():
            again = translator.translate(self.engine, source)
            if again.status_code == 200:
                return again.text, list(again.warnings)
        return translated, problems

    def run(self):
        if cancel_event.is_set():            # Stop già premuto: i gruppi in coda finiscono senza fare niente
            self.signals.finished.emit()
            return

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

        response = engines.translate(self.engine, combined_text, enforce=False) if is_fast \
            else translator.translate(self.engine, combined_text)

        if response.status_code == 200:
            translated_text = response.text

            if is_fast:
                # engines.translate() restituisce gli a capo come \n letterale (formato STBL): si divide su quello
                translated_texts = translated_text.split('\\n')

                if len(translated_texts) == len(chunk):
                    for i, item in enumerate(chunk):
                        undo.wrap(item)
                        translated_text, problems = self.__obeyed(text_strings[i], translated_texts[i])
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
            cancel_event.set()               # subito, da qui: aspettando la finestra partirebbe un'altra richiesta a vuoto

        rows = chunk if is_fast else [chunk]
        if response.status_code == 200:
            recovery.record(rows)
            self.signals.rows_done.emit(rows)
        review = sum(1 for i in rows if i.flag == FLAG_PROGRESS)
        done = len(rows) if response.status_code == 200 else 0
        if response.status_code != CODICE_ANNULLATO:
            self.signals.progress.emit(self.number, len(rows))
            self.signals.outcome.emit(done - min(done, review), min(done, review), len(rows) - done)
        self.signals.finished.emit()


class AiBatchWorker(QRunnable):
    """Traduce un gruppo di righe con un motore IA (più stringhe per richiesta)."""

    def __init__(self, items: List[MainRecord], engine: AiEngine, number: int = 0):
        super().__init__()
        self.number = number
        self.items = items
        self.engine = engine
        self.common = None
        self.signals = TranslateSignals()

    @staticmethod
    def __preview(text: str) -> str:
        return text[:40] + ('...' if len(text) > 40 else '')

    def run(self):
        if cancel_event.is_set():
            self.signals.finished.emit()
            return

        sources = [item.source for item in self.items]
        result = self.engine.translate_texts(
            sources, on_progress=lambda done, total: self.signals.progress.emit(
                self.number, done * len(sources) // max(1, total)),
            should_stop=lambda: msg('Translation stopped.') if cancel_event.is_set() else None, common=self.common)
        ok = review = failed = 0
        note = fallback.translate_refused(result, self.engine.name)
        if note:
            self.signals.warning.emit(note)

        for item in self.items:
            translation = result.translations.get(item.source)
            if translation is None:
                if item.source.strip() and item.source in result.failed and not cancel_event.is_set() \
                        and not result.stopped:
                    failed += 1
                    app_log.row_problem(item, 'Riga non tradotta', result.failed[item.source])
                    if not result.error:         # un errore che ferma tutto si dice una volta sola, non riga per riga
                        self.signals.warning.emit(
                            msg('Not translated "{}": {}', self.__preview(item.source), result.failed[item.source]))
                continue
            undo.wrap(item)
            item.translate = translation
            problems = result.warnings.get(item.source)
            if not problems and obey.without_engine(item.source) is None and obey.left_as_is(item.source, translation):
                problems = [msg('left in the original language: check it')]
            item.flag = FLAG_PROGRESS if problems else auto_flag()
            if problems:
                review += 1
                app_log.row_problem(item, 'Riga da rivedere', '; '.join(map(str, problems)))
                self.signals.warning.emit(msg('To review "{}": {}', self.__preview(item.source), '; '.join(problems)))
            else:
                ok += 1

        recovery.record([i for i in self.items if i.source in result.translations])
        self.signals.progress.emit(self.number, len(self.items))
        self.signals.outcome.emit(ok, review, failed)
        why = spending.stop_reason(self.engine)
        if why and not cancel_event.is_set():
            self.signals.limit.emit(why)
            cancel_event.set()
        if result.error and result.status_code != CODICE_ANNULLATO and not cancel_event.is_set():
            self.signals.error.emit(result.error)
            cancel_event.set()

        self.signals.finished.emit()


AI_GROUP_SIZE = 60


def ai_groups(items: List[MainRecord], engine: AiEngine) -> List[List[MainRecord]]:
    """Gruppi di righe per un motore IA: piccoli se il modello gira sul PC, così i risultati si vedono presto."""
    max_items, max_chars = min(AI_GROUP_SIZE, engine.group_items), engine.group_chars
    groups, chars = [[]], 0
    for item in items:
        if groups[-1] and (len(groups[-1]) >= max_items or chars + len(item.source) > max_chars):
            groups.append([])
            chars = 0
        groups[-1].append(item)
        chars += len(item.source)
    return groups


class TranslateDialog(QDialog, Ui_TranslateDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)

        self.cb_api.currentIndexChanged.connect(self.change_api)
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
        self.__meter = None

        self.__done = {}               # gruppo -> righe pronte
        self.__total = 0
        self.__counts = [0, 0, 0]
        self.__stopping = False
        self.__first_answer = False
        self.__clock = QElapsedTimer()
        self.__ticker = QTimer(self)   # il tempo che scorre dice che il programma sta lavorando
        self.__ticker.setInterval(1000)
        self.__ticker.timeout.connect(self.__show_progress)

        self.lbl_engine = QLabel(self)                     # il motore in uso si deve vedere bene
        self.lbl_engine.setStyleSheet('font-weight: bold')
        row = self.cb_api.parentWidget().layout()
        bottom = next(row.itemAt(i).layout() for i in range(row.count())
                      if row.itemAt(i).layout() and row.itemAt(i).layout().indexOf(self.cb_api) >= 0)
        bottom.insertWidget(bottom.indexOf(self.cb_api), self.lbl_engine)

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
        self.lbl_engine.setText(interface.text('WelcomeDialog', 'Translation engine'))
        self.log_box.setTitle(interface.text('TranslateDialog', 'Log'))
        self.cb_skip_dict.setText(interface.text('TranslateDialog', 'Translate from scratch (do not use the dictionaries)'))
        self.cb_skip_dict.setToolTip(interface.text('TranslateDialog', 'The engine translates every selected string, ignoring what the dictionaries already know. The dictionaries are not changed.'))

    @property
    def busy(self) -> bool:
        return self.__translating

    def engine_name(self) -> str:
        return self.cb_api.currentData() or self.cb_api.currentText()

    def showEvent(self, event):
        if self.__translating:         # finestra riaperta a lavoro in corso: le scelte restano com'erano
            return
        engine = config.value('api', 'engine')
        self.cb_api.clear()
        for name in translator.engines:
            self.cb_api.addItem(engines.engine_label(name), name)
        engine_index = self.cb_api.findData(engine)
        self.cb_api.blockSignals(engine_index < 0)        # se il motore scelto non e' pronto resta la scelta salvata
        self.cb_api.setCurrentIndex(engine_index if engine_index >= 0 else 0)
        self.cb_api.blockSignals(False)
        self.check_api()
        if engine and engine_index < 0:
            self.__log = [self.__red(msg('{0} is not ready: {1} will be used. To set it up: Options > AI engines.',
                                         engines.engine_label(engine), self.cb_api.currentText()))]
            self.print_log()
        self.cb_skip_dict.setChecked(bool(config.value('translation', 'skip_dictionaries')))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def change_skip_dict(self):
        config.set_value('translation', 'skip_dictionaries', self.cb_skip_dict.isChecked())

    def change_api(self):
        if self.engine_name():
            config.set_value('api', 'engine', self.engine_name())
        self.check_api()

    def check_api(self):
        api = self.engine_name().lower()
        if api == 'deepl':
            self.rb_fast.setEnabled(True)
        else:
            self.rb_fast.setEnabled(False)
            self.rb_slow.setChecked(True)

    def translate_selection(self):
        """Apre la finestra e traduce subito le righe selezionate, senza passare dai dizionari (tasto destro > Traduci)."""
        if self.__translating:
            self.exec()
            return
        before = [b for b in (self.rb_all, self.rb_validated, self.rb_validated_partial, self.rb_partial) if b.isChecked()]
        self.rb_selection.setChecked(True)
        QTimer.singleShot(0, lambda: self.translate(from_scratch=True))
        self.exec()
        if before:
            before[0].setChecked(True)

    def translate(self, from_scratch: bool = False, only: list = None):
        """`only`: le righe da rifare con un altro motore (quelle rimaste quando Google ha smesso di rispondere)."""
        from_scratch = from_scratch or self.cb_skip_dict.isChecked()
        progress_signals.initiate.emit(interface.text('System', 'Translating...'), 0)

        if only is not None:
            items = only
        elif self.rb_selection.isChecked():
            items = app_state.tableview.selected_items()
        else:
            items = app_state.packages_storage.items()
            if self.rb_validated.isChecked():
                items = [i for i in items if i.flag in (FLAG_UNVALIDATED, FLAG_PROGRESS, FLAG_REPLACED)]
            elif self.rb_validated_partial.isChecked():
                items = [i for i in items if i.flag == FLAG_UNVALIDATED]
            elif self.rb_partial.isChecked():
                items = [i for i in items if i.flag in (FLAG_PROGRESS, FLAG_REPLACED)]

        if only is None and not self.rb_selection.isChecked():      # i testi da confermare solo se scelti a mano
            doubtful = getattr(app_state.packages_storage, 'doubtful', None)
            items = [i for i in items if doubtful is None or not doubtful(i)]

        if not items:
            progress_signals.finished.emit()
            return

        if only is None:                  # continuando con un altro motore il registro resta
            self.__log = []
            self.edt_log.clear()

        # Un errore nelle regole o nel glossario si dice subito: altrimenti verrebbero ignorati senza saperlo
        for problem in prompt.problems():
            self.__log.append(self.__red(problem))

        # Memoria di traduzione, per tutti i motori: quello che i dizionari già sanno non si manda al motore
        if from_scratch:
            found = memory.from_scratch([i.source for i in items])                 # nessuna ricerca nei dizionari
            self.__log.append(interface.text('TranslateDialog', 'Translating from scratch: the dictionaries are not used.'))
            if found.codes:
                self.__log.append(msg('{} internal codes of the mod left as they are.', found.codes))
        else:
            found = memory.lookup([i.source for i in items])

        engine = engines.get_engine(self.engine_name())
        first_call = 0.0
        reserve = fallback.usable_engine(engine.name) if isinstance(engine, AiEngine) else None
        if engine is not None and (engine.paid or spending_question.unknown_cost(reserve)):
            # quanto costa si dice prima di cambiare qualsiasi riga
            wanted = set(found.to_translate)
            to_send = [i for i in items if i.source in wanted]
            groups = len(ai_groups(to_send, engine)) if isinstance(engine, AiEngine) else 1
            system = len(engine.system_prompt()) if isinstance(engine, AiEngine) else 0
            agreed, first_call = spending_question.agree(self, engine, [i.source for i in to_send], system, groups, reserve)
            if not agreed:
                progress_signals.finished.emit()
                return

        items = memory.apply_to_items(items, found, on_change=undo.wrap, keep_codes=not from_scratch)
        if not from_scratch:
            self.__log.append(found.summary())
        self.print_log()

        if not items:
            undo.commit()
            rule_issues.check_items(app_state.packages_storage.items())
            color_signals.update.emit()
            app_state.tableview.refresh()
            progress_signals.finished.emit()
            return

        recovery.record([i for i in app_state.packages_storage.items() if i.source in found.hits])
        self.btn_translate.setText(interface.text('TranslateDialog', 'Stop translate'))

        self.__ai_engine = engine if isinstance(engine, AiEngine) else None

        if self.__ai_engine:
            chunk_items = ai_groups(items, self.__ai_engine)
        elif self.rb_fast.isChecked():
            chunk_items = split_by_char_limit(items, 1024)
        else:
            chunk_items = items

        self.__progress = len(chunk_items)
        self.__translating = True
        self.__error = False
        self.__warn_count = 0
        self.__rows_left = {id(i): i for i in items}
        self.__from_scratch = from_scratch
        log.info('Traduzione avviata: motore %s, %d stringhe in %d gruppi%s', self.engine_name(), len(items),
                 len(chunk_items), ', da zero (senza dizionari)' if from_scratch else '')
        cancel_event.clear()
        self.__meter = spending.start(first_call)

        self.__done, self.__counts, self.__total = {}, [0, 0, 0], len(items)
        self.__stopping = self.__first_answer = False
        self.cb_api.setEnabled(False)
        self.progress.setRange(0, 0)               # finché non arriva la prima riga la barra scorre
        self.progress.setVisible(True)
        self.lbl_progress.setVisible(True)
        self.__clock.start()
        self.__ticker.start()
        self.__show_progress()

        progress_signals.initiate.emit(interface.text('System', 'Translating...'), self.__progress)

        common = leftover.common_words(i.source for i in app_state.packages_storage.items())
        for number, chunk in enumerate(chunk_items):
            if self.__ai_engine:
                worker = AiBatchWorker(chunk, self.__ai_engine, number)
            else:
                worker = BatchTranslateWorker(chunk, self.engine_name(), number)
            worker.common = common
            worker.setAutoDelete(True)
            worker.signals.progress.connect(self.__rows_ready)
            worker.signals.outcome.connect(self.__add_outcome)
            worker.signals.warning.connect(self.__warning_translate_chunk)
            worker.signals.error.connect(self.__error_translate_chunk)
            worker.signals.limit.connect(self.__limit_reached)
            worker.signals.rows_done.connect(self.__forget_rows)
            worker.signals.finished.connect(self.__finished_translate_chunk)
            self.__pool.start(worker)

    @Slot(object)
    def __forget_rows(self, rows):
        for item in rows:
            self.__rows_left.pop(id(item), None)

    def __offer_mymemory(self):
        left = list(self.__rows_left.values())
        index = self.cb_api.findData(mymemory_offer.TO)
        if not left or index < 0 or not mymemory_offer.ask(self):
            return
        self.cb_api.blockSignals(True)          # solo per questa volta: il motore salvato resta quello di prima
        self.cb_api.setCurrentIndex(index)
        self.cb_api.blockSignals(False)
        self.check_api()
        self.translate(self.__from_scratch, only=left)

    def stop_translate(self):
        # Chi sta lavorando smette subito di aspettare la risposta, chi è in coda finisce senza fare niente: la finestra
        # non si ferma mai ad aspettarli, e il conto dei gruppi arriva a zero da solo
        cancel_event.set()
        self.__stopping = True
        self.btn_translate.setEnabled(False)
        self.__show_progress()

    @Slot(int, int)
    def __rows_ready(self, number: int, rows: int):
        if self.__stopping:
            return
        self.__done[number] = max(rows, self.__done.get(number, 0))
        if rows:
            self.__first_answer = True
        self.__show_progress()

    @Slot(int, int, int)
    def __add_outcome(self, ok: int, review: int, failed: int):
        self.__counts = [a + b for a, b in zip(self.__counts, (ok, review, failed))]

    def __show_progress(self):
        if not self.__translating:
            return
        seconds = self.__clock.elapsed() // 1000
        elapsed = f'{seconds // 60}:{seconds % 60:02d}'
        t = lambda s: interface.text('TranslateDialog', s)
        engine = engines.engine_label(self.engine_name()) + '  ·  '
        if self.__stopping:
            self.lbl_progress.setText(t('Stopping...'))
            return
        done = min(self.__total, sum(self.__done.values()))
        if self.__first_answer:
            self.progress.setRange(0, self.__total)
            self.progress.setValue(done)
            self.lbl_progress.setText(engine + t('{} of {} rows - {}').format(done, self.__total, elapsed))
        elif self.__ai_engine and self.__ai_engine.slow and seconds >= 5:
            self.lbl_progress.setText(engine + t('Waiting for the first answer ({}). The model is loading into memory: the first '
                                        'time it can take a few minutes.').format(elapsed))
        else:
            self.lbl_progress.setText(engine + t('Waiting for the first answer ({})...').format(elapsed))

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
            self.__ticker.stop()
            spending.finish(self.__meter)
            cancel_event.clear()          # altrimenti anche la prossima traduzione di una riga sola risulterebbe interrotta
            t = lambda s: interface.text('TranslateDialog', s)
            self.progress.setVisible(False)
            if self.__stopping and not self.__error:
                self.__log.append(t('Translation stopped: the rows already done are kept.'))
            self.lbl_progress.setText(t('Finished: {} translated, {} to review, {} not translated.').format(*self.__counts))
            if self.__counts != [0, 0, 0]:
                self.__log.append(self.lbl_progress.text())
            if self.__meter.spent:
                self.__log.append(t('Spent: about {} $.').format(spending.money(self.__meter.spent)))
            self.print_log()
            self.cb_api.setEnabled(True)
            self.btn_translate.setEnabled(True)
            self.btn_translate.setText(t('Translate'))
            color_signals.update.emit()
            progress_signals.finished.emit()
            if self.__error and mymemory_offer.possible(self.engine_name()):
                QTimer.singleShot(0, self.__offer_mymemory)

        if not self.__stopping or self.__progress == 0:
            app_state.tableview.refresh()
            progress_signals.increment.emit()

    @staticmethod
    def __red(text: str) -> str:
        return f'<span style="color: {palettes.current().TEXT_ERROR};">{html.escape(str(text))}</span>'

    @Slot(str)
    def __error_translate_chunk(self, text: str):
        log.error('Traduzione: errore del motore: %s', str(text)[:300])
        if not self.__error:
            self.__error = True
            self.__log.append(self.__red(text))
            self.print_log()
            self.stop_translate()

    @Slot(str)
    def __limit_reached(self, text: str):
        log.info('Traduzione fermata dal tetto di spesa')
        self.__log.append(self.__red(text))
        self.print_log()
        self.stop_translate()

    @Slot(str)
    def __warning_translate_chunk(self, text: str):
        self.__warn_count = getattr(self, '_TranslateDialog__warn_count', 0) + 1     # nel registro solo il numero, non i testi
        self.__log.append(html.escape(text))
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
