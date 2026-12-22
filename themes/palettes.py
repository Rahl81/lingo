# -*- coding: utf-8 -*-
"""Registro dei temi (palette) selezionabili.

Ogni tema parte da 'light' o 'dark' (la "famiglia", che decide le immagini di
spunte e frecce) e cambia solo i colori che servono. Il nome scelto sta in
config 'interface/theme'; 'auto' segue il tema di Windows a ogni avvio.
"""

from types import SimpleNamespace

import themes.light as light
import themes.dark as dark

# Etichette di stato nella tabella: (sfondo, testo)
CHIPS_LIGHT = {
    'CHIP_UNVALIDATED': ('#fbe1de', '#9b2c26'),
    'CHIP_PROGRESS': ('#fbefcf', '#7a5410'),
    'CHIP_VALIDATED': ('#dcf0d9', '#25692a'),
    'CHIP_TRANSLATED': ('#e8e8e8', '#555555'),
    'CHIP_REPLACED': ('#d9ecfb', '#17507f'),
}

CHIPS_DARK = {
    'CHIP_UNVALIDATED': ('#5a2a28', '#f1a29f'),
    'CHIP_PROGRESS': ('#5a4a1c', '#f1d27a'),
    'CHIP_VALIDATED': ('#244a2b', '#9bdba2'),
    'CHIP_TRANSLATED': ('#3a3c40', '#b4b6ba'),
    'CHIP_REPLACED': ('#1f3f59', '#8fc6ee'),
}


def _build(base, name, **over):
    values = {k: v for k, v in vars(base).items() if k.isupper()}
    values.update(CHIPS_DARK if base is dark else CHIPS_LIGHT)
    values.setdefault('BUTTON_DEFAULT_TEXT', '#ffffff')
    values.update(over)
    values['NAME'] = name
    values['BASE'] = 'dark' if base is dark else 'light'
    values['IS_DARK'] = base is dark
    return SimpleNamespace(**values)


def _light_variant(name, window, text, muted, accent, accent_hover, panel, button, hover, pressed, border, edit,
                   disabled, scroll, scroll_hover, odd, **extra):
    over = dict(
        WINDOW=window, TEXT=text, TEXT_MUTED=muted, TEXT_DISABLED=disabled,
        BORDER_LIGHT=border, BORDER_DARK=border, BORDER_FOCUS=accent,
        LINE_EDIT=edit, PLAIN_EDIT=edit, COMBOBOX=button,
        BUTTON=button, BUTTON_HOVER=hover, BUTTON_PRESSED=pressed, BUTTON_DISABLED=panel,
        BUTTON_DEFAULT=accent, BUTTON_DEFAULT_HOVER=accent_hover,
        SCROLLBAR=scroll, SCROLLBAR_HOVER=scroll_hover,
        SELECTION=accent, SELECTION_TEXT='#ffffff',
        TAB_INACTIVE=window, TAB_ACTIVE=edit, TAB_ACTIVE_BORDER=accent,
        TRANSLATED_TABLEVIEW=edit, TRANSLATED_TABLEVIEW_ODD=odd, TRANSLATED_BAR=edit,
        PROGRESSBAR=hover, HEADER=edit,
        EDITOR_LINES=odd, EDITOR_LINES_TEXT=disabled, EDITOR_LINE=window, EDITOR_BRACKET=pressed,
        EDITOR_TAG=muted,
    )
    over.update(extra)
    return _build(light, name, **over)


def _dark_variant(name, window, text, muted, accent, accent_hover, panel, button, hover, pressed, border, edit,
                  disabled, scroll, scroll_hover, odd, selection, **extra):
    over = dict(
        WINDOW=window, TEXT=text, TEXT_MUTED=muted, TEXT_DISABLED=disabled,
        BORDER_LIGHT=panel, BORDER_DARK=border, BORDER_FOCUS=accent,
        LINE_EDIT=edit, PLAIN_EDIT=edit, COMBOBOX=button,
        BUTTON=button, BUTTON_HOVER=hover, BUTTON_PRESSED=pressed, BUTTON_DISABLED=panel,
        BUTTON_DEFAULT=accent, BUTTON_DEFAULT_HOVER=accent_hover,
        SCROLLBAR=scroll, SCROLLBAR_HOVER=scroll_hover,
        SELECTION=selection, SELECTION_TEXT=text,
        TAB_INACTIVE=edit, TAB_ACTIVE=window, TAB_ACTIVE_BORDER=border,
        TRANSLATED_TABLEVIEW=edit, TRANSLATED_TABLEVIEW_ODD=odd, TRANSLATED_BAR=edit,
        PROGRESSBAR=edit, HEADER=panel,
        EDITOR_LINES=odd, EDITOR_LINES_TEXT=muted, EDITOR_LINES_BORDER=panel, EDITOR_LINE=odd,
        EDITOR_BRACKET=border, EDITOR_TAG=muted,
    )
    over.update(extra)
    return _build(dark, name, **over)


