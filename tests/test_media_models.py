import cv2
import numpy as np
import pytest

from frame_annotator.geometry import ViewTransform
from frame_annotator.media import MediaError, MediaReader
from frame_annotator.models import BoundingBox, Point, validate_annotation


@pytest.mark.parametrize("suffix", [".png", ".jpg", ".bmp", ".tiff"])
def test_image_loading(tmp_path, suffix):
    path = tmp_path / f"image{suffix}"
    image = np.zeros((24, 32, 3), dtype=np.uint8)
    image[4, 5] = (10, 20, 30)
    assert cv2.imwrite(str(path), image)
    with MediaReader(path) as reader:
        assert (reader.info.width, reader.info.height, reader.info.frame_count) == (32, 24, 1)
        assert np.max(np.abs(reader.frame(0)[4, 5].astype(int) - np.array((10, 20, 30)))) < 15
        with pytest.raises(IndexError):
            reader.frame(1)


def test_video_seek_and_index(tmp_path):
    path = tmp_path / "video.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (32, 24))
    assert writer.isOpened()
    for value in (20, 90, 170, 240):
        writer.write(np.full((24, 32, 3), value, dtype=np.uint8))
    writer.release()
    with MediaReader(path) as reader:
        assert reader.info.frame_count == 4
        assert reader.info.fps == pytest.approx(10)
        for index, expected in ((3, 240), (1, 90), (0, 20), (2, 170)):
            frame = reader.frame(index)
            assert reader.current_index == index
            assert abs(float(frame.mean()) - expected) < 10
        assert reader.timestamp(2) == pytest.approx(0.2)


def test_bad_media(tmp_path):
    path = tmp_path / "bad.png"
    path.write_bytes(b"corrupt")
    with pytest.raises(MediaError):
        MediaReader(path)
    with pytest.raises(MediaError):
        MediaReader(tmp_path / "missing.mp4")
    video = tmp_path / "bad.avi"
    video.write_bytes(b"corrupt")
    with pytest.raises(MediaError):
        MediaReader(video)


def test_validation_and_transform():
    validate_annotation(Point.create("nose", 0, 0), 100, 50)
    validate_annotation(BoundingBox.create("car", 0, 0, 100, 50), 100, 50)
    with pytest.raises(ValueError):
        Point.create("", 1, 2)
    with pytest.raises(ValueError):
        BoundingBox.create("car", 4, 4, 2, 3)
    with pytest.raises(ValueError):
        validate_annotation(Point.create("nose", 100, 0), 100, 50)
    view = ViewTransform(100, 50, 300, 300, zoom=2, pan_x=17, pan_y=-9)
    assert view.to_image(*view.to_canvas(33, 22)) == pytest.approx((33, 22))
    view.fit()
    assert view.zoom == 1 and view.pan_x == 0
    view.viewport_width, view.viewport_height = 600, 250
    assert view.to_image(*view.to_canvas(99, 49)) == pytest.approx((99, 49))
