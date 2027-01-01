# -*- coding: utf-8 -*-
"""Icone vettoriali (stile a tratto sottile) colorate secondo il tema in uso.

Ogni icona e' un disegno SVG 24x24; il colore cambia con lo stato del pulsante:
normale (testo attenuato), sopra/attivo (testo pieno) e disattivato.
"""

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from themes import palettes

# Nome -> corpo SVG (tratti; il colore viene messo dal modello)
ICONS = {
    'open': '<path d="M5 19l2.757-7.351a1 1 0 0 1 .936-.649h12.307a1 1 0 0 1 .986 1.164l-.996 5.211a2 2 0 0 1-1.964 '
            '1.625h-14.026a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2h4l3 3h7a2 2 0 0 1 2 2v2"/>',
    'game': '<path d="M6 8h12a4 4 0 0 1 4 4v2a3 3 0 0 1-5.4 1.8l-1-1.3h-7.2l-1 1.3a3 3 0 0 1-5.4-1.8v-2a4 4 0 0 1 4-4"/>'
            '<path d="M7 10v3"/><path d="M5.5 11.5h3"/><path d="M16 11h.01"/><path d="M18 13h.01"/>',
    'save': '<path d="M6 4h10l4 4v10a2 2 0 0 1-2 2h-12a2 2 0 0 1-2-2v-12a2 2 0 0 1 2-2"/><circle cx="12" cy="14" r="2"/>'
            '<path d="M14 4v4h-6v-4"/>',
    'translate': '<path d="M4 5h7"/><path d="M9 3v2c0 4.418-2.239 8-5 8"/><path d="M5 9c-.003 2.144 2.952 3.908 6.7 4"/>'
                 '<path d="M12 20l4-9l4 9"/><path d="M19.1 18h-6.2"/>',
    'check': '<path d="M7 12l5 5l10-10"/><path d="M2 12l5 5m5-5l5-5"/>',
    'review': '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/><path d="M7.7 10.7l2 2l3.6-3.9"/>',
    'scan': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>'
            '<path d="M12 12l6-6"/>',
    'glossary': '<path d="M3 19a9 9 0 0 1 9 0a9 9 0 0 1 9 0"/><path d="M3 6a9 9 0 0 1 9 0a9 9 0 0 1 9 0"/>'
                '<path d="M3 6v13"/><path d="M12 6v13"/><path d="M21 6v13"/>',
    'options': '<circle cx="6" cy="10" r="2"/><path d="M6 4v4"/><path d="M6 12v8"/><circle cx="12" cy="16" r="2"/>'
               '<path d="M12 4v10"/><path d="M12 18v2"/><circle cx="18" cy="7" r="2"/><path d="M18 4v1"/>'
               '<path d="M18 9v11"/>',
    'help': '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.4c-.7.4-1 .9-1 1.7"/><path d="M12 17h.01"/>',
    'update': '<path d="M12 4v11"/><path d="M7.5 11l4.5 4.5l4.5-4.5"/><path d="M5 19.5h14"/>',
    'star': '<path d="M12 3.6l2.6 5.3l5.8.8l-4.2 4.1l1 5.8l-5.2-2.7l-5.2 2.7l1-5.8l-4.2-4.1l5.8-.8z"/>',
    'coffee': '<path d="M4 9h13v6a4 4 0 0 1-4 4h-5a4 4 0 0 1-4-4z"/><path d="M17 10h1.5a2.5 2.5 0 0 1 0 5h-1.7"/>'
              '<path d="M10.5 16.2l-2.3-2.2a1.5 1.5 0 0 1 2.3-1.9a1.5 1.5 0 0 1 2.3 1.9z" fill="currentColor"/>'
              '<path d="M8 3v3"/><path d="M12 3v3"/>',
    'undo': '<path d="M9 14l-4-4l4-4"/><path d="M5 10h9a5 5 0 0 1 0 10h-3"/>',
    'redo': '<path d="M15 14l4-4l-4-4"/><path d="M19 10h-9a5 5 0 0 0 0 10h3"/>',
    'menu': '<path d="M4 7h16"/><path d="M4 12h16"/><path d="M4 17h16"/>',
    'panel': '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 4v16"/>',
    'flag_0': '<circle cx="12" cy="12" r="8"/>',
    'flag_1': '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/>',
    'flag_2': '<circle cx="12" cy="12" r="8"/><path d="M8.5 12.5l2.5 2.5l4.5-5"/>',
    'flag_3': '<circle cx="12" cy="12" r="8" fill="currentColor"/>',
    'flag_diff': '<path d="M6 9h12"/><path d="M6 15h12"/><path d="M14 5l-4 14"/>',
    'flag_issue': '<path d="M12 4.5l8.5 15h-17z"/><path d="M12 10.5v4"/><path d="M12 17h.01"/>',
    'import': '<path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4"/><path d="M4 12h11"/><path d="M11 8l4 4l-4 4"/>',
    'export': '<path d="M10 4h-4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4"/><path d="M9 12h11"/><path d="M16 8l4 4l-4 4"/>',
    'close': '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6"/><path d="M15 9l-6 6"/>',
    'news': '<path d="M11 4l2 5.5l5.5 2l-5.5 2l-2 5.5l-2-5.5l-5.5-2l5.5-2z"/><path d="M19 3v4"/><path d="M17 5h4"/>',
    'problem': '<path d="M5 5h14a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1h-8l-4 3v-3h-2a1 1 0 0 1-1-1v-10a1 1 0 0 1 1-1z"/>'
               '<path d="M12 8v4"/><path d="M12 14.5h.01"/>',
    'chat': '<path d="M4 5h11a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-6l-3 3v-3h-2a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1z"/>'
            '<path d="M19 9h1a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-1v3l-3-3h-5"/>',
    'log': '<path d="M7 3h7l4 4v13a1 1 0 0 1-1 1h-10a1 1 0 0 1-1-1v-16a1 1 0 0 1 1-1z"/><path d="M14 3v4h4"/>'
           '<path d="M9 12h6"/><path d="M9 16h6"/>',
    'idea': '<path d="M9.5 17c0-2.2-3.5-3.4-3.5-7.2a6 6 0 0 1 12 0c0 3.8-3.5 5-3.5 7.2z"/><path d="M10 20.5h4"/>',
    'privacy': '<path d="M12 3l7 3v5c0 5-3 8-7 10c-4-2-7-5-7-10v-5z"/><path d="M9 12l2 2l4-4"/>',
    'person': '<circle cx="12" cy="8" r="4"/><path d="M4.5 20a7.5 7.5 0 0 1 15 0"/>',
    'origin': '<circle cx="7" cy="5.5" r="2"/><circle cx="7" cy="18.5" r="2"/><circle cx="17" cy="8.5" r="2"/>'
              '<path d="M7 7.5v9"/><path d="M17 10.5c0 3.5-10 2-10 6"/>',
    'external': '<path d="M7 17l10-10"/><path d="M9 7h8v8"/>',
    'focus': '<path d="M4 8v-2a2 2 0 0 1 2-2h2"/><path d="M4 16v2a2 2 0 0 0 2 2h2"/><path d="M16 4h2a2 2 0 0 1 2 2v2"/>'
             '<path d="M16 20h2a2 2 0 0 0 2-2v-2"/><circle cx="12" cy="12" r="3"/>',
}

