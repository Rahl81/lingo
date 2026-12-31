# -*- coding: utf-8 -*-
"""Il calendario delle feste: quale sfondo mettere nella stanza di Lingo, e quando."""

from datetime import date, timedelta
from typing import Callable

NEW_YEAR, CARNIVAL, VALENTINE, EASTER, SUMMER, HALLOWEEN = 'newyear', 'carnival', 'valentine', 'easter', 'summer', 'halloween'
CHRISTMAS = 'christmas'          # la stanza di Natale c'era gia': ora arriva anche da sola
NAMES = (NEW_YEAR, CARNIVAL, VALENTINE, EASTER, SUMMER, HALLOWEEN, CHRISTMAS)


def easter(year: int) -> date:
    """La domenica di Pasqua (calcolo gregoriano)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    n = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * n) // 433
    month = (h + n - 7 * m + 90) // 25
    return date(year, month, (h + n - 7 * m + 33 * month + 19) % 32)


def periods(year: int) -> list:
    """(festa, primo giorno, ultimo giorno) di quell'anno."""
    sunday = easter(year)
    days = {
        NEW_YEAR: (date(year, 1, 1), date(year, 1, 1)),
        CHRISTMAS: (date(year, 12, 24), date(year, 12, 26)),
        CARNIVAL: (sunday - timedelta(days=52), sunday - timedelta(days=47)),     # da giovedi' a martedi' grasso
        VALENTINE: (date(year, 2, 14), date(year, 2, 14)),
        EASTER: (sunday, sunday + timedelta(days=1)),                             # con il lunedi' dell'Angelo
        SUMMER: (date(year, 6, 21), date(year, 9, 22)),
        HALLOWEEN: (date(year, 10, 31), date(year, 10, 31)),
    }
    # Capodanno comincia la sera prima: l'ultimo dell'anno fa parte della stessa festa
    eve = (NEW_YEAR, date(year, 12, 31), date(year, 12, 31))
    return [(name, start, end) for name, (start, end) in days.items()] + [eve]


def holiday_on(day: date) -> str:
    """La festa di quel giorno ('' se non ce n'e'). Se due si sovrappongono, vince la piu' breve."""
    found = [(end - start, name) for name, start, end in periods(day.year) if start <= day <= end]
    return min(found)[1] if found else ''


def skip_key(day: date) -> str:
    """Da ricordare quando l'utente sceglie un altro sfondo durante una festa ('' fuori dalle feste)."""
    name = holiday_on(day)
    year = day.year + 1 if name == NEW_YEAR and day.month == 12 else day.year    # 31 e 1: una festa sola
    return f'{name}-{year}' if name else ''


def background(chosen: str, day: date, automatic: bool, skipped: str, available: Callable[[str], bool]) -> str:
    """Lo sfondo da mostrare: quello della festa, oppure quello scelto dall'utente."""
    name = holiday_on(day)
    if not automatic or not name or skip_key(day) == skipped or not available(name):
        return chosen
    return name
