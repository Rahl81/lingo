# -*- coding: utf-8 -*-

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QPushButton, QVBoxLayout

from themes import palettes
from utils import icons

WIDTH_COMPACT = 60
WIDTH_WIDE = 208

# Altezza dei pulsanti (comandi, voci rientrate); quella ridotta serve quando la finestra e' bassa
HEIGHTS = (42, 32)
HEIGHTS_DENSE = (32, 27)

DANGER, DANGER_TEXT = '#c62828', '#ffffff'         # rosso con la scritta bianca: si legge in tutti i temi


def capitalize_words(text):
    """Maiuscola a inizio di ogni parola ('Controlla traduzioni' -> 'Controlla Traduzioni'); il resto non cambia."""
    return ' '.join(word[:1].upper() + word[1:] for word in text.split(' '))


class QSideBar(QFrame):
    """Barra laterale: ogni pulsante fa partire un'azione del menu (stesso testo, stesso stato attivo).

    Due modalita': compatta (solo icone) ed estesa (icona e scritta). Il pulsante in alto passa dall'una all'altra.
    """

    wide_toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName('sidebar')
        self.setFixedWidth(WIDTH_COMPACT)

        self.__layout = QVBoxLayout(self)
        self.__layout.setContentsMargins(8, 10, 8, 10)
        self.__layout.setSpacing(4)

        self.__wide = False
        self.buttons = []                 # (pulsante, azione) dei soli pulsanti che fanno partire un'azione
        self.menu_buttons = []            # (pulsante, menu) dei pulsanti che aprono un menu
        self.__labels = {}                # pulsante -> funzione che dice la scritta
        self.__names = {}                 # pulsante -> nome dell'icona
        self.__subs = set()               # voci rientrate sotto un altro pulsante
        self.__dense = False
        self.__danger = set()             # pulsanti rossi (chiudere il mod)
        self.__alerts = {}                # pulsante -> testo dell'avviso (pulsante colorato)
        self.toggle_button = None
        self.toggle_texts = ('', '')      # (scritta se compatta, scritta se estesa)

        self.setProperty('wide', False)

    @property
    def wide(self):
        return self.__wide

    def __new_button(self, name, sub=False):
        button = QPushButton(self)
        button.setIcon(icons.icon(name))
        button.setIconSize(QSize(17, 17) if sub else QSize(22, 22))
        button.setFlat(True)
        button.setAutoDefault(False)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.setFixedWidth(WIDTH_WIDE - 20 if self.__wide else WIDTH_COMPACT - 18)
        self.__layout.addWidget(button)
        self.__names[button] = name
        if sub:
            self.__subs.add(button)
        self.__style(button)
        return button

    def add_toggle(self, name, collapse_text, expand_text):
        """Pulsante che passa dalla barra compatta a quella estesa (e viceversa)."""
        button = self.__new_button(name)
        button.clicked.connect(lambda _checked=False: self.set_wide(not self.__wide, True))
        self.toggle_button = button
        self.toggle_texts = (expand_text, collapse_text)
        self.__labels[button] = lambda: self.toggle_texts[1 if self.__wide else 0]
        self.__refresh_button(button, tooltip=lambda: self.toggle_texts[1 if self.__wide else 0])
        return button

    @staticmethod
    def __popup(button, menu):
        # il menu si apre di fianco al pulsante (con setMenu() lo stile sposterebbe icona e scritta)
        menu.popup(button.mapToGlobal(QPoint(button.width() + 4, 0)))

    def add_action(self, action, name, label=None, menu=None, sub=False, danger=False):
        """'label' (funzione) cambia la scritta rispetto a quella dell'azione del menu.

        Con 'menu' il pulsante apre quel menu invece di far partire l'azione; scritta e stato attivo restano quelli
        dell'azione. Con 'sub' e' una voce piu' piccola, rientrata sotto il pulsante precedente. Con 'danger' e' rosso
        finche' si puo' premere.
        """
        button = self.__new_button(name, sub)
        button.setCheckable(action.isCheckable())
        if danger:
            self.__danger.add(button)
        if menu is None:
            button.clicked.connect(lambda _checked=False, a=action: a.trigger())
        else:
            button.clicked.connect(lambda _checked=False, b=button, m=menu: self.__popup(b, m))
        self.buttons.append((button, action))
        self.__labels[button] = label or (lambda a=action: a.text().replace('&', '').rstrip('.').strip())

        action.changed.connect(lambda b=button, a=action: self.__sync(b, a))
        self.__sync(button, action)
        return button

    def add_menu(self, menu, name):
        """Pulsante che apre un menu (con la stessa scritta del titolo del menu)."""
        button = self.__new_button(name)
        button.clicked.connect(lambda _checked=False, b=button, m=menu: self.__popup(b, m))
        self.menu_buttons.append((button, menu))
        self.__labels[button] = lambda m=menu: m.title().replace('&', '').strip()
        self.__refresh_button(button, tooltip=self.__labels[button])
        return button

    def add_stretch(self):
        self.__layout.addStretch(1)

    def add_separator(self):
        line = QFrame(self)
        line.setObjectName('sidebarline')
        line.setFixedHeight(1)
        self.__layout.addSpacing(4)
        self.__layout.addWidget(line)
        self.__layout.addSpacing(4)

    def set_wide(self, wide, notify=False):
        wide = bool(wide)
        if wide != self.__wide:
            self.__wide = wide
            self.setFixedWidth(WIDTH_WIDE if wide else WIDTH_COMPACT)
            self.setProperty('wide', wide)
            # larghezza e allineamento sono impostati su ogni pulsante: non dipendono dal ricalcolo dello stile
            for button in self.findChildren(QPushButton):
                button.setFixedWidth(WIDTH_WIDE - 20 if wide else WIDTH_COMPACT - 18)
                self.__style(button)
            self.updateGeometry()
        self.refresh()
        if notify:
            self.wide_toggled.emit(self.__wide)

    def __set_dense(self, dense):
        if dense != self.__dense:
            self.__dense = dense
            for button in self.__names:
                self.__style(button)

    def __content_height(self, heights):
        """Altezza che serve a tutti i pulsanti con le altezze date."""
        margins = self.__layout.contentsMargins()
        total = margins.top() + margins.bottom() + self.__layout.spacing() * (self.__layout.count() - 1)
        for i in range(self.__layout.count()):
            widget = self.__layout.itemAt(i).widget()
            if widget in self.__names:
                total += heights[1 if widget in self.__subs else 0]
            else:
                total += widget.height() if widget else self.__layout.itemAt(i).minimumSize().height()
        return total

    def minimumSizeHint(self):
        # la finestra puo' abbassarsi fino ai pulsanti ridotti: le voci in piu' non la costringono a essere piu' alta
        return QSize(self.width(), self.__content_height(HEIGHTS_DENSE))

    def sizeHint(self):
        return QSize(self.width(), self.__content_height(HEIGHTS))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.__set_dense(event.size().height() < self.__content_height(HEIGHTS))

    def set_alert(self, action, text=''):
        """Colora il pulsante dell'azione per avvisare (testo = suggerimento); con testo vuoto torna normale."""
        for button, a in self.buttons:
            if a is not action:
                continue
            if text:
                self.__alerts[button] = text
            else:
                self.__alerts.pop(button, None)
            self.__style(button)
            self.__sync(button, action)

    def alerted(self, action):
        return any(a is action and b in self.__alerts for b, a in self.buttons)

    def __style(self, button):
        sub = button in self.__subs
        height = (HEIGHTS_DENSE if self.__dense else HEIGHTS)[1 if sub else 0]
        css = f'min-height: {height}px; max-height: {height}px;'
        if self.__wide:
            css += f' text-align: left; padding-left: {34 if sub else 10}px;'
        name = self.__names.get(button)
        if button in self.__alerts:
            palette = palettes.current()
            button.setIcon(QIcon(icons.pixmap(name, palette.BUTTON_DEFAULT_TEXT)))
            css = (f'background: {palette.BUTTON_DEFAULT}; color: {palette.BUTTON_DEFAULT_TEXT}; '
                   f'font-weight: bold; {css}')
        elif button in self.__danger and button.isEnabled():
            button.setIcon(QIcon(icons.pixmap(name, DANGER_TEXT)))
            css = f'background: {DANGER}; color: {DANGER_TEXT}; font-weight: bold; {css}'
        elif name:
            button.setIcon(icons.icon(name))
        button.setStyleSheet(css)

    def refresh(self):
        """Rilegge le scritte (dopo un cambio di lingua) e le mette o toglie secondo la modalita'."""
        for button, action in self.buttons:
            self.__sync(button, action)
        for button, _menu in self.menu_buttons:
            self.__refresh_button(button, tooltip=self.__labels[button])
        if self.toggle_button is not None:
            self.__refresh_button(self.toggle_button, tooltip=self.__labels[self.toggle_button])

    def __refresh_button(self, button, tooltip, shortcut=''):
        label = capitalize_words(self.__labels[button]())
        if button in self.__subs:
            # la voce rientrata ha meno spazio: una scritta troppo lunga finisce con i puntini (intera nel suggerimento)
            label = button.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, WIDTH_WIDE - 20 - 34 - 17 - 18)
        button.setText(f'  {label}' if self.__wide and label else '')
        text = self.__alerts.get(button) or (tooltip() if callable(tooltip) else tooltip)
        button.setToolTip(f'{text} ({shortcut})' if shortcut else text)

    def __sync(self, button, action):
        button.setEnabled(action.isEnabled())
        if button in self.__danger:
            self.__style(button)
        if button.isCheckable():
            button.setChecked(action.isChecked())
        self.__refresh_button(button, tooltip=self.__labels[button], shortcut=action.shortcut().toString())
