# -*- coding: utf-8 -*-
"""Fa muovere un assistente fatto di immagini già pronte (engines/robots.py).

In memoria restano solo le immagini della movenza in uso e di quella da fermo, già ridotte alla misura dello schermo.
"""

import os
import random

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

from engines.robots import Robot

FADE = 0.13                     # secondi per passare da una movenza all'altra senza scatti
FIDGETS = ('look', 'stretch', 'look', 'sit', 'look', 'crouch')
FIDGET_EVERY = (18.0, 45.0)     # ogni quanto, da fermo, fa qualcosa
LOOK_TIME = 1.3


def read_frame(path: str, expected=None) -> QImage:
    """L'immagine, o una vuota se è rovinata o non ha le misure dichiarate."""
    reader = QImageReader(path)
    if expected and reader.size() != QSize(*expected):
        return QImage()
    return reader.read()


class Player:
    def __init__(self, robot: Robot):
        self.robot = robot
        self.move = 'idle'
        self.time = 0.0
        self.queue = []                 # movenze da fare una volta sola, in ordine
        self.once = False
        self.broken = False             # un'immagine non si legge: si torna al Lingo di base
        self.__look = 0
        self.__fidget_in = random.uniform(*FIDGET_EVERY)
        self.__cache = {}
        self.__last = None              # l'ultima immagine disegnata
        self.__old = None               # quella della movenza di prima, mentre sfuma
        self.__fade = FADE

    def play(self, *names) -> None:
        """Movenze da fare subito, una volta ciascuna; quelle che il modello non ha si saltano."""
        self.queue = [n for n in names if n in self.robot.moves]
        self.once = False

    def __start(self, name: str, once: bool) -> None:
        if name != self.move:
            self.__cache = {k: v for k, v in self.__cache.items() if k[0] in ('idle', name)}
            self.__old, self.__fade = self.__last, 0.0
        self.move, self.time, self.once = name, 0.0, once
        if name == 'look':
            self.__look = random.randrange(self.robot.moves[name].frames)

    def duration(self) -> float:
        move = self.robot.moves[self.move]
        return LOOK_TIME if self.move == 'look' else move.frames / move.fps

    def advance(self, seconds: float, wanted: str = 'idle') -> None:
        """'wanted' è quello che Lingo sta facendo adesso (cammina, parla, pensa...); da fermo ogni tanto si muove da solo."""
        self.time += seconds
        self.__fade += seconds
        wanted = wanted if wanted in self.robot.moves else 'idle'
        if wanted.startswith('walk_'):
            self.queue, self.once = [], False
        if self.once and self.time < self.duration() and not (self.move in FIDGETS and (wanted != 'idle' or self.queue)):
            return
        if self.queue:
            self.__start(self.queue.pop(0), True)
            return
        if wanted == 'idle' and self.move == 'idle':
            self.__fidget_in -= seconds
            choices = [m for m in FIDGETS if m in self.robot.moves]
            if self.__fidget_in <= 0 and choices:
                self.__fidget_in = random.uniform(*FIDGET_EVERY)
                self.__start(random.choice(choices), True)
                return
        if self.once or wanted != self.move:
            self.__start(wanted, False)

    @property
    def index(self) -> int:
        move = self.robot.moves[self.move]
        if self.move == 'look':
            return self.__look
        n = int(self.time * move.fps + 1e-6)
        return min(n, move.frames - 1) if self.once else n % move.frames

    def image(self, height: int) -> QImage:
        key = (self.move, self.index, height)
        if key not in self.__cache:
            move = self.robot.moves[self.move]
            full = read_frame(os.path.join(self.robot.path, move.folder, f'{self.index + 1:04d}.webp'), self.robot.frame)
            if full.isNull():
                self.broken = True
                return full
            self.__cache[key] = full.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation).convertToFormat(
                QImage.Format.Format_ARGB32_Premultiplied)
        return self.__cache[key]

    @property
    def cached(self) -> int:
        return len(self.__cache)

    def head(self, smooth: bool = False):
        """Cima della testa in punti dell'immagine, o None se il modello non lo dice.
        `smooth`: media con le immagini vicine, cosi' il cappello non trema."""
        points = self.robot.moves[self.move].head
        if not points or not smooth:
            return points[self.index] if points else None
        near = [points[(self.index + i) % len(points) if self.robot.moves[self.move].loop
                       else max(0, min(len(points) - 1, self.index + i))] for i in (-1, 0, 1)]
        return sum(x for x, _ in near) / 3, sum(y for _, y in near) / 3

    def lift(self) -> float:
        """Di quanti punti dell'immagine è staccato da terra (l'ombra si stringe)."""
        idle, head = self.robot.moves['idle'].head, self.head()
        return max(0.0, idle[0][1] - head[1]) if self.move == 'happy' and idle and head else 0.0

    def draw(self, p: QPainter, area: QRectF, pixels: int) -> None:
        image = self.image(pixels)
        if image.isNull():
            return
        if self.__old is not None and self.__fade < FADE and self.__old.height() == image.height():
            p.drawImage(area, self.__old)
            p.save()
            p.setOpacity(self.__fade / FADE)
            p.drawImage(area, image)
            p.restore()
        else:
            self.__old = None
            p.drawImage(area, image)
        self.__last = image
