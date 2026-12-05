"""image://wnyfield/<layer>/<hour>/<step>/<version>: the forecast grid as a smooth colour field,
`step` of STEPS between this hour and the next (values interpolated in time, then coloured: one
picture on screen at a time, so playback has no fading dips or flashes).
The grid is upsampled bilinearly in Python and coloured value by value (colours mixed after
interpolation stay true to the scale); Qt then scales the small image smoothly on the GPU.
Images are built as one RGBA buffer (fast) and may be requested from Qt's loader thread."""
import threading

from PySide6.QtGui import QColor, QImage
from PySide6.QtQuick import QQuickImageProvider

from . import maps

SIZE = 72
STEPS = 6


def build(grid, layer, hour, step=0, size=SIZE):
    buf = bytearray(size * size * 4)
    k = 0
    for row in maps.field_values(grid, layer, hour, size, t=step / STEPS):
        for v in row:
            buf[k:k + 4] = bytes(maps.colour(layer, v))
            k += 4
    return QImage(bytes(buf), size, size, size * 4, QImage.Format.Format_RGBA8888).copy()


class FieldProvider(QQuickImageProvider):
    def __init__(self, backend):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.backend = backend
        self._cache = {}
        self._lock = threading.Lock()

    def requestImage(self, ident, size, requested):
        try:
            layer, hour, step, version = ident.split("/")[:4]
            hour, step = int(hour), int(step)
        except ValueError:
            layer, hour, step, version = None, 0, 0, ""
        key = (layer, hour, step, version)
        with self._lock:
            hit = self._cache.get(key)
        if hit is not None:
            return hit
        g = self.backend.map_grid
        if not layer or not g or layer not in maps.SCALES or not 0 <= hour < len(g["times"]):
            img = QImage(SIZE, SIZE, QImage.Format.Format_RGBA8888)
            img.fill(QColor(0, 0, 0, 0))
            return img
        img = build(g, layer, hour, step)
        with self._lock:
            if len(self._cache) > 160:
                self._cache.clear()
            self._cache[key] = img
        return img
