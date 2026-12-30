# -*- coding: utf-8 -*-

from abc import ABC, abstractmethod
from collections import namedtuple

# Risposta comune a tutti i motori: codice stato (200 = ok) e testo (traduzione o messaggio d'errore)
# warnings: problemi non bloccanti (es. segnaposto alterati); la traduzione c'è ma va rivista
Response = namedtuple('Response', 'status_code text warnings', defaults=((),))

USER_AGENT = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
              'AppleWebKit/537.36 (KHTML, like Gecko) '
              'Chrome/122.0.0.0 Safari/537.36')


class TranslationEngine(ABC):
    """Interfaccia unica per tutti i motori di traduzione."""

    # Nome mostrato nell'interfaccia e usato nella configurazione
    name: str = ''

    # True: prima dell'invio segnaposto e tag diventano (0), (1)... e poi si rimettono (Google, DeepL, MyMemory)
    protects_placeholders = True

    # Servizio a pagamento? E a quale prezzo (engines/spending.py; None = non si sa)
    paid = False
    price = None
    by_characters = False          # si paga a caratteri e non a token (DeepL)

    @property
    def label(self) -> str:
        """Nome da mostrare; `name` resta quello interno, salvato nelle impostazioni."""
        return self.name

    @property
    def available(self) -> bool:
        """True se il motore è utilizzabile (es. chiave API presente)."""
        return True

    @abstractmethod
    def translate(self, text: str) -> Response:
        """Traduce un testo già preparato (segnaposto sostituiti)."""
