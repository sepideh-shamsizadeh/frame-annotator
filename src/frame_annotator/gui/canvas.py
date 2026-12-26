"""Image canvas with point, box, selection, resize, zoom and pan interactions."""

import hashlib
from dataclasses import replace

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..geometry import ViewTransform
from ..models import Annotation, BoundingBox, Point


class AnnotationCanvas(QWidget):
    created = Signal(object)
    changed = Signal(object)
    selected = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(320, 240)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.mode = "select"
        self.show_overlays = True
        self.annotations: list[Annotation] = []
        self.selected_id: str | None = None
        self._image: QImage | None = None
        self._frame_size = (1, 1)
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0
        self._start: tuple[float, float] | None = None
        self._last_mouse: QPointF | None = None
        self._drag_kind: str | None = None
        self._original: Annotation | None = None
        self._preview: Annotation | None = None

    def set_frame(self, bgr: np.ndarray) -> None:
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        height, width = rgb.shape[:2]
        self._image = QImage(rgb.data, width, height, rgb.strides[0], QImage.Format.Format_RGB888).copy()
        self._frame_size = (width, height)
        self.update()

    def transform(self) -> ViewTransform:
        return ViewTransform(*self._frame_size, max(1, self.width()), max(1, self.height()),
                             self.zoom, self.pan_x, self.pan_y)

    def fit(self) -> None:
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0
        self.update()

    def zoom_by(self, factor: float) -> None:
        self.zoom = max(0.1, min(20.0, self.zoom * factor))
        self.update()

    def _color(self, label: str) -> QColor:
        hue = int.from_bytes(hashlib.sha1(label.encode()).digest()[:2], "big") % 360
        return QColor.fromHsv(hue, 215, 245)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#20242b"))
        if self._image is None:
            painter.setPen(QColor("#d5dae0"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Open an image or video to begin")
            return
        view = self.transform()
        ox, oy = view.offset
        painter.drawImage(QRectF(ox, oy, self._frame_size[0] * view.scale,
                                self._frame_size[1] * view.scale), self._image)
        if not self.show_overlays:
            return
        for item in self.annotations:
            if item.id == self.selected_id and self._preview is not None:
                item = self._preview
            color = self._color(item.label)
            painter.setPen(QPen(color, 3 if item.id == self.selected_id else 2))
            if isinstance(item, Point):
                x, y = view.to_canvas(item.x, item.y)
                painter.setBrush(color)
                painter.drawEllipse(QPointF(x, y), 5, 5)
                painter.drawText(QPointF(x + 8, y - 8), item.label)
            else:
                x1, y1 = view.to_canvas(item.x_min, item.y_min)
                x2, y2 = view.to_canvas(item.x_max, item.y_max)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(QRectF(QPointF(x1, y1), QPointF(x2, y2)))
                painter.drawText(QPointF(x1 + 3, y1 - 5), item.label)
                if item.id == self.selected_id:
                    painter.setBrush(color)
                    for x in (x1, x2):
                        for y in (y1, y2):
                            painter.drawRect(QRectF(x - 4, y - 4, 8, 8))
        if self.mode == "box" and self._start and self._last_mouse:
            x1, y1 = view.to_canvas(*self._start)
            painter.setPen(QPen(QColor("#ffffff"), 1, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(QPointF(x1, y1), self._last_mouse).normalized())

    def _hit(self, position: QPointF) -> tuple[Annotation | None, str | None]:
        view = self.transform()
        x, y = position.x(), position.y()
        for item in reversed(self.annotations):
            if isinstance(item, Point):
                px, py = view.to_canvas(item.x, item.y)
                if abs(x - px) <= 9 and abs(y - py) <= 9:
                    return item, "move"
            else:
                x1, y1 = view.to_canvas(item.x_min, item.y_min)
                x2, y2 = view.to_canvas(item.x_max, item.y_max)
                if x1 - 6 <= x <= x2 + 6 and y1 - 6 <= y <= y2 + 6:
                    left, right = abs(x - x1) <= 7, abs(x - x2) <= 7
                    top, bottom = abs(y - y1) <= 7, abs(y - y2) <= 7
                    edge = ("l" if left else "r" if right else "") + ("t" if top else "b" if bottom else "")
                    return item, edge or "move"
        return None, None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._last_mouse = event.position()
        if event.button() == Qt.MouseButton.MiddleButton or self.mode == "pan":
            self._drag_kind = "pan"
            return
        if event.button() != Qt.MouseButton.LeftButton or self._image is None:
            return
        view = self.transform()
        if self.mode == "point" and view.contains(event.position().x(), event.position().y()):
            self.created.emit(("point", *view.to_image(event.position().x(), event.position().y())))
        elif self.mode == "box" and view.contains(event.position().x(), event.position().y()):
            self._start = view.to_image(event.position().x(), event.position().y())
        elif self.mode == "select":
            self._original, self._drag_kind = self._hit(event.position())
            self.selected_id = self._original.id if self._original else None
            self.selected.emit(self.selected_id)
            self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._last_mouse is None:
            return
        if self._drag_kind == "pan":
            self.pan_x += event.position().x() - self._last_mouse.x()
            self.pan_y += event.position().y() - self._last_mouse.y()
        elif self._drag_kind and self._original and self.mode == "select":
            view = self.transform()
            dx = (event.position().x() - self._last_mouse.x()) / view.scale
            dy = (event.position().y() - self._last_mouse.y()) / view.scale
            current = self._preview or self._original
            width, height = self._frame_size
            if isinstance(current, Point):
                self._preview = replace(current, x=min(width - 1, max(0, current.x + dx)),
                                        y=min(height - 1, max(0, current.y + dy)))
            elif self._drag_kind == "move":
                dx = min(width - current.x_max, max(-current.x_min, dx))
                dy = min(height - current.y_max, max(-current.y_min, dy))
                self._preview = replace(current, x_min=current.x_min + dx, x_max=current.x_max + dx,
                                        y_min=current.y_min + dy, y_max=current.y_max + dy)
            else:
                updates = {}
                if "l" in self._drag_kind:
                    updates["x_min"] = min(current.x_max - 1, max(0, current.x_min + dx))
                if "r" in self._drag_kind:
                    updates["x_max"] = max(current.x_min + 1, min(width, current.x_max + dx))
                if "t" in self._drag_kind:
                    updates["y_min"] = min(current.y_max - 1, max(0, current.y_min + dy))
                if "b" in self._drag_kind:
                    updates["y_max"] = max(current.y_min + 1, min(height, current.y_max + dy))
                self._preview = replace(current, **updates)
        self._last_mouse = event.position()
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self.mode == "box" and self._start and self._image is not None:
            view = self.transform()
            x, y = view.to_image(event.position().x(), event.position().y())
            width, height = self._frame_size
            x = min(width, max(0, x))
            y = min(height, max(0, y))
            x1, x2 = sorted((self._start[0], x))
            y1, y2 = sorted((self._start[1], y))
            if x2 - x1 >= 1 and y2 - y1 >= 1:
                self.created.emit(("bbox", x1, y1, x2, y2))
        elif self._preview is not None and self._preview != self._original:
            self.changed.emit(self._preview)
        self._start = None
        self._drag_kind = None
        self._original = None
        self._preview = None
        self._last_mouse = None
        self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.zoom_by(1.2 if event.angleDelta().y() > 0 else 1 / 1.2)
