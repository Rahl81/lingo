# -*- coding: utf-8 -*-
"""Finestra "Aggiornamento disponibile": versioni, dimensione, novita' e scelta se scaricare.

Qui non si scarica nulla: exec() torna Accepted solo se l'utente preme il pulsante per scaricare.
"""

from PySide6.QtCore import QByteArray, QLocale, QRectF, QUrl, Qt
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPixmap, QTextDocument
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from engines import updater
from singletons.config import config
from singletons.interface import interface
from themes.palettes import resolve
from utils.constants import APP_VERSION, PROJECT_REPO
from utils.icons import icon


# il marchio di GitHub (Octicons, licenza MIT), bianco su un riquadro scuro
GITHUB_MARK = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="#ffffff" d="M8 0C3.58 0 0 3.58 '
               '0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09'
               '-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28'
               '-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82'
               '.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 '
               '2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 '
               '0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>')


def github_logo(size: int = 40, scale: float = 2.0) -> QPixmap:
    pixmap = QPixmap(int(size * scale), int(size * scale))
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(scale)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#1f2328'))
    painter.drawRoundedRect(QRectF(0, 0, size, size), 10, 10)
    margin = size * 0.18
    QSvgRenderer(QByteArray(GITHUB_MARK.encode())).render(painter, QRectF(margin, margin, size - 2 * margin, size - 2 * margin))
    painter.end()
    return pixmap


def size_text(size: int) -> str:
    if size <= 0:
        return '—'
    return QLocale().toString(size / (1024 * 1024), 'f', 1) + ' MB'


def page_url(release) -> str:
    """La pagina da aprire: solo del repository del progetto."""
    prefix = f'https://github.com/{PROJECT_REPO}/'
    return release.page if release.page.startswith(prefix) else updater.RELEASES_PAGE


class UpdateDialog(QDialog):

    def __init__(self, release, can_apply: bool, show_at_start: bool, parent=None):
        super().__init__(parent)
        self.release = release
        t = lambda s: interface.text('Update', s)
        colors = resolve(config.palette_name)
        self.setWindowTitle(t('Update available'))
        self.setMinimumWidth(560)
        self.resize(580, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(12)
        picture = QLabel()
        picture.setPixmap(icon('update', 36).pixmap(36, 36))
        head.addWidget(picture)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(t('Update available'))
        title.setStyleSheet('font-size: 15pt; font-weight: bold;')
        subtitle = QLabel(t('A new version of the program is available!'))
        subtitle.setStyleSheet(f'color: {colors.TEXT_MUTED};')
        titles.addWidget(title)
        titles.addWidget(subtitle)
        head.addLayout(titles, 1)
        layout.addLayout(head)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        chip_back, chip_text = colors.CHIP_VALIDATED
        self.values = []
        for caption, value, new in ((t('Current version'), APP_VERSION, False),
                                    (t('Available version'), release.version, True),
                                    (t('Size'), size_text(release.size), False)):
            card = QFrame()
            card.setObjectName('card')
            back = f'background: {chip_back};' if new else ''
            card.setStyleSheet(f'QFrame#card {{ border: 1px solid {colors.BORDER_DARK}; border-radius: 8px; {back} }}')
            inner = QVBoxLayout(card)
            inner.setSpacing(2)
            top = QLabel(caption)
            number = QLabel(value)
            top.setAlignment(Qt.AlignmentFlag.AlignCenter)
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            color = f'color: {chip_text};' if new else ''
            top.setStyleSheet(f'background: transparent; {color or f"color: {colors.TEXT_MUTED};"}')
            number.setStyleSheet(f'background: transparent; font-size: 13pt; font-weight: bold; {color}')
            inner.addWidget(top)
            inner.addWidget(number)
            self.values.append(number)
            cards.addWidget(card, 1)
        layout.addLayout(cards)

        layout.addWidget(QLabel('<b>' + t('What is new in this version') + '</b>'))
        self.notes = QTextBrowser()
        self.notes.setOpenLinks(False)                  # le novita' si leggono soltanto
        # formattate (titoli, elenchi, grassetto), senza eseguire l'HTML che ci fosse dentro
        features = (QTextDocument.MarkdownFeature.MarkdownDialectGitHub
                    | QTextDocument.MarkdownFeature.MarkdownNoHTML)
        self.notes.document().setMarkdown(release.notes.strip()[:6000] or '—', features)
        layout.addWidget(self.notes, 1)

        explain = QLabel(
            t('Lingo can download and install it by itself, then it opens again. Your settings, dictionaries and '
              'glossary are not touched.') if can_apply else
            t('This copy runs from the source code, so it cannot update itself.'))
        explain.setWordWrap(True)
        layout.addWidget(explain)

        layout.addWidget(self.__github_card(release, colors, t))

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f'color: {colors.BORDER_DARK};')
        layout.addWidget(line)

        bottom = QHBoxLayout()
        self.cb_hide = QCheckBox(t('Do not show this window at startup'))
        self.cb_hide.setChecked(not show_at_start)
        bottom.addWidget(self.cb_hide)
        bottom.addStretch()
        self.btn_later = QPushButton(t('Later'))
        self.btn_later.clicked.connect(self.reject)
        bottom.addWidget(self.btn_later)
        self.btn_download = QPushButton(t('Download and update') if can_apply else t('Open the download page'))
        self.btn_download.setDefault(True)
        self.btn_download.clicked.connect(self.accept)
        bottom.addWidget(self.btn_download)
        layout.addLayout(bottom)

    def __github_card(self, release, colors, t) -> QPushButton:
        """Il riquadro da premere per aprire la pagina del progetto: logo, nome, a cosa serve e la freccia."""
        card = QPushButton()
        card.setAutoDefault(False)
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setAccessibleName('GitHub: ' + t('Releases page'))
        card.setToolTip(page_url(release))
        card.setMinimumHeight(64)
        card.setStyleSheet(f'QPushButton {{ border: 1px solid {colors.BORDER_DARK}; border-radius: 10px; '
                           f'background: {colors.BUTTON}; }} QPushButton:hover, QPushButton:focus '
                           f'{{ border-color: {colors.BORDER_FOCUS}; background: {colors.BUTTON_HOVER}; }}')
        card.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(page_url(release))))
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(github_logo())
        texts = QVBoxLayout()
        texts.setSpacing(1)
        name = QLabel('GitHub')
        name.setStyleSheet('font-size: 12pt; font-weight: bold;')
        what = QLabel(t('Releases page'))
        what.setStyleSheet(f'color: {colors.TEXT_MUTED};')
        texts.addWidget(name)
        texts.addWidget(what)
        arrow = QLabel('↗')
        arrow.setStyleSheet(f'font-size: 14pt; color: {colors.TEXT_MUTED};')
        row.addWidget(logo)
        row.addLayout(texts, 1)
        row.addWidget(arrow)
        for label in (logo, name, what, arrow):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)       # il clic va al riquadro
        return card
