from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget


# Legacy 10-band labels; the Pro 4 has its own frequency layout.
EQ_FREQUENCIES = ("31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k")
PRO4_EQ_FREQUENCIES = ("60", "125", "250", "500", "1k", "2k", "4k", "8k", "12k", "16k")


class EqualizerCurve(QWidget):
    """A band-gain preview, not a measured frequency response."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = []
        self.setMinimumHeight(145)
        self.setAccessibleName(self.tr("Equalizer band gain preview"))

    def set_values(self, values):
        self.values = list(values)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(46, 14, max(1, self.width() - 66), max(1, self.height() - 40))
        muted = self.palette().mid().color()
        for gain in (-6, -3, 0, 3, 6):
            y = area.center().y() - gain / 12 * area.height()
            painter.setPen(QPen(muted, 1, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(self.palette().text().color())
            painter.drawText(QRectF(0, y - 10, 39, 20), Qt.AlignmentFlag.AlignRight,
                             f"{gain:+d} dB" if gain else "0 dB")
        if not self.values:
            return
        points = [QPointF(area.left() + i / max(1, len(self.values) - 1) * area.width(),
                          area.center().y() - value / 120 * area.height())
                  for i, value in enumerate(self.values)]
        path = QPainterPath(points[0])
        for point in points[1:]:
            path.lineTo(point)
        fill = QPainterPath(path)
        fill.lineTo(area.right(), area.bottom())
        fill.lineTo(area.left(), area.bottom())
        fill.closeSubpath()
        accent = self.palette().highlight().color()
        shade = QColor(accent)
        shade.setAlpha(25)
        painter.fillPath(fill, shade)
        painter.setPen(QPen(accent, 2.5))
        painter.drawPath(path)
        painter.setBrush(accent)
        for point in points:
            painter.drawEllipse(point, 3.5, 3.5)

