# -*- coding: utf-8 -*-
"""Il collegamento tra Lingo (widgets/assistant.py) e la finestra principale: frasi, menu delle azioni, mostra/nascondi."""

import os
import random
import time
from datetime import date, datetime

from PySide6.QtCore import QLocale, QThread, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMenu

from engines import assistant_chat, holidays, ollama_tools, robots
from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from themes import palettes
from widgets import hats
from widgets.assistant import ASSISTANT_NAME, QAssistant
from widgets import room
from utils.constants import KOFI_URL, STAR_URL
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

# azioni della finestra che Lingo sa lanciare (nell'ordine del menu)
ACTIONS = ('load_file', 'scan_mods', 'translate', 'check_translations', 'glossary', 'options', 'guide')

TIPS = (
    'Tip: press F6 for the focus view, one string at a time.',
    'Tip: "Scan mods" tells you which of your mods still need a translation.',
    'Tip: the dictionaries translate for free the strings you already translated before.',
    'Tip: after translating, "Check translations" fixes the gender tags and spots problems.',
    'Tip: save often, so nothing gets lost!',
    'Tip: you can drag a .package file onto the window to open it.',
    'Tip: in Options, tab "AI engines", you can set up Ollama: free, on your own computer.',
    'Tip: right-click a string to see more actions.',
)
SAVED = ('Saved! Good work.', 'Saved. Nothing is lost!', 'All safe on disk.')


def room_labels() -> dict:
    """Stanze che si possono scegliere: nome interno (o file dell'utente) -> testo."""
    t = lambda s: interface.text('Room', s)
    labels = {room.LIBRARY: t('Library'), room.CLASSROOM: t('Classroom'), room.NIGHT: t('Study at night'),
              room.GARDEN: t('Garden'), room.PLAIN: t('Simple'), room.CHRISTMAS: t('Christmas')}
    feasts = {holidays.NEW_YEAR: t('New Year'), holidays.CARNIVAL: t('Carnival'),
              holidays.VALENTINE: t("Valentine's Day"), holidays.EASTER: t('Easter'), holidays.SUMMER: t('Summer'),
              holidays.HALLOWEEN: t('Halloween')}
    labels.update({name: label for name, label in feasts.items() if room.has_image(name)})
    labels.update({name: os.path.splitext(name)[0] for name in room.own_images()})
    return labels


_threads = []          # lavori in corso: restano vivi finche' non finiscono


class ChatWorker(QThread):
    """Fa la domanda a Ollama senza bloccare la finestra."""
    done = Signal(str, object, str)          # risposta, azione proposta, errore ('' se va bene)

    def __init__(self, question, history, configured_model, language, file_open, button_names=None, parent=None):
        super().__init__(parent)
        self.args = (question, history, configured_model, language, file_open, button_names)

    def run(self):
        question, history, configured, language, file_open, button_names = self.args
        installed = ollama_tools.installed_models()
        if installed is None:
            self.done.emit('', None, assistant_chat.NO_OLLAMA)
            return
        model = assistant_chat.pick_model(installed, configured)
        if not model:
            self.done.emit('', None, assistant_chat.NO_MODEL)
            return
        try:
            text, action = assistant_chat.ask(question, history, model, language, file_open, button_names)
        except RuntimeError as e:
            self.done.emit('', None, str(e) or assistant_chat.FAILED)
            return
        self.done.emit(text, action, '')


class WarmWorker(QThread):
    """Carica il modello in memoria mentre l'utente scrive la domanda."""

    def __init__(self, configured_model, parent=None):
        super().__init__(parent)
        self.configured = configured_model

    def run(self):
        installed = ollama_tools.installed_models()
        model = assistant_chat.pick_model(installed, self.configured)
        if model:
            assistant_chat.warm_up(model)


def stop_threads() -> None:
    """All'uscita: lascia finire i lavori in corso (poco), poi li ferma; senza questo Qt segnala un errore."""
    for thread in list(_threads):
        if thread.isRunning() and not thread.wait(1500):
            thread.terminate()
            thread.wait(500)


def _keep(thread):
    _threads.append(thread)
    thread.finished.connect(lambda t=thread: _threads.remove(t) if t in _threads else None)
    thread.finished.connect(thread.deleteLater)
    thread.start()


DONATE_FIRST = 5 * 60        # secondi dall'avvio al primo invito
DONATE_EVERY = 60 * 60       # poi uno per ogni ora di utilizzo

