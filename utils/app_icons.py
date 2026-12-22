"""Le icone del programma: disegnate in SVG (nessun file immagine), si scelgono in Opzioni > Interfaccia.

Quella predefinita e' Lingo (anche l'icona del file .exe, costruita da build.ps1 con resources/logo.ico).
Per rigenerare logo.ico e logo.png:  python tools/make_logo.py
"""
from typing import Dict

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

DEFAULT = 'lingo'
SIZES = (16, 24, 32, 48, 64, 128, 256)

SVG: Dict[str, str] = {
    'lingo': '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4f7cff"/><stop offset="1" stop-color="#6a2fd6"/></linearGradient>
<linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#cfd9ea"/></linearGradient>
<clipPath id="c"><rect x="8" y="8" width="240" height="240" rx="56"/></clipPath>
</defs><rect x="8" y="8" width="240" height="240" rx="56" fill="url(#bg)"/>
<path d="M84 248 V222 a26 26 0 0 1 26 -26 H146 a26 26 0 0 1 26 26 V248 Z" fill="url(#w)"/>
<rect x="104" y="214" width="48" height="22" rx="7" fill="#14263b"/>
<circle cx="52" cy="128" r="19" fill="#3b82f6" stroke="#dbe6ff" stroke-width="5"/>
<circle cx="204" cy="128" r="16" fill="#aab6c8" stroke="#dbe6ff" stroke-width="5"/>
<line x1="128" y1="62" x2="128" y2="36" stroke="#dbe6ff" stroke-width="8" stroke-linecap="round"/>
<circle cx="128" cy="30" r="13" fill="#6ee7ff"/><circle cx="128" cy="30" r="22" fill="#6ee7ff" opacity="0.25"/>
<rect x="62" y="62" width="132" height="126" rx="58" fill="url(#w)" stroke="#dbe6ff" stroke-width="3"/>
<rect x="80" y="92" width="96" height="66" rx="30" fill="#14263b"/>
<rect x="102" y="106" width="20" height="32" rx="10" fill="#4fd2ff"/><rect x="134" y="106" width="20" height="32" rx="10" fill="#4fd2ff"/>
<circle cx="108" cy="114" r="4.5" fill="#fff"/><circle cx="140" cy="114" r="4.5" fill="#fff"/>
<path d="M114 146 Q128 158 142 146" fill="none" stroke="#4fd2ff" stroke-width="6" stroke-linecap="round"/>
</svg>''',

    'bubbles': '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#12335c"/><stop offset="1" stop-color="#0a1830"/></linearGradient></defs><rect x="8" y="8" width="240" height="240" rx="56" fill="url(#bg)"/>
<path d="M64 52 H156 a30 30 0 0 1 30 30 V128 a30 30 0 0 1 -30 30 H98 L58 192 L66 158 H64 a30 30 0 0 1 -30 -30 V82 a30 30 0 0 1 30 -30 Z" fill="#ff7a59"/>
<path d="M76 134 L102 70 L128 134 M84 114 H120" fill="none" stroke="#fff" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M118 108 H196 a28 28 0 0 1 28 28 V172 a28 28 0 0 1 -28 28 H190 L214 226 L168 200 H118 a28 28 0 0 1 -28 -28 V136 a28 28 0 0 1 28 -28 Z" fill="#2de2c0" opacity="0.95"/>
<path d="M161 122 V138 M132 144 H190 M176 148 L136 188 M148 150 L192 188" fill="none" stroke="#0a2a3a" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
</svg>''',

    'book': '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6a623"/><stop offset="1" stop-color="#b3440c"/></linearGradient>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b8ffb0"/><stop offset="1" stop-color="#22a447"/></linearGradient>
</defs><rect x="8" y="8" width="240" height="240" rx="56" fill="url(#bg)"/>
<path d="M128 108 C98 88 58 88 30 102 L30 206 C58 192 98 192 128 214 C158 192 198 192 226 206 L226 102 C198 88 158 88 128 108 Z" fill="#7c2d0a"/>
<path d="M128 100 C100 82 62 82 38 94 L38 192 C62 180 100 180 128 200 Z" fill="#fff6e0"/>
<path d="M128 100 C156 82 194 82 218 94 L218 192 C194 180 156 180 128 200 Z" fill="#ffe9bd"/>
<g stroke="#d99a3a" stroke-width="7" stroke-linecap="round" fill="none">
<path d="M58 118 Q86 112 108 124 M58 140 Q86 134 108 146 M58 162 Q86 156 108 168"/>
<path d="M148 124 Q170 112 198 118 M148 146 Q170 134 198 140 M148 168 Q170 156 198 162"/></g>
<line x1="128" y1="100" x2="128" y2="200" stroke="#b3440c" stroke-width="4"/>
<polygon points="128,12 100,56 128,100 156,56" fill="url(#g)" stroke="#eaffe6" stroke-width="5" stroke-linejoin="round"/>
<polygon points="128,12 100,56 128,56" fill="#d6ffd0" opacity="0.7"/>
</svg>''',

    'globe': '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#19c4d9"/><stop offset="1" stop-color="#0b5d86"/></linearGradient>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff4a8"/><stop offset="1" stop-color="#f5b800"/></linearGradient>
</defs><rect x="8" y="8" width="240" height="240" rx="56" fill="url(#bg)"/>
<circle cx="128" cy="128" r="74" fill="#ffffff" fill-opacity="0.16" stroke="#ffffff" stroke-width="9"/>
<ellipse cx="128" cy="128" rx="30" ry="74" fill="none" stroke="#ffffff" stroke-width="7"/>
<path d="M54 128 H202 M66 92 H190 M66 164 H190" stroke="#ffffff" stroke-width="7" stroke-linecap="round" fill="none"/>
<ellipse cx="128" cy="128" rx="108" ry="34" transform="rotate(-24 128 128)" fill="none" stroke="#ffd83a" stroke-width="9" stroke-dasharray="190 40" stroke-linecap="round"/>
<polygon points="206,54 190,80 206,106 222,80" fill="url(#g)" stroke="#fffbe0" stroke-width="4" stroke-linejoin="round"/>
</svg>''',

}


