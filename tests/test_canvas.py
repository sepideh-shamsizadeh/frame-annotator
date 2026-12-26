import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from frame_annotator.gui.canvas import AnnotationCanvas
from frame_annotator.models import BoundingBox, Point


def test_point_box_move_and_resize_in_original_pixels():
    app = QApplication.instance() or QApplication([])
    canvas = AnnotationCanvas()
    canvas.resize(400, 300)
    canvas.set_frame(np.zeros((100, 200, 3), dtype=np.uint8))
    canvas.show()
    app.processEvents()
    created, changed = [], []
    canvas.created.connect(created.append)
    canvas.changed.connect(changed.append)
    view = canvas.transform()
    start = QPoint(*map(round, view.to_canvas(20, 30)))
    end = QPoint(*map(round, view.to_canvas(80, 70)))
    canvas.mode = "point"
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=start)
    assert created[0][0] == "point"
    assert created[0][1:] == pytest.approx((20, 30))
    canvas.mode = "box"
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(canvas, end)
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=end)
    assert created[1][0] == "bbox"
    assert created[1][1:] == pytest.approx((20, 30, 80, 70))
    box = BoundingBox.create("car", *created[1][1:])
    point = Point.create("nose", *created[0][1:])
    canvas.annotations = [point, box]
    canvas.mode = "select"
    center = QPoint(*map(round, view.to_canvas(50, 50)))
    moved = QPoint(*map(round, view.to_canvas(60, 55)))
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=center)
    QTest.mouseMove(canvas, moved)
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=moved)
    assert changed and isinstance(changed[-1], BoundingBox)
    assert changed[-1].x_min == pytest.approx(30)
    assert changed[-1].y_min == pytest.approx(35)
    canvas.annotations = [point, changed[-1]]
    corner = QPoint(*map(round, view.to_canvas(90, 75)))
    bigger = QPoint(*map(round, view.to_canvas(100, 80)))
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=corner)
    QTest.mouseMove(canvas, bigger)
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=bigger)
    assert changed[-1].x_max == pytest.approx(100)
    assert changed[-1].y_max == pytest.approx(80)
    canvas.close()
