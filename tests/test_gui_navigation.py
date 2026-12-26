import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from frame_annotator.gui.window import MainWindow


def test_window_video_navigation_matches_index(tmp_path):
    app = QApplication.instance() or QApplication([])
    path = tmp_path / "frames.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (32, 24))
    assert writer.isOpened()
    for value in (30, 120, 210):
        writer.write(np.full((24, 32, 3), value, dtype=np.uint8))
    writer.release()
    window = MainWindow()
    window.open_media(path)
    assert window.state is not None
    for index, expected in ((2, 210), (0, 30), (1, 120)):
        window._show_frame(index)
        assert window.state.index == index
        assert window.reader.current_index == index
        assert window.slider.value() == index
        assert window.frame_spin.value() == index
        assert abs(window.canvas._image.pixelColor(0, 0).red() - expected) < 10
    window.close()
    app.processEvents()
