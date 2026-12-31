# -*- coding: utf-8 -*-
"""Pezzi della finestra Aiuto: il fumetto, Lingo disegnato, le schede solo testo e le righe cliccabili."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QSizePolicy, QTabBar, QVBoxLayout, QWidget

from themes import palettes
from utils import icons
from widgets.assistant import LOGICAL_H, LOGICAL_W, ROBOT_H, Pose, draw_robot

KEYBOARD = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)


def mix(a, b, amount):
    """Colore tra 'a' e 'b' (amount = quanto c'e' di 'b', da 0 a 1)."""
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * amount) for x, y in ((a.red(), b.red()), (a.green(), b.green()),
                                                             (a.blue(), b.blue())))).name()


def readable(color, toward, backgrounds, minimum=4.5):
    """Il colore dato, avvicinato a 'toward' quanto basta per leggersi su tutti gli sfondi."""
    for step in range(21):
        result = mix(color, toward, step / 20)
        if all(icons.contrast(result, b) >= minimum for b in backgrounds):
            break
    return result


class HelpColors:
    """Colori della finestra Aiuto, ricavati dal tema in uso."""

    def __init__(self, palette=None):
        p = palette or palettes.current()
        self.left, self.right = p.WINDOW, p.PLAIN_EDIT
        self.text, self.border = p.TEXT, p.BORDER_DARK
        self.hover, accent = p.BUTTON_HOVER, p.BORDER_FOCUS
        if p.NAME == 'dark':                        # il grigio del tema scuro ravvivato con l'azzurro di Lingo
            self.left, self.hover, accent = '#26282e', '#2a3654', '#4db8f0'
        if p.IS_DARK:
            self.bubble, self.bubble_text, self.bubble_border = '#e9f4fb', '#1b2540', '#e9f4fb'
        else:
            self.bubble = mix('#ffffff', accent, 0.10)
            self.bubble_text, self.bubble_border = p.TEXT, mix('#ffffff', accent, 0.45)
        self.accent = readable(accent, p.TEXT, (self.right, self.hover), 3.0)
        self.muted = readable(p.TEXT_MUTED, p.TEXT, (self.left, self.right, self.hover))


class SpeechBubble(QWidget):
    """Fumetto con gli angoli tondi e la punta in basso, verso Lingo."""

    TAIL = 14

    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self.__colors = colors
        self.label = QLabel(self)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet(f'color: {colors.bubble_text}; background: transparent; font-size: 15px;')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16 + self.TAIL)
        layout.addWidget(self.label)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)

    def set_text(self, text):
        self.label.setText(text)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(1, 1, self.width() - 2, self.height() - 2 - self.TAIL)
        shape = QPainterPath()
        shape.addRoundedRect(box, 16, 16)
        x, bottom = self.width() / 2, box.bottom()
        tail = QPainterPath(QPointF(x - 13, bottom - 1))
        tail.lineTo(x + 2, bottom + self.TAIL)
        tail.lineTo(x + 13, bottom - 1)
        tail.closeSubpath()
        p.setBrush(QColor(self.__colors.bubble))
        p.setPen(QPen(QColor(self.__colors.bubble_border), 1.2))
        p.drawPath(shape.united(tail))


class LingoPicture(QWidget):
    """Lingo di fronte, fermo; si rimpicciolisce se la finestra e' bassa."""

    HEIGHT = 290

    def __init__(self, hat=False, parent=None):
        super().__init__(parent)
        self.pose = Pose()
        self.pose.hat = 'christmas' if hat else ''
        # il disegno ha dello spazio sopra la testa: si toglie, tranne quello che serve al cappello
        self.__top = 8 if hat else 24
        self.setMinimumHeight(120)
        self.setMaximumHeight(round(self.HEIGHT * (LOGICAL_H - self.__top) / ROBOT_H))
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)

    def sizeHint(self):
        return QSize(250, self.maximumHeight())

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        height = LOGICAL_H - self.__top
        scale = min(self.height() / height, self.width() / LOGICAL_W)
        p.translate((self.width() - LOGICAL_W * scale) / 2, (self.height() - height * scale) / 2)
        p.scale(scale, scale)
        p.translate(0, -self.__top)
        draw_robot(p, self.pose)


