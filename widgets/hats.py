# -*- coding: utf-8 -*-
"""I cappelli delle feste. Uno nuovo = un'immagine in resources/images/hats/<tema>.png (e la riga nel .qrc).

Il nome e' quello dello sfondo della festa ('newyear', 'christmas', 'halloween'...). Senza fondo, vista di fronte (e, se serve, <tema>_right.png),
con il bordo che appoggia sulla testa in basso."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPolygonF

# Per ogni cappello: quanto e' largo il bordo rispetto alla testa, quanta parte dell'immagine e' il bordo, di quanto
# il bordo scende sotto la cima della testa (in larghezze di testa), inclinazione in gradi e spostamento di lato
SHAPES = {
    'newyear': {'fit': 0.56, 'brim': 0.98, 'sink': 0.14, 'tilt': -12.0, 'side': -0.10},
    'christmas': {'fit': 0.86, 'brim': 0.86, 'sink': 0.24, 'tilt': -7.0, 'side': 0.0},
}
PLAIN = {'fit': 0.6, 'brim': 1.0, 'sink': 0.16, 'tilt': -8.0, 'side': 0.0}     # un cappello nuovo, senza misure sue

# La testa degli assistenti, in punti delle loro immagini: larghezza, e correzione del punto "cima della testa"
HEADS = {'base': (170.0, 2.0, 7.0), 'lingo-3d': (142.0, 3.0, -4.0), 'lingo-androide-f': (86.0, -1.0, 0.0)}
_images = {}
_bent_images = {}
_sized_images = {}

# Il cappello calzato. Per ogni modello e vista, in punti dell'immagine a partire dalla cima della testa:
# (centro, fondo del bordo al centro, larghezza del bordo, altezza, inclinazione, curva del bordo, pezzi davanti)
FITS = {
    ('christmas', 'base'): {
        'front': (7, 45, 172, 0.86, -3, 0.15, [('poly', (84, 6), (92, 6), (95, 76), (87, 76)),
                                              ('circle', 88, 8, 6)]),
        'left': (1, 45, 160, 0.86, -4, 0.15, [('poly', (50, 2), (58, 2), (59, 76), (51, 76)),
                                             ('circle', 54, 5, 7)]),
        'right': (4, 42, 158, 0.88, 3, 0.15, [('poly', (-68, -2), (-60, -2), (-59, 76), (-67, 76)),
                                             ('circle', -64, -3, 9)])},
    ('christmas', 'lingo-3d'): {
        'front': (3, 58, 158, 0.95, -3, 0.0, [('poly', (73, -14), (87, -14), (85, 40), (73, 40))]),
        'left': (0, 58, 156, 0.95, -12, 0.0, [('poly', (78, -20), (94, -20), (86, 50), (76, 50))]),
        'right': (-1, 58, 156, 0.95, 12, 0.0, [])},
    ('christmas', 'lingo-androide-f'): {
        'front': (-1, 37, 89, 0.87, -2, 0.12, []),
        'left': (5, 39, 94, 0.87, 7, 0.10, [('circle', 9, 61, 22)]),
        'right': (-5, 39, 94, 0.87, -7, 0.10, [('circle', -9, 61, 22)])},
}


def image(name) -> QImage:
    if name not in _images:
        _images[name] = QImage(f':/images/hats/{name}.png') if name else QImage()
    return _images[name]


def draw(p: QPainter, name: str, model: str, top: QPointF, unit: float, right: bool = False) -> bool:
    """`top` e' la cima della testa nel riquadro, `unit` quanto vale un punto dell'immagine. False se manca.
    `right`: sta camminando verso destra; se c'e' <tema>_right.png si usa quella vista."""
    picture = image(name)
    if right and not image(f'{name}_right').isNull():
        picture = image(f'{name}_right')
    if picture.isNull():
        return False
    shape = SHAPES.get(name, PLAIN)
    width, dx, dy = HEADS.get(model, (100.0, 0.0, 0.0))
    wide = width * shape['fit'] / shape['brim']
    tall = wide * picture.height() / picture.width()
    p.save()
    p.translate(top.x() + (dx + width * shape['side']) * unit, top.y() + (dy + width * shape['sink']) * unit)
    p.rotate(shape['tilt'])
    p.scale(unit, unit)
    p.drawImage(QRectF(-wide / 2, -tall, wide, tall), picture)
    p.restore()
    return True


def fitted(name: str, model: str) -> bool:
    """Ha le misure per calzare su quell'assistente (altrimenti si appoggia in cima con `draw`)."""
    return (name, model) in FITS and not image(name).isNull()


