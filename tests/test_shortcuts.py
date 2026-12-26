import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolBar

from frame_annotator.gui.window import MainWindow
from frame_annotator.models import Point


def test_shortcuts_respect_label_typing(tmp_path):
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "image.png"
    assert cv2.imwrite(str(path), np.zeros((20, 30, 3), dtype=np.uint8))
    window = MainWindow()
    window.open_media(path)
    window.show()
    app.processEvents()
    window.canvas.setFocus()
    QTest.keyClick(window.canvas, Qt.Key.Key_P)
    assert window.canvas.mode == "point"
    window.label_input.setFocus()
    QTest.keyClick(window.label_input, Qt.Key.Key_B)
    assert window.label_input.text().endswith("b")
    assert window.canvas.mode == "point"
    window.state.add(Point.create("p", 1, 1))
    QTest.keyClick(window.label_input, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert len(window.state.annotations()) == 1
    window.canvas.setFocus()
    QTest.keyClick(window.canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert window.state.annotations() == []
    QTest.keyClick(window.canvas, Qt.Key.Key_Z,
                   Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert len(window.state.annotations()) == 1
    window.close()


def test_toolbar_actions_ignore_qt_checked_argument():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    toolbar = window.findChild(QToolBar)
    actions = {action.text(): action for action in toolbar.actions()}
    for label, mode in (("Point", "point"), ("Box", "box"),
                        ("Pan", "pan"), ("Select", "select")):
        actions[label].trigger()
        assert window.canvas.mode == mode
    actions["Zoom +"].trigger()
    assert window.canvas.zoom == 1.25
    actions["Zoom −"].trigger()
    assert window.canvas.zoom == 1.0
    window.close()
    app.processEvents()