DONATE_PHRASES = (
    'Psst... all this translating is overheating my circuits. If you like Lingo, a coffee is always welcome. '
    'No obligation: I work all the same!',
    'My creator runs on coffee, I run on your clicks. Fancy offering one on Ko-fi? Only if you feel like it!',
    'No subscriptions, no tricks: just a little robot holding an empty cup. Donations are appreciated, never due.',
)
# ogni tanto, al posto del caffe': una stella non costa niente
STAR_PHRASE = "If you like me, give me a star on GitHub: it's free and it helps a lot!"


class AssistantMixin:
    """Si aggiunge a MainWindow: crea Lingo e lo tiene d'occhio."""

    def assistant_setup(self) -> None:
        self.assistant = QAssistant(self.centralWidget())
        self.assistant.menu_provider = self.assistant_menu
        self.assistant.chosen.connect(self.assistant_chosen)
        self.assistant.moved.connect(self.assistant_moved)
        self.assistant.tip_wanted.connect(self.assistant_tip)
        self.assistant.question_asked.connect(self.assistant_question)
        self.assistant.action_clicked.connect(self.assistant_action_clicked)
        self.assistant.ask_opened.connect(self.assistant_warm_up)
        self.room.set_room(self.room_today())
        self.__holiday_timer = QTimer(self)              # anche se Lingo resta aperto oltre la mezzanotte
        self.__holiday_timer.timeout.connect(self.room_refresh)
        self.__holiday_timer.start(60_000)
        self.room.menu_wanted.connect(self.room_menu)
        self.assistant.set_size(str(config.value('assistant', 'size') or ''))
        self.assistant.set_robot(robots.load(str(config.value('assistant', 'model') or '')))
        self.__chat_history = []
        QApplication.instance().aboutToQuit.connect(stop_threads)
        self.__chat_busy = False
        self.__chat_action = None
        self.hat_refresh()
        self.assistant.still = bool(config.value('assistant', 'still'))
        self.assistant.quiet = bool(config.value('assistant', 'quiet'))
        self.__assistant_started = False
        self.action_donate.triggered.connect(self.donate_open)
        self.__donate_at = time.monotonic() + DONATE_FIRST      # poi ogni ora di utilizzo
        self.__donate_timer = QTimer(self)
        self.__donate_timer.timeout.connect(lambda: self.donate_tick(time.monotonic()))
        self.__donate_timer.start(30_000)

        self.action_assistant.triggered.connect(self.assistant_toggle)
        self.action_assistant.setChecked(bool(config.value('assistant', 'shown')))
        self.assistant.setVisible(False)             # si mostra in assistant_start, a finestra pronta

        storage = app_state.packages_storage
        storage.signals.loaded.connect(self.assistant_on_loaded)

    def hat_refresh(self) -> None:
        if getattr(self, 'assistant', None) is not None:
            self.assistant.set_hat(self.hat_today())

    def hat_today(self) -> str:
        """Il cappello dello sfondo della festa; con il tema Natale, quello di Natale."""
        name = self.room.name
        if not hats.image(name).isNull():
            return name
        return 'christmas' if self.xmas_theme() else ''

    @staticmethod
    def xmas_theme() -> bool:
        return palettes.current().NAME == 'xmas'

    def assistant_on_loaded(self, *args) -> None:
        QTimer.singleShot(900, self.assistant_loaded)

    def assistant_text(self, text: str) -> str:
        return interface.text('Assistant', text)

    def assistant_retranslate(self) -> None:
        self.action_assistant.setText(self.assistant_text('Show assistant'))
        self.action_donate.setText(interface.text('Donate', 'Support Lingo on Ko-fi'))
        self.assistant.setToolTip(ASSISTANT_NAME)

    # --- avvio e posizione ----------------------------------------------------------------------------------------

    def assistant_start(self) -> None:
        """Chiamata quando la finestra e' visibile: lo mette al suo posto e saluta."""
        if self.__assistant_started:
            return
        self.__assistant_started = True
        x, y = config.value('assistant', 'x'), config.value('assistant', 'y')
        if isinstance(x, int) and isinstance(y, int) and x >= 0 and y >= 0:
            self.assistant.move(x, y)
            self.assistant.clamp()
        else:
            self.assistant.put_default()
        self.room_apply()
        if not self.action_assistant.isChecked():
            return
        self.assistant.setVisible(True)
        self.assistant.raise_()
        QTimer.singleShot(1200, self.assistant_greet)

    def assistant_greet(self) -> None:
        if not self.assistant.isVisible():
            return
        if not config.value('assistant', 'met'):
            config.set_value('assistant', 'met', True)
            text = self.assistant_text('Hello! I am {}, your translation helper. Click me and I will help; '
                                       'you can drag me wherever you like.').format(ASSISTANT_NAME)
        elif self.xmas_theme():
            text = self.assistant_text('Merry Christmas! Shall we translate something under the tree?')
        else:
            hour = datetime.now().hour
            key = ('Good morning! Shall we translate something?' if hour < 13 else
                   'Good afternoon! Shall we translate something?' if hour < 19 else
                   'Good evening! Shall we translate something?')
            text = self.assistant_text(key)
        self.assistant.say(text, wave=True, happy=True)

    # --- la stanza ------------------------------------------------------------------------------------------------

    @staticmethod
    def in_room() -> bool:
        return config.value('assistant', 'place') != 'free'

    def room_apply(self) -> None:
        """La stanza c'e' sempre, anche quando Lingo gira per la finestra; sparisce solo se si nasconde l'assistente."""
        self.room.setVisible(self.action_assistant.isChecked())
        self.centralWidget().layout().activate()
        self.assistant.settle(self.room, free=not self.in_room())
        self.assistant.raise_()

    @staticmethod
    def room_today(day: date = None) -> str:
        """Lo sfondo da mostrare oggi: quello della festa, oppure quello scelto."""
        return holidays.background(str(config.value('assistant', 'room') or ''), day or date.today(),
                                   bool(config.value('assistant', 'holidays')),
                                   str(config.value('assistant', 'holiday_skip') or ''), room.has_image)

    def room_refresh(self, day: date = None) -> None:
        name = self.room_today(day)
        if (name or room.LIBRARY) != self.room.name:
            self.room.set_room(name)
            self.hat_refresh()

    def room_holidays(self, on: bool) -> None:
        """Accende o spegne il cambio automatico per le feste."""
        config.set_value('assistant', 'holidays', bool(on))
        config.set_value('assistant', 'holiday_skip', '')
        self.room_refresh()

    def room_choose(self, name: str) -> None:
        config.set_value('assistant', 'room', name)
        # scelto durante una festa: si vede subito, e la festa non lo ricopre
        config.set_value('assistant', 'holiday_skip', holidays.skip_key(date.today()))
        self.room.set_room(name)
        self.hat_refresh()

    def room_menu(self, position) -> None:
        menu = QMenu(self)
        for name, label in room_labels().items():
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(name == self.room.name)
            action.setData(name)
        menu.addSeparator()
        automatic = menu.addAction(interface.text('Room', 'Change the background for holidays'))
        automatic.setCheckable(True)
        automatic.setChecked(bool(config.value('assistant', 'holidays')))
        chosen = QAssistant.run_menu(menu, position)
        if chosen is automatic:
            self.room_holidays(automatic.isChecked())
        elif chosen is not None:
            self.room_choose(chosen.data())

    def robot_choose(self, robot_id: str) -> None:
        """Cambia assistente: si vede subito. Nome vuoto, pacchetto mancante o rovinato = il Lingo di base."""
        robot = robots.load(robot_id)
        config.set_value('assistant', 'model', robot.id if robot else '')
        self.assistant.set_robot(robot)
        if self.assistant.isVisible():
            self.assistant.say(self.assistant_text('Here I am again!'), 3000, wave=True)

    def robot_dialog(self, parent=None) -> None:
        from windows.robot_dialog import RobotDialog
        RobotDialog(self.robot_choose, parent or self).exec()

    def assistant_free(self, free: bool) -> None:
        config.set_value('assistant', 'place', 'free' if free else 'room')
        self.room_apply()

    def assistant_moved(self) -> None:
        if self.in_room():
            center = self.assistant.geometry().center()
            if self.room.geometry().contains(center):
                self.assistant.stand_at_home()               # rimesso giu' nella stanza: torna al suo posto
                return
            self.assistant_free(True)                        # l'ha portato fuori l'utente: ora e' libero
        elif self.assistant.inside_den():
            self.assistant.visit()                           # libero, rimesso nella stanza: ci resta un po', poi riesce
        config.set_value('assistant', 'x', int(self.assistant.x()))
        config.set_value('assistant', 'y', int(self.assistant.y()))

    # --- mostra / nascondi ----------------------------------------------------------------------------------------

    def assistant_toggle(self) -> None:
        shown = self.action_assistant.isChecked()
        config.set_value('assistant', 'shown', shown)
        if shown:
            self.room_apply()
            self.assistant.setVisible(True)
            self.assistant.raise_()
            self.assistant.say(self.assistant_text('Here I am again!'), wave=True, happy=True)
        elif self.assistant.isVisible():
            self.assistant.say(self.assistant_text('I will be in the View menu if you need me!'), 2200)
            QTimer.singleShot(2300, self.assistant_hide_if_unchecked)

    def assistant_hide_if_unchecked(self) -> None:
        if not self.action_assistant.isChecked():
            self.assistant.setVisible(False)
            self.room_apply()

    # --- menu al clic ---------------------------------------------------------------------------------------------

    def assistant_menu(self) -> list:
        entries = [('ask', self.assistant_text('Ask Lingo...'), None), None]
        for name in ACTIONS:
            action = getattr(self, 'action_' + name, None)
            if action is not None and action.isEnabled():
                entries.append((name, action.text().replace('&', ''), None))
        entries.append(None)
        entries.append(('tip', self.assistant_text('Give me a tip'), None))
        entries.append(None)
        entries.append(('robot', interface.text('RobotDialog', 'Choose your assistant...'), None))
        if self.assistant.player is not None:                    # il Lingo di base ha una grandezza sola
            names = (('normal', 'Small'), ('large', 'Large'), ('huge', 'Very large'))
            entries.append(('size', self.assistant_text('Size'),
                            [('size_' + n, self.assistant_text(t), n == self.assistant.size_name) for n, t in names]))
        entries.append(('free', self.assistant_text('Let me walk around the window'), not self.in_room()))
        if not self.in_room():
            entries.append(('still', self.assistant_text('Stay still'), self.assistant.still))
        entries.append(('quiet', self.assistant_text('Do not talk on your own'), self.assistant.quiet))
        entries.append(('hide', self.assistant_text('Hide'), None))
        return entries

    def assistant_chosen(self, key: str) -> None:
        if key == 'ask':
            self.assistant.open_ask(self.assistant_text('Type a question and press Enter...'))
        elif key == 'tip':
            self.assistant_tip(force=True)
        elif key == 'robot':
            self.robot_dialog()
        elif key.startswith('size_'):
            config.set_value('assistant', 'size', key[5:])
            self.assistant.set_size(key[5:])
        elif key == 'free':
            self.assistant_free(self.in_room())
        elif key == 'still':
            self.assistant.still = not self.assistant.still
            config.set_value('assistant', 'still', self.assistant.still)
        elif key == 'quiet':
            self.assistant.quiet = not self.assistant.quiet
            config.set_value('assistant', 'quiet', self.assistant.quiet)
        elif key == 'hide':
            self.action_assistant.setChecked(False)
            self.assistant_toggle()
        elif key in ACTIONS:
            self.assistant.say(self.assistant_text('Here we go!'), 1600, happy=True)
            QTimer.singleShot(0, getattr(self, 'action_' + key).trigger)

    # --- frasi ----------------------------------------------------------------------------------------------------

    def assistant_tip(self, force: bool = False) -> None:
        """Un consiglio: se non c'e' nessun file aperto ricorda come aprirne uno."""
        if not self.assistant.isVisible() or (self.assistant.quiet and not force):
            return
        package = app_state.packages_storage.current_package
        options = [self.assistant_text(t) for t in TIPS]
        if not package and not self.__tip_shown_empty():
            text = self.assistant_text('Nothing open yet. Press "Load file" or drag a .package here!')
        else:
            text = random.choice(options)
        self.assistant.say(text, wave=force)

    def __tip_shown_empty(self) -> bool:
        """Il suggerimento 'non c'e' niente di aperto' una volta si e' una volta no: non deve diventare noioso."""
        self.__assistant_empty_flip = not getattr(self, '_AssistantMixin__assistant_empty_flip', False)
        return self.__assistant_empty_flip

    # --- donazioni (sempre facoltative) ---------------------------------------------------------------------------

    def donate_open(self) -> None:
        QDesktopServices.openUrl(QUrl(KOFI_URL))

    def star_open(self) -> None:
        QDesktopServices.openUrl(QUrl(STAR_URL))

    def donate_tick(self, now: float) -> bool:
        """Quando e' ora, Lingo lo dice; se e' nascosto, zitto o impegnato aspetta. True se ha parlato."""
        if now < self.__donate_at or not config.value('assistant', 'donations'):
            return False
        lingo = self.assistant
        if (not lingo.isVisible() or lingo.quiet or lingo.bubble.isVisible() or lingo.ask_box.isVisible()
                or QApplication.activeModalWidget() is not None):
            return False
        self.__donate_at = now + DONATE_EVERY
        phrase = random.choice(DONATE_PHRASES + (STAR_PHRASE,))
        star = phrase == STAR_PHRASE
        self.__chat_action = 'star' if star else 'donate'
        lingo.say(interface.text('Donate', phrase), 25_000, wave=True, happy=True,
                  action_label=interface.text('Donate', 'Show me how' if star else 'Offer a coffee'))
        return True

    def assistant_loaded(self) -> None:
        if not self.assistant.isVisible() or self.assistant.quiet:
            return
        try:
            count = sum(1 for _ in app_state.packages_storage.items())
        except Exception:
            return
        if count:
            self.assistant.say(self.assistant_text('Great, I opened {} strings. Where shall we start?').format(count),
                               happy=True)

    def assistant_saved(self) -> None:
        if self.assistant.isVisible() and not self.assistant.quiet:
            self.assistant.say(self.assistant_text(random.choice(SAVED)), 3000, happy=True)

    # --- chat con Ollama (locale) ---------------------------------------------------------------------------------

    @staticmethod
    def assistant_configured_model() -> str:
        return str(config.value('ai_openai', 'model') or '') if config.value('ai_openai', 'preset') == 'ollama' else ''

    @staticmethod
    def assistant_language_name() -> str:
        locale = QLocale(str(config.value('interface', 'language') or 'en_US'))
        name = QLocale.languageToString(locale.language())
        return name if name and name != 'C' else 'English'

    def assistant_button_names(self) -> list:
        """I nomi dei pulsanti come li vede l'utente (nella sua lingua), cosi' il modello non li traduce a modo suo."""
        names = []
        for name in ACTIONS:
            action = getattr(self, 'action_' + name, None)
            if action is not None and action.text():
                names.append('"' + action.text().replace('&', '').rstrip('.') + '"')
        return names

    def assistant_warm_up(self) -> None:
        """La casella si e' aperta: intanto Ollama carica il modello, cosi' la risposta arriva subito."""
        _keep(WarmWorker(self.assistant_configured_model()))

    def assistant_question(self, question: str) -> None:
        if self.__chat_busy:
            self.assistant.say(self.assistant_text('I am still thinking about the last question!'), 3000)
            return
        self.__chat_busy = self.assistant.thinking = True
        self.assistant.say(self.assistant_text('Let me think...'), 180000)
        worker = ChatWorker(question, list(self.__chat_history), self.assistant_configured_model(),
                            self.assistant_language_name(), bool(app_state.packages_storage.current_package),
                            self.assistant_button_names())
        self.__chat_question = question
        worker.done.connect(self.assistant_answered)      # metodo della finestra: Qt lo stacca da solo se la finestra sparisce
        _keep(worker)

    def assistant_answered(self, text: str, action, error: str) -> None:
        self.assistant_answer(self.__chat_question, text, action, error)

    def assistant_answer(self, question: str, text: str, action, error: str) -> None:
        self.__chat_busy = self.assistant.thinking = False
        self.assistant.shut_up()
        if error:
            if error == assistant_chat.NO_OLLAMA:
                self.assistant_say_action('To answer questions I need Ollama. You can install it in Options, tab '
                                          '"AI engines".', 'options')
            elif error == assistant_chat.NO_MODEL:
                self.assistant_say_action('Ollama has no model yet. You can download one in Options, tab '
                                          '"AI engines".', 'options')
            else:
                self.assistant.say(self.assistant_text('Sorry, I could not answer. Try again in a moment.'))
            return
        self.__chat_history.append((question, text))
        del self.__chat_history[:-assistant_chat.HISTORY_TURNS]
        self.assistant_say_action(text, action, translate=False)

    def assistant_say_action(self, text: str, action, translate: bool = True) -> None:
        """Dice la frase e, se c'e' un'azione adatta, mette nel fumetto il pulsante per eseguirla."""
        label = ''
        self.__chat_action = None
        found = getattr(self, 'action_' + action, None) if action else None
        if found is not None and found.isEnabled():
            self.__chat_action = action
            label = self.assistant_text('Open: {}').format(found.text().replace('&', '').rstrip('.'))
        self.assistant.say(self.assistant_text(text) if translate else text,
                           milliseconds=max(9000, 2600 + 70 * len(text)) if label else 0, happy=True, action_label=label)

    def assistant_action_clicked(self) -> None:
        if self.__chat_action:
            action, self.__chat_action = self.__chat_action, None
            if action == 'donate':
                self.donate_open()
            elif action == 'star':
                self.star_open()
            else:
                self.assistant_chosen(action)
