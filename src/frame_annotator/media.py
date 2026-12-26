"""CPU-only OpenCV media reader with explicit zero-based frame seeking."""

from pathlib import Path

import cv2
import numpy as np

from .models import MediaInfo

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".avi"}


class MediaError(Exception):
    """Unsupported or unreadable media."""


class MediaReader:
    """Owns a video capture; images are decoded once and cached."""

    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        self._capture: cv2.VideoCapture | None = None
        self._image: np.ndarray | None = None
        self.current_index = 0
        suffix = self.path.suffix.lower()
        if not self.path.is_file():
            raise MediaError(f"File not found: {self.path}")
        if suffix in IMAGE_SUFFIXES:
            try:
                self._image = cv2.imread(str(self.path), cv2.IMREAD_COLOR)
            except cv2.error as exc:
                raise MediaError(f"Cannot decode image: {self.path}") from exc
            if self._image is None:
                raise MediaError(f"Cannot decode image: {self.path}")
            height, width = self._image.shape[:2]
            self.info = MediaInfo(self.path.name, "image", width, height, None, 1)
        elif suffix in VIDEO_SUFFIXES:
            try:
                capture = cv2.VideoCapture(str(self.path))
            except cv2.error as exc:
                raise MediaError(f"Cannot open video: {self.path}") from exc
            if not capture.isOpened():
                capture.release()
                raise MediaError(f"Cannot open video: {self.path}")
            self._capture = capture
            width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
            count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = float(capture.get(cv2.CAP_PROP_FPS))
            try:
                self.info = MediaInfo(self.path.name, "video", width, height, fps, count)
                self.frame(0)
            except (ValueError, MediaError) as exc:
                self.close()
                raise MediaError(f"Invalid video: {self.path}: {exc}") from exc
        else:
            raise MediaError(f"Unsupported file type: {suffix}")

    def frame(self, index: int) -> np.ndarray:
        """Return BGR pixels for the requested zero-based frame."""
        if not isinstance(index, int) or not 0 <= index < self.info.frame_count:
            raise IndexError(f"Frame {index} outside 0..{self.info.frame_count - 1}")
        if self._image is not None:
            return self._image.copy()
        if self._capture is None:
            raise MediaError("Media reader is closed")
        try:
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, image = self._capture.read()
        except cv2.error as exc:
            raise MediaError(f"Cannot decode frame {index}") from exc
        if not ok or image is None:
            raise MediaError(f"Cannot decode frame {index}")
        actual = self._capture.get(cv2.CAP_PROP_POS_FRAMES)
        if abs(actual - (index + 1)) > 0.5:
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            for _ in range(index + 1):
                try:
                    ok, image = self._capture.read()
                except cv2.error as exc:
                    raise MediaError(f"Cannot decode frame {index}") from exc
                if not ok or image is None:
                    raise MediaError(f"Cannot decode frame {index}")
        self.current_index = index
        return image

    def timestamp(self, index: int) -> float | None:
        return index / self.info.fps if self.info.fps else None

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def __enter__(self) -> "MediaReader":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