class TextTabs(QTabBar):
    """Schede solo testo: quella attiva ha una riga colorata sotto."""

    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self.__colors = colors
        self.__keyboard = False
        self.setDrawBase(False)
        self.setExpanding(False)
        self.setElideMode(Qt.TextElideMode.ElideNone)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        tab = 'border: none; background: transparent; padding: 10px 4px 9px 4px; margin-right: 26px; font-size: 15px;'
        self.setStyleSheet(
            f'QTabBar::tab, QTabBar::tab:selected, QTabBar::tab:!selected, QTabBar::tab:last {{ {tab} }}'
            f'QTabBar::tab:selected {{ color: {colors.text}; border-bottom: 3px solid {colors.accent}; }}'
            f'QTabBar::tab:!selected {{ color: {colors.muted}; border-bottom: 3px solid transparent; }}'
            f'QTabBar::tab:!selected:hover {{ color: {colors.text}; }}')

    def focusInEvent(self, event):
        self.__keyboard = event.reason() in KEYBOARD
        super().focusInEvent(event)

    def keyPressEvent(self, event):
        self.__keyboard = True
        super().keyPressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.hasFocus() and self.__keyboard:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(self.__colors.accent), 1.4))
            p.drawRoundedRect(QRectF(self.tabRect(self.currentIndex())).adjusted(1, 4, -23, -7), 5, 5)


class HelpRow(QAbstractButton):
    """Riga con icona, titolo e descrizione. Senza 'clickable' e' solo da leggere."""

    def __init__(self, colors, icon, title, description, clickable=True, link=False, parent=None):
        super().__init__(parent)
        self.__colors = colors
        self.__clickable = clickable

        picture = QLabel(self)
        picture.setPixmap(icons.pixmap(icon, colors.accent, 24))
        self.title = QLabel(title, self)
        self.title.setStyleSheet(f'color: {colors.text}; background: transparent; font-size: 14px; font-weight: 600;')
        self.description = QLabel(description, self)
        self.description.setStyleSheet(f'color: {colors.muted}; background: transparent; font-size: 13px;')
        for label in (self.title, self.description):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
        for label in (picture, self.title, self.description):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(self.title)
        texts.addWidget(self.description)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 12, 8)
        layout.setSpacing(14)
        layout.addWidget(picture)
        layout.addLayout(texts, 1)
        if link:                                    # freccia: porta a una pagina internet
            arrow = QLabel(self)
            arrow.setPixmap(icons.pixmap('external', colors.muted, 16))
            arrow.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(arrow)

        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setAccessibleName(title)
        self.setAccessibleDescription(description)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        else:
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event):
        if not self.__clickable or not (self.underMouse() or self.hasFocus()):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.__colors.hover))
        p.drawRoundedRect(QRectF(self.rect()), 8, 8)
        p.setBrush(QColor(self.__colors.accent))
        p.drawRoundedRect(QRectF(0, 8, 4, self.height() - 16), 2, 2)


class HelpPage(QWidget):
    """Contenuto di una scheda: alto quanto serve alla larghezza che ha (la barra di scorrimento solo se occorre)."""

    def minimumSizeHint(self):
        layout = self.layout()
        if layout is None or self.width() < 1:
            return super().minimumSizeHint()
        return QSize(300, layout.heightForWidth(self.width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.updateGeometry()


def heading(colors, text):
    label = QLabel(text)
    label.setWordWrap(True)
    font = QFont(label.font())
    font.setWeight(QFont.Weight.DemiBold)
    label.setFont(font)
    label.setStyleSheet(f'color: {colors.text}; background: transparent; font-size: 17px; padding-left: 4px;')
    return label
