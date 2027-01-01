# -*- coding: utf-8 -*-
"""Guida "il primo mod in 3 passi": Lingo dice che cosa fare, accende il pulsante giusto e va avanti da solo.

Parte da sola al primo avvio (chi aggiorna conosce gia' Lingo: per loro resta nel menu Aiuto); si puo' saltare.
"""

from singletons.config import config
from singletons.interface import interface
from singletons.state import app_state
from utils.constants import FLAG_UNVALIDATED

OFF, OPEN, TRANSLATE, SAVE, DONE = range(5)
ACTIONS = {OPEN: ('load_file', 'scan_mods'), TRANSLATE: ('translate',), SAVE: ('put_in_game', 'save'), DONE: ()}


def _t(text: str) -> str:
    return interface.text('FirstMod', text)


class FirstModMixin:
    """Si aggiunge a MainWindow."""

    def first_mod_setup(self) -> None:
        self.first_mod_step = OFF
        self.__left = 0                      # righe da tradurre quando e' cominciato il secondo passo
        self.__checked = False
        self.guidebar.action_clicked.connect(self.first_mod_clicked)
        self.guidebar.skip_clicked.connect(self.first_mod_end)
        self.action_first_mod.triggered.connect(self.first_mod_begin)
        signals = app_state.packages_storage.signals
        signals.loaded.connect(lambda *_: self.first_mod_opened())
        signals.cleared.connect(lambda *_: self.first_mod_closed())
        self.colorbar.counts.connect(lambda *_: self.first_mod_progress())

    def first_mod_retranslate(self) -> None:
        self.action_first_mod.setText(_t('Your first mod in 3 steps') + '...')
        if self.first_mod_step != OFF:
            self.first_mod_show(self.first_mod_step)

    def first_mod_start(self) -> None:
        """All'apertura della finestra: solo la prima volta in assoluto."""
        if self.__checked:
            return
        self.__checked = True
        if not config.value('assistant', 'first_mod') and not config.value('assistant', 'met'):
            self.first_mod_begin()

    def first_mod_begin(self) -> None:
        if app_state.packages_storage.enabled:
            self.first_mod_opened(True)
        else:
            self.first_mod_show(OPEN)

    @staticmethod
    def __untranslated() -> int:
        return sum(1 for i in app_state.packages_storage.items() if i.flag == FLAG_UNVALIDATED)

    def first_mod_opened(self, begin: bool = False) -> None:
        if begin or self.first_mod_step == OPEN:
            self.__left = self.__untranslated()
            self.first_mod_show(TRANSLATE if self.__left else SAVE)

    def first_mod_closed(self) -> None:
        if self.first_mod_step in (TRANSLATE, SAVE):
            self.first_mod_show(OPEN)

    def first_mod_progress(self) -> None:
        if self.first_mod_step == TRANSLATE and app_state.packages_storage.enabled and self.__untranslated() < self.__left:
            self.first_mod_show(SAVE)

    def first_mod_saved(self) -> None:
        if self.first_mod_step in (TRANSLATE, SAVE):
            config.set_value('assistant', 'first_mod', True)
            self.first_mod_show(DONE)

    def first_mod_end(self) -> None:
        config.set_value('assistant', 'first_mod', True)
        self.__light(OFF)
        self.first_mod_step = OFF
        self.guidebar.setVisible(False)

    def first_mod_clicked(self, number: int) -> None:
        if self.first_mod_step == DONE:
            self.first_mod_end()
            return
        names = ACTIONS.get(self.first_mod_step, ())
        if number < len(names):
            getattr(self, 'action_' + names[number]).trigger()

    def __light(self, step: int) -> None:
        """Il pulsante da premere e' colorato anche nella barra laterale."""
        for names in ACTIONS.values():
            for name in names[:1]:
                action = getattr(self, 'action_' + name)
                wanted = name in ACTIONS.get(step, ())[:1]
                if wanted or self.sidebar.alerted(action):
                    self.sidebar.set_alert(action, action.text().replace('&', '').rstrip('.') if wanted else '')

    def first_mod_show(self, step: int) -> None:
        self.first_mod_step = step
        title = {OPEN: _t('Step 1 of 3: open a mod'), TRANSLATE: _t('Step 2 of 3: translate'), SAVE: _t('Step 3 of 3: save'),
                 DONE: _t('Well done: your first mod is translated!')}[step]
        text = {
            OPEN: _t("Hi, I'm Lingo! Choose the .package file of a mod, or let me look in your Mods folder and tell you which ones "
                     "need a translation."),
            TRANSLATE: _t('Choose who translates and press the start button. Google is fine to begin with: it is free and needs no account.'),
            SAVE: _t('Have a look at the translations: double-click a row to correct it. Then press "Put it in the game": I keep a '
                     'copy of the original mod. If you prefer a separate file, press "Save".'),
            DONE: _t('Start the game and take a look. You can find this guide again in the Help menu.')}[step]
        labels = [_t('Finish')] if step == DONE else [getattr(self, 'action_' + n).text().replace('&', '').rstrip('.')
                                                      for n in ACTIONS[step]]
        self.guidebar.show_step(title, text, labels, '' if step == DONE else _t('Skip the guide'))
        self.__light(step)