def _xmas_from_lingo(svg: str) -> str:
    """Lingo con il cappello di Babbo Natale su fondo rosso e verde (l'antenna sparisce sotto il cappello)."""
    cut = ('<line x1="128" y1="62" x2="128" y2="36" stroke="#dbe6ff" stroke-width="8" stroke-linecap="round"/>',
           '<circle cx="128" cy="30" r="13" fill="#6ee7ff"/><circle cx="128" cy="30" r="22" fill="#6ee7ff" opacity="0.25"/>')
    for part in cut:
        assert part in svg
        svg = svg.replace(part, '')
    svg = svg.replace('#4f7cff', '#c8283a').replace('#6a2fd6', '#14653a')
    hat = ('<g transform="rotate(-9 128 78)">'
           '<path d="M62 76 C70 20 130 4 176 20 C196 28 206 52 204 80 L186 66 Z" fill="#e8363d" stroke="#8e1620" stroke-width="4" stroke-linejoin="round"/>'
           '<rect x="50" y="62" width="150" height="30" rx="15" fill="#ffffff" stroke="#cfd8e2" stroke-width="3"/>'
           '<circle cx="204" cy="82" r="15" fill="#ffffff" stroke="#cfd8e2" stroke-width="3"/></g>')
    return svg.replace('</svg>', hat + '</svg>')


SVG['xmas'] = _xmas_from_lingo(SVG['lingo'])


def names():
    return list(SVG)


def valid(name: str) -> str:
    return name if name in SVG else DEFAULT


def image(name: str, size: int) -> QImage:
    renderer = QSvgRenderer(QByteArray(SVG[valid(name)].encode('utf-8')))
    im = QImage(size, size, QImage.Format.Format_ARGB32)
    im.fill(Qt.GlobalColor.transparent)
    p = QPainter(im)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(p)
    p.end()
    return im


def icon(name: str) -> QIcon:
    result = QIcon()
    for size in SIZES:
        result.addPixmap(QPixmap.fromImage(image(name, size)))
    return result


def apply(name: str, window=None) -> None:
    """Imposta l'icona di tutte le finestre (e della barra delle applicazioni di Windows) mentre il programma e' aperto."""
    ic = icon(name)
    app = QApplication.instance()
    if app is not None:
        app.setWindowIcon(ic)
    if window is not None:
        window.setWindowIcon(ic)
