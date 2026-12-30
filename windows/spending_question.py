# -*- coding: utf-8 -*-
"""Prima di usare un servizio a pagamento: quanto costera', e la domanda se partire."""

from typing import List, Tuple

from PySide6.QtWidgets import QMessageBox

from engines import ai_config, spending
from singletons.interface import interface

ASK_FROM = 0.01          # sotto un centesimo non si disturba
ASK_ROWS = 5             # prezzo sconosciuto: si chiede solo se le righe sono piu' di queste


def unknown_cost(engine) -> bool:
    """Si paga, ma il programma non puo' ne' stimare il costo ne' fermarsi al tetto."""
    return engine is not None and engine.paid and (engine.by_characters or engine.price is None)


def agree(parent, engine, texts: List[str], prompt_chars: int = 0, groups: int = 1, reserve=None) -> Tuple[bool, float]:
    """(si parte?, costo stimato della prima richiesta). I servizi gratuiti e locali partono senza domande.

    `reserve` e' il motore di riserva: se la sua spesa non si puo' controllare lo si dice prima di partire."""
    warn_reserve = unknown_cost(reserve)
    if engine is None or not texts or not (engine.paid or warn_reserve):
        return True, 0.0
    t = lambda s: interface.text('TranslateDialog', s)
    limit = ai_config.budget_usd()
    lines = []
    value = None
    if not engine.paid:
        pass
    elif engine.by_characters:
        lines.append(t('{} charges by the character: about {} characters will be sent. The spending limit does not '
                       'apply to this service.').format(engine.label, sum(len(x) for x in texts)))
    elif engine.price is None:
        lines.append(t('{} rows will be sent to {}. Lingo does not know the price of this model, so it cannot estimate '
                       'the cost or stop at the spending limit. You can enter the price in Options > AI engines.')
                     .format(len(texts), engine.label))
    else:
        value = spending.estimate(engine.price, texts, prompt_chars, groups)
        lines.append(t('{} rows will be sent to {}. Estimated cost: about {} $.').format(
            len(texts), engine.label, spending.money(value)))
        if limit and value > limit:
            lines.append(t('This is more than your spending limit ({} $): only part of the rows will be translated.')
                         .format(f'{limit:.2f}'))
        elif limit:
            lines.append(t('The translation stops in any case before going over your limit of {} $.').format(f'{limit:.2f}'))
        else:
            lines.append(t('You have not set a spending limit (Options > AI engines).'))

    first = value / max(1, groups) if value else 0.0
    if warn_reserve:
        lines.append(t('The texts refused by {} go to the fallback engine {}, which is a paid service: Lingo cannot '
                       'estimate its cost or stop it at the spending limit.').format(engine.label, reserve.label))
    many = len(texts) > ASK_ROWS
    ask = many if value is None else value >= ASK_FROM or bool(limit and value > limit) or (warn_reserve and many)
    if not ask:
        return True, first
    lines.append(t('Do you want to start?'))
    answer = QMessageBox.question(parent, interface.text('TranslateDialog', 'Cost of the translation'), '\n\n'.join(lines),
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                  QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes, first