def _bent(picture_name: str, bend: float):
    """L'immagine col bordo curvato (i lati scendono di `bend` larghezze) e le misure del bordo: (immagine, sinistra,
    destra, fondo al centro), in punti dell'immagine."""
    key = (picture_name, bend)
    if key not in _bent_images:
        source = image(picture_name)
        w, h = source.width(), source.height()
        row = [x for x in range(w) if source.pixelColor(x, int(h * 0.82)).alpha() > 128]
        left, right = row[0], row[-1]
        middle, half = (left + right) / 2, (right - left) / 2
        drop = bend * (right - left)
        result = QImage(w, h + int(abs(drop)) + 2, QImage.Format.Format_ARGB32_Premultiplied)
        result.fill(0)
        p = QPainter(result)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        slices = 24                                    # fasce orizzontali: la punta resta ferma, il bordo si curva
        for x in range(w):
            u = min(1.0, abs(x - middle) / half) ** 2
            for i in range(slices):
                top, bottom = h * i / slices, h * (i + 1) / slices
                shift = [drop * u * min(1.0, (y / h) ** 2) for y in (top, bottom)]
                p.drawImage(QRectF(x, top + shift[0], 1, bottom + shift[1] - top - shift[0] + 0.6), source,
                            QRectF(x, top, 1, bottom - top))
        p.end()
        column = int(middle)
        base = max(y for y in range(result.height()) if result.pixelColor(column, y).alpha() > 128)
        _bent_images[key] = result, left, right, base
    return _bent_images[key]


def _sized(picture: QImage, width: int, key) -> QImage:
    """Ridotta bene (una volta sola) alla larghezza in pixel che serve: nitida come il personaggio."""
    key = (key, width)
    if key not in _sized_images:
        if len(_sized_images) > 60:
            _sized_images.clear()
        _sized_images[key] = picture.scaledToWidth(max(1, width), Qt.TransformationMode.SmoothTransformation)
    return _sized_images[key]


def wear(p: QPainter, name: str, model: str, view: str, head, frame: QImage, size) -> None:
    """Calza il cappello. Il riquadro di `p` e' in punti dell'immagine del personaggio; `head` e' la cima della testa,
    `frame` l'immagine appena disegnata (grande `size` = larghezza e altezza in quei punti), `view` 'front', 'left' o
    'right'. Sopra al cappello si ridisegnano antenne e cuffie."""
    cx, bottom, width, tall, tilt, bend, over = FITS[name, model][view]
    picture_name = name if view == 'front' or image(f'{name}_{view}').isNull() else f'{name}_{view}'
    bent, left, right, base = _bent(picture_name, bend)
    unit = width / (right - left)                               # punti del personaggio per ogni punto del cappello
    rect = QRectF(-(left + right) / 2 * unit, -base * unit * tall, bent.width() * unit, bent.height() * unit * tall)
    anchor = QPointF(head[0] + cx, head[1] + bottom)
    scale = max(0.1, (p.worldTransform().m11() ** 2 + p.worldTransform().m12() ** 2) ** 0.5
                * p.device().devicePixelRatioF())
    hat = _sized(bent, round(rect.width() * scale), picture_name + str(bend))
    whole = QRectF(0, 0, size[0], size[1])

    # ombra morbida del bordo sul personaggio (solo dove c'e' il personaggio)
    area = QRectF(anchor.x() - width, anchor.y() - width * 0.5, width * 2, width)
    shade = QImage(max(1, round(area.width() * scale)), max(1, round(area.height() * scale)),
                   QImage.Format.Format_ARGB32_Premultiplied)
    shade.fill(0)
    q = QPainter(shade)
    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    q.scale(scale, scale)
    q.translate(-area.left(), -area.top())
    q.setClipRect(whole)
    q.save()
    q.translate(anchor.x(), anchor.y() + width * 0.085)
    q.rotate(tilt)
    silhouette = QImage(hat)
    tint = QPainter(silhouette)
    tint.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    tint.fillRect(silhouette.rect(), QColor(20, 30, 50, 175))
    tint.end()
    small = silhouette.scaledToWidth(max(2, silhouette.width() // 6), Qt.TransformationMode.SmoothTransformation)
    q.drawImage(rect, small)
    q.restore()
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    q.drawImage(whole, frame)
    q.end()
    p.drawImage(area, shade)

    p.save()
    p.translate(anchor)
    p.rotate(tilt)
    p.drawImage(rect, hat)
    p.restore()

    for shape in over:                                           # antenne e cuffie passano davanti
        path = QPainterPath()
        if shape[0] == 'circle':
            path.addEllipse(QPointF(head[0] + shape[1], head[1] + shape[2]), shape[3], shape[3])
        else:
            path.addPolygon(QPolygonF([QPointF(head[0] + x, head[1] + y) for x, y in shape[1:]]))
            path.closeSubpath()
        p.save()
        p.setClipPath(path, Qt.ClipOperation.IntersectClip)
        p.drawImage(whole, frame)
        p.restore()
