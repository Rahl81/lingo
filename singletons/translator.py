# -*- coding: utf-8 -*-

"""Facciata di compatibilità: la logica dei motori è nel pacchetto engines/."""

from typing import List

import engines
from engines.base import Response  # noqa: F401  (usato da chi importava Response da qui)


class Translator:

    @property
    def engines(self) -> List[str]:
        return engines.available_engines()

    @property
    def available(self) -> bool:
        return len(self.engines) > 0

    @staticmethod
    def extract_placeholders(text):
        return engines.extract_placeholders(text)

    @staticmethod
    def insert_placeholders(text, placeholders):
        return engines.insert_placeholders(text, placeholders)

    def translate(self, engine: str, text: str) -> Response:
        return engines.translate(engine, text)


translator = Translator()