TEMPLATE = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            'color="{color}" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def svg_text(name, color):
    return TEMPLATE.format(color=color, body=ICONS[name])


def pixmap(name, color, size=22, opacity=1.0):
    """Disegna l'icona 'name' del colore dato, nitida anche sugli schermi ad alta risoluzione."""
    app = QApplication.instance()
    screen = app.primaryScreen() if app else None
    ratio = max(1.0, screen.devicePixelRatio()) if screen else 1.0
    side = int(round(size * ratio))
    image = QPixmap(side, side)
    image.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg_text(name, color).encode('utf-8')))
    painter = QPainter(image)
    painter.setOpacity(opacity)
    renderer.render(painter)
    painter.end()
    image.setDevicePixelRatio(ratio)
    return image


def icon(name, size=22, palette=None):
    """QIcon con i tre stati (normale, sopra, disattivato) nei colori del tema."""
    palette = palette or palettes.current()
    result = QIcon()
    result.addPixmap(pixmap(name, palette.TEXT_MUTED, size), QIcon.Mode.Normal)
    result.addPixmap(pixmap(name, palette.TEXT, size), QIcon.Mode.Active)
    result.addPixmap(pixmap(name, palette.TEXT_DISABLED, size), QIcon.Mode.Disabled)
    accent = pixmap(name, palette.BORDER_FOCUS, size)          # pulsante acceso (es. vista focus attiva)
    result.addPixmap(accent, QIcon.Mode.Normal, QIcon.State.On)
    result.addPixmap(accent, QIcon.Mode.Active, QIcon.State.On)
    return result


def contrast(a, b):
    def lum(color):
        c = QColor(color)
        parts = [v / 255 for v in (c.red(), c.green(), c.blue())]
        parts = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def status_color(chip, palette=None):
    """Colore con cui disegnare l'icona di uno stato: quello dell'etichetta (sfondo o testo) che si legge meglio."""
    palette = palette or palettes.current()
    return max(getattr(palette, chip), key=lambda color: contrast(color, palette.WINDOW))


def filter_icon(name, chip, size=18, palette=None):
    """Icona di un pulsante filtro: colore dello stato; spenta (filtro disattivato) e' sbiadita, accesa e' piena."""
    palette = palette or palettes.current()
    if chip == 'DIFFERENT':
        color = '#f0b48a' if palette.IS_DARK else '#a8603a'          # marrone, come le celle "diverse"
    elif chip == 'ISSUE':
        color = '#e6c04a' if palette.IS_DARK else '#a67c00'          # giallo, come le celle segnalate dal controllo
    else:
        color = status_color(chip, palette)
    result = QIcon()
    result.addPixmap(pixmap(name, color, size, 0.38), QIcon.Mode.Normal, QIcon.State.Off)
    result.addPixmap(pixmap(name, color, size, 0.7), QIcon.Mode.Active, QIcon.State.Off)
    result.addPixmap(pixmap(name, color, size, 1.0), QIcon.Mode.Normal, QIcon.State.On)
    result.addPixmap(pixmap(name, color, size, 1.0), QIcon.Mode.Active, QIcon.State.On)
    result.addPixmap(pixmap(name, palette.TEXT_DISABLED, size), QIcon.Mode.Disabled)
    return result
