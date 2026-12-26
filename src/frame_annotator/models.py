"""Validated annotation and media value objects in original pixel coordinates."""

from dataclasses import dataclass
from math import isfinite
from typing import Literal
from uuid import uuid4


def _finite(*values: float) -> bool:
    return all(isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) for value in values)


@dataclass(frozen=True)
class Point:
    id: str
    label: str
    x: float
    y: float
    type: Literal["point"] = "point"

    def __post_init__(self) -> None:
        if self.type != "point" or not isinstance(self.id, str) or not self.id or not isinstance(self.label, str) or not self.label.strip() or not _finite(self.x, self.y):
            raise ValueError("Point requires an ID, label and finite coordinates")

    @classmethod
    def create(cls, label: str, x: float, y: float) -> "Point":
        return cls(str(uuid4()), label.strip(), x, y)


@dataclass(frozen=True)
class BoundingBox:
    id: str
    label: str
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    type: Literal["bbox"] = "bbox"

    def __post_init__(self) -> None:
        if self.type != "bbox" or not isinstance(self.id, str) or not self.id or not isinstance(self.label, str) or not self.label.strip() or not _finite(self.x_min, self.y_min, self.x_max, self.y_max):
            raise ValueError("Box requires an ID, label and finite coordinates")
        if self.x_min >= self.x_max or self.y_min >= self.y_max:
            raise ValueError("Box must have positive width and height")

    @classmethod
    def create(cls, label: str, x_min: float, y_min: float, x_max: float, y_max: float) -> "BoundingBox":
        return cls(str(uuid4()), label.strip(), x_min, y_min, x_max, y_max)


Annotation = Point | BoundingBox


@dataclass(frozen=True)
class MediaInfo:
    filename: str
    type: Literal["image", "video"]
    width: int
    height: int
    fps: float | None
    frame_count: int

    def __post_init__(self) -> None:
        if not isinstance(self.filename, str) or not self.filename or self.type not in ("image", "video"):
            raise ValueError("Invalid media name or type")
        if any(type(number) is not int or number <= 0 for number in (self.width, self.height, self.frame_count)):
            raise ValueError("Media dimensions and frame count must be positive")
        if self.type == "image" and (self.frame_count != 1 or self.fps is not None):
            raise ValueError("Images have one frame and no FPS")
        if self.type == "video" and (self.fps is None or not _finite(self.fps) or self.fps <= 0):
            raise ValueError("Videos require positive FPS")


def validate_annotation(annotation: Annotation, width: int, height: int) -> None:
    """Reject annotations outside the original media extent."""
    if isinstance(annotation, Point):
        valid = 0 <= annotation.x < width and 0 <= annotation.y < height
    else:
        valid = 0 <= annotation.x_min < annotation.x_max <= width and 0 <= annotation.y_min < annotation.y_max <= height
    if not valid:
        raise ValueError("Annotation is outside media bounds")
