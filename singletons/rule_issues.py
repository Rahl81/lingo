# -*- coding: utf-8 -*-

"""Problemi di traduzione trovati dalle regole (regole_it.yaml), riga per riga. Servono a colorare la tabella.

Non sono salvati da nessuna parte: si ricalcolano con 'Controlla traduzioni' e dopo ogni traduzione o modifica.
"""

from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

from engines import rules
from engines.rules import Issue, ERROR, WARNING
from utils.constants import FLAG_PROGRESS, FLAG_VALIDATED, FLAG_TRANSLATED, FLAG_REPLACED

# Le righe non ancora tradotte (FLAG_UNVALIDATED) hanno come traduzione l'originale: non si controllano
CHECKED_FLAGS = (FLAG_PROGRESS, FLAG_VALIDATED, FLAG_TRANSLATED, FLAG_REPLACED)


class RuleIssues:

    def __init__(self) -> None:
        self.__issues: Dict[tuple, List[Issue]] = {}
        # Righe che l'utente ha convalidato a mano con i problemi in vista: chiave -> testo accettato.
        # Se il testo cambia, la riga torna a essere controllata.
        self.__accepted: Dict[tuple, str] = {}
        # Righe segnalate almeno una volta: dopo ogni modifica si ricontrollano solo queste
        self.__seen: Set[tuple] = set()

    @staticmethod
    def key(item) -> tuple:
        return item.package, item.instance, item.id

    @staticmethod
    def is_checkable(item) -> bool:
        return item.flag in CHECKED_FLAGS and bool(item.translate and str(item.translate).strip())

    def clear(self) -> None:
        self.__issues.clear()
        self.__seen.clear()

    def accept(self, items: Iterable) -> None:
        """L'utente ha convalidato queste righe a mano: i problemi attuali non si segnalano più (finché il testo non cambia)."""
        for item in items:
            key = self.key(item)
            self.__accepted[key] = item.translate
            self.__issues.pop(key, None)

    def get(self, item) -> List[Issue]:
        return self.__issues.get(self.key(item), [])

    def worst(self, item) -> Optional[str]:
        issues = self.get(item)
        if not issues:
            return None
        return ERROR if any(i.severity == ERROR for i in issues) else WARNING

    def message(self, item) -> str:
        return '\n'.join('• ' + i.message for i in self.get(item))

    def check_item(self, item) -> List[Issue]:
        key = self.key(item)
        if not self.is_checkable(item) or self.__accepted.get(key) == item.translate:
            self.__issues.pop(key, None)
            return []
        try:
            issues = rules.check_text(item.source, item.translate)
        except Exception:      # una regola rotta non deve mai bloccare il programma
            issues = []
        if issues:
            self.__issues[key] = issues
            self.__seen.add(key)
        else:
            self.__issues.pop(key, None)
        return issues

    def check_items(self, items: Iterable) -> Tuple[int, int]:
        """Ricontrolla le righe. Restituisce (righe con errori, righe con soli avvisi)."""
        errors = warnings = 0
        for item in items:
            issues = self.check_item(item)
            if issues:
                if any(i.severity == ERROR for i in issues):
                    errors += 1
                else:
                    warnings += 1
        return errors, warnings

    def recheck(self, items: Iterable) -> int:
        """Ricontrolla le righe già segnalate (corrette, annullate, incollate...) e dice quante lo sono ancora."""
        return sum(1 for item in items if self.key(item) in self.__seen and self.check_item(item))

    @staticmethod
    def fix_items(items: Iterable, on_change: Optional[Callable] = None) -> int:
        """Applica le correzioni automatiche alle righe tradotte. Restituisce quante righe sono cambiate."""
        changed = 0
        for item in items:
            if not RuleIssues.is_checkable(item):
                continue
            new = rules.fix_text(item.source, item.translate)
            if new != item.translate:
                if on_change:
                    on_change(item)
                item.translate = new
                changed += 1
        return changed


rule_issues = RuleIssues()
