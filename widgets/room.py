# -*- coding: utf-8 -*-
"""La stanza di Lingo: lo spazio a destra della finestra dove il robot sta di casa, con uno sfondo a scelta.

Le stanze sono immagini realistiche dentro il programma (resources/images/rooms); chi vuole aggiunge le sue (cartella 'stanze').
"""

import os
import shutil

from PySide6.QtCore import QFile, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImageReader, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from engines import holidays
from themes import palettes

LIBRARY, CLASSROOM, NIGHT, GARDEN, PLAIN, CHRISTMAS = 'library', 'classroom', 'night', 'garden', 'plain', 'christmas'
ROOMS = (LIBRARY, CLASSROOM, NIGHT, GARDEN, PLAIN, CHRISTMAS)
# sfondi delle feste (engines/holidays.py): l'immagine e' resources/images/rooms/<nome>.jpg; finche' manca non si vedono
HOLIDAY_ROOMS = holidays.NAMES
# Il pannello è più stretto delle immagini: per ognuna, il punto (in pixel) da tenere al centro, la larghezza che deve
# restare intera e quanto è alto il soffitto liscio che si può allungare (0 = si taglia ai lati)
VIEW = {LIBRARY: (430, 0, 0), CLASSROOM: (228, 0, 0), NIGHT: (330, 0, 0), GARDEN: (385, 0, 0), PLAIN: (400, 0, 0),
        CHRISTMAS: (200, 384, 235),
        holidays.SUMMER: (330, 0, 0)}                      # si tiene in vista l'ombrellone
FOLDER = 'stanze'
EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp', '.bmp')
MAX_SIDE = 2400            # un'immagine più grande si rimpicciolisce mentre si legge


def own_images() -> list:
    """I nomi delle immagini aggiunte dall'utente."""
    try:
        return sorted((f for f in os.listdir(FOLDER) if f.lower().endswith(EXTENSIONS)), key=str.lower)
    except OSError:
        return []


def has_image(name: str) -> bool:
    """True se nel programma c'e' l'immagine di quella stanza."""
    return QFile.exists(f':/images/rooms/{name}.jpg')


def read_image(path: str) -> QPixmap:
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > MAX_SIDE:
        size.scale(MAX_SIDE, MAX_SIDE, Qt.AspectRatioMode.KeepAspectRatio)
        reader.setScaledSize(size)
    return QPixmap.fromImage(reader.read())


def add_image(path: str) -> str:
    """Copia l'immagine nella cartella delle stanze (senza coprirne un'altra) e restituisce il suo nome."""
    if read_image(path).isNull():
        raise ValueError(path)
    os.makedirs(FOLDER, exist_ok=True)
    stem, extension = os.path.splitext(os.path.basename(path))
    name, n = stem + extension.lower(), 2
    while os.path.exists(os.path.join(FOLDER, name)):
        name, n = f'{stem} ({n}){extension.lower()}', n + 1
    shutil.copyfile(path, os.path.join(FOLDER, name))
    return name


def _draw_own(p: QPainter, image: QPixmap, width: int, height: int) -> None:
    """Un'immagine dell'utente: riempie tutto lo spazio, appoggiata in basso."""
    scale = max(width / image.width(), height / image.height())
    w, h = image.width() * scale, image.height() * scale
    p.drawPixmap(QRectF((width - w) / 2, height - h, w, h), image, QRectF(image.rect()))


def draw_room(p: QPainter, name: str, width: int, height: int) -> None:
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    if name in HOLIDAY_ROOMS and not has_image(name):
        name = LIBRARY
    if name not in ROOMS + HOLIDAY_ROOMS:
        image = read_image(os.path.join(FOLDER, os.path.basename(name or '')))
        if not image.isNull():
            _draw_own(p, image, width, height)
            return
        name = LIBRARY                                       # immagine tolta dalla cartella
    image = QPixmap(f':/images/rooms/{name}.jpg')
    if image.isNull():
        return
    center, needed, ceiling = VIEW.get(name, (image.width() / 2, 0, 0))     # le feste: si tiene il centro
    scale = max(width / image.width(), height / image.height())
    if ceiling:                                              # non taglia i lati di quello che deve restare intero
        scale = min(scale, max(width / needed, width / image.width()))
    shown = width / scale
    x = min(max(0.0, center - shown / 2), image.width() - shown)
    missing = height - image.height() * scale
    if missing > 0.5:                                        # finestra molto alta: si allunga solo il soffitto, che è liscio
        top = ceiling * scale + missing
        p.drawPixmap(QRectF(0, 0, width, top + 1), image, QRectF(x, 0, shown, ceiling))
        p.drawPixmap(QRectF(0, top, width, height - top), image, QRectF(x, ceiling, shown, image.height() - ceiling))
    else:
        used = height / scale
        p.drawPixmap(QRectF(0, 0, width, height), image, QRectF(x, image.height() - used, shown, used))
    if palettes.current().IS_DARK and name not in (NIGHT, CHRISTMAS, holidays.NEW_YEAR, holidays.HALLOWEEN):
        p.fillRect(QRectF(0, 0, width, height), QColor(0, 0, 0, 60))     # con i temi scuri la luce si abbassa un po'


class QRoom(QWidget):
    """Il pannello a destra. Disegna lo sfondo una volta sola per ogni misura."""

    WIDTH = 214
    EDGE, TOP, BOTTOM = 10, 8, 10         # spazio vuoto a destra, sopra e sotto l'immagine
    menu_wanted = Signal(object)          # tasto destro: scegli la stanza (posizione sullo schermo)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('lingoroom')
        self.setFixedWidth(self.WIDTH)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.__name = LIBRARY
        self.__cache = None
        self.setVisible(False)

    def widen(self, extra: int) -> None:
        """Più larga del solito, per un assistente grande che apre le braccia."""
        if self.width() != self.WIDTH + extra:
            self.setFixedWidth(self.WIDTH + extra)

    @property
    def name(self) -> str:
        return self.__name

    def set_room(self, name: str) -> None:
        self.__name = name or LIBRARY
        self.__cache = None
        self.update()

    def contextMenuEvent(self, event):
        self.menu_wanted.emit(event.globalPos())

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        if self.__cache is None or self.__cache.size() != self.size() * ratio:
            self.__cache = QPixmap(self.size() * ratio)
            self.__cache.setDevicePixelRatio(ratio)
            self.__cache.fill(QColor(palettes.current().WINDOW))
            painter = QPainter(self.__cache)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 8, self.width() - 10, self.height() - 18), 10, 10)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setClipPath(clip)
            painter.translate(0, 8)
            draw_room(painter, self.__name, self.width() - 10, self.height() - 18)
            painter.end()
        QPainter(self).drawPixmap(0, 0, self.__cache)
