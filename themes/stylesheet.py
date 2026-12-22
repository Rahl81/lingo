# -*- coding: utf-8 -*-

import re
from PySide6.QtCore import QFile, QIODevice, QTextStream
from PySide6.QtGui import QColor, QPalette

from themes import palettes


def stylesheet():
    colors = palettes.current()
    theme_name = colors.BASE

    colors_dict = {
        '__THEME__': theme_name,

        '__WINDOW__': colors.WINDOW,

        '__TEXT__': colors.TEXT,
        '__TEXT_DISABLED__': colors.TEXT_DISABLED,
        '__TEXT_MUTED__': colors.TEXT_MUTED,

        '__BORDER_LIGHT__': colors.BORDER_LIGHT,
        '__BORDER_DARK__': colors.BORDER_DARK,
        '__BORDER_FOCUS__': colors.BORDER_FOCUS,

        '__LINE_EDIT__': colors.LINE_EDIT,
        '__PLAIN_EDIT__': colors.PLAIN_EDIT,
        '__COMBOBOX__': colors.COMBOBOX,
        '__PROGRESSBAR__': colors.PROGRESSBAR,

        '__BUTTON__': colors.BUTTON,
        '__BUTTON_HOVER__': colors.BUTTON_HOVER,
        '__BUTTON_PRESSED__': colors.BUTTON_PRESSED,
        '__BUTTON_DISABLED__': colors.BUTTON_DISABLED,
        '__BUTTON_DEFAULT__': colors.BUTTON_DEFAULT,
        '__BUTTON_DEFAULT_HOVER__': colors.BUTTON_DEFAULT_HOVER,
        '__BUTTON_DEFAULT_TEXT__': colors.BUTTON_DEFAULT_TEXT,

        '__SCROLLBAR__': colors.SCROLLBAR,
        '__SCROLLBAR_HOVER__': colors.SCROLLBAR_HOVER,

        '__SELECTION__': colors.SELECTION,
        '__SELECTION_TEXT__': colors.SELECTION_TEXT,

        '__TAB_INACTIVE__': colors.TAB_INACTIVE,
        '__TAB_ACTIVE__': colors.TAB_ACTIVE,
        '__TAB_ACTIVE_BORDER__': colors.TAB_ACTIVE_BORDER,

        '__TRANSLATED_BAR__': colors.TRANSLATED_BAR,
        '__VALIDATED_BAR__': colors.VALIDATED_BAR,
        '__PROGRESS_BAR__': colors.PROGRESS_BAR,
        '__UNVALIDATED_BAR__': colors.UNVALIDATED_BAR,

        '__HEADER__': colors.HEADER,

        '__FONT_SANS__': colors.FONT_SANS,
        '__FONT_MONOSPACE__': colors.FONT_MONOSPACE,
    }

    file = QFile(f':/theme.qss')
    if file.open(QIODevice.OpenModeFlag.ReadOnly | QIODevice.OpenModeFlag.Text):
        stream = QTextStream(file)
        content = stream.readAll()
        file.close()
    else:
        content = ''

    keys = (re.escape(k) for k in colors_dict.keys())
    pattern = re.compile(r'\b(' + '|'.join(keys) + r')\b')
    return pattern.sub(lambda x: colors_dict[x.group()], content)


def qt_palette():
    """Tavolozza di Qt con i colori del tema: serve agli elementi che il foglio di stile non copre
    (caselle da spuntare, griglie, sfondi), cosi' non escono i colori di Windows."""
    c = palettes.current()
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: c.WINDOW, QPalette.ColorRole.WindowText: c.TEXT,
        QPalette.ColorRole.Base: c.PLAIN_EDIT, QPalette.ColorRole.AlternateBase: c.TRANSLATED_TABLEVIEW_ODD,
        QPalette.ColorRole.Text: c.TEXT, QPalette.ColorRole.Button: c.BUTTON, QPalette.ColorRole.ButtonText: c.TEXT,
        QPalette.ColorRole.Highlight: c.SELECTION, QPalette.ColorRole.HighlightedText: c.SELECTION_TEXT,
        QPalette.ColorRole.ToolTipBase: c.WINDOW, QPalette.ColorRole.ToolTipText: c.TEXT,
        QPalette.ColorRole.PlaceholderText: c.TEXT_MUTED, QPalette.ColorRole.Link: c.BORDER_FOCUS,
        QPalette.ColorRole.Light: c.BORDER_LIGHT, QPalette.ColorRole.Mid: c.BORDER_DARK,
        QPalette.ColorRole.Dark: c.BORDER_DARK, QPalette.ColorRole.Shadow: c.BORDER_DARK,
    }
    for role, color in roles.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(c.TEXT_DISABLED))
    return p


def apply_theme(app):
    """Stile Fusion (uguale su ogni PC, come nelle prove), tavolozza e foglio di stile del tema in uso."""
    app.setStyle('Fusion')
    app.setPalette(qt_palette())
    app.setStyleSheet(stylesheet())