PALETTES = {
    'light': _build(light, 'light'),
    'dark': _build(dark, 'dark'),
    'plumbob': _light_variant(
        'plumbob', window='#f4f8f1', text='#1f2d1c', muted='#6b7f66', accent='#287a42', accent_hover='#1f6636',
        panel='#eef3ea', button='#e9f1e4', hover='#dce9d5', pressed='#cfe0c6', border='#cfdcc8', edit='#ffffff',
        disabled='#a8b5a3', scroll='#b7c9ae', scroll_hover='#8fa886', odd='#f4f8f1', TEXT_ERROR='#c0392b'),
    'midnight': _dark_variant(
        'midnight', window='#141b2d', text='#dbe4f5', muted='#7d8cab', accent='#0369a1', accent_hover='#075985',
        panel='#1b2540', button='#1b2540', hover='#243253', pressed='#0e1424', border='#2a3654', edit='#0e1424',
        disabled='#4d5b7a', scroll='#2a3654', scroll_hover='#3a4a73', odd='#121a2e', selection='#1e3a5f',
        BORDER_FOCUS='#38bdf8', TEXT_ERROR='#f08a8a'),
    'paper': _light_variant(
        'paper', window='#f6efe2', text='#3a2f22', muted='#8a7a63', accent='#9a5516', accent_hover='#7c4410',
        panel='#efe6d3', button='#eadfc9', hover='#e0d2b8', pressed='#d4c4a4', border='#dccfb6', edit='#fffaf0',
        disabled='#b9ab94', scroll='#cdbd9f', scroll_hover='#a8977a', odd='#f6efe2', TEXT_ERROR='#b3402f'),
    'xmas': _light_variant(
        'xmas', window='#fbf5ec', text='#2b1d1d', muted='#7d6a63', accent='#b3202a', accent_hover='#951a23',
        panel='#f3e8da', button='#f4e6d6', hover='#ecd8c4', pressed='#e2c8b0', border='#e4d2bd', edit='#ffffff',
        disabled='#b9a79b', scroll='#d3b9a0', scroll_hover='#b0937a', odd='#f8efe3', TEXT_ERROR='#b3202a',
        BORDER_FOCUS='#1f7a3d', TAB_ACTIVE_BORDER='#1f7a3d'),
    'contrast': _dark_variant(
        'contrast', window='#000000', text='#ffffff', muted='#c8c8c8', accent='#ffe600', accent_hover='#ffd000',
        panel='#222222', button='#000000', hover='#222222', pressed='#333333', border='#ffffff', edit='#000000',
        disabled='#7a7a7a', scroll='#888888', scroll_hover='#ffffff', odd='#111111', selection='#ffe600',
        SELECTION_TEXT='#000000', BUTTON_DEFAULT_TEXT='#000000', BORDER_LIGHT='#8a8a8a', BORDER_FOCUS='#ffe600',
        TEXT_ERROR='#ff6b6b',
        CHIP_UNVALIDATED=('#a00000', '#ffffff'), CHIP_PROGRESS=('#ffe600', '#000000'),
        CHIP_VALIDATED=('#007a00', '#ffffff'), CHIP_TRANSLATED=('#444444', '#ffffff'),
        CHIP_REPLACED=('#0057d9', '#ffffff')),
}

# Ordine nel menu a tendina; 'auto' = segue Windows
ORDER = ['auto', 'light', 'dark', 'plumbob', 'midnight', 'paper', 'xmas', 'contrast']


def resolve(name, windows_is_dark=None):
    """Nome salvato -> palette. 'auto' e nomi sconosciuti seguono Windows (o chiaro)."""
    if name in PALETTES:
        return PALETTES[name]
    if windows_is_dark is None:
        from singletons.config import is_dark_theme
        windows_is_dark = is_dark_theme()
    return PALETTES['dark' if windows_is_dark else 'light']


def current():
    """La palette attiva, secondo la configurazione."""
    from singletons.config import config
    return resolve(config.palette_name)
