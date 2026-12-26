"""Versioned, validated JSON storage with atomic replacement."""

import json
import math
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from .models import Annotation, BoundingBox, MediaInfo, Point, validate_annotation

SCHEMA_VERSION = 1


def encode_project(info: MediaInfo, frames: dict[int, list[Annotation]]) -> dict:
    """Serialize only annotated frames, ordered by zero-based index."""
    result = []
    seen_ids: set[str] = set()
    for index, annotations in sorted(frames.items()):
        if not 0 <= index < info.frame_count:
            raise ValueError("Frame index out of range")
        if not annotations:
            continue
        for annotation in annotations:
            validate_annotation(annotation, info.width, info.height)
            if annotation.id in seen_ids:
                raise ValueError("Duplicate annotation ID")
            seen_ids.add(annotation.id)
        result.append({"index": index, "timestamp_seconds": index / info.fps if info.fps else None,
                       "annotations": [asdict(item) for item in annotations]})
    return {"schema_version": SCHEMA_VERSION, "media": asdict(info), "frames": result}


def decode_project(data: dict, expected_media: MediaInfo | None = None) -> tuple[MediaInfo, dict[int, list[Annotation]]]:
    """Validate a full project before accepting any annotations."""
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported annotation schema version")
    try:
        info = MediaInfo(**data["media"])
        if expected_media is not None and info != expected_media:
            raise ValueError("Annotation media metadata does not match opened media")
        frames: dict[int, list[Annotation]] = {}
        ids: set[str] = set()
        for item in data["frames"]:
            index = item["index"]
            if type(index) is not int or not 0 <= index < info.frame_count or index in frames:
                raise ValueError("Invalid or duplicate frame index")
            timestamp = index / info.fps if info.fps else None
            actual_timestamp = item.get("timestamp_seconds")
            if (actual_timestamp is None) != (timestamp is None) or (timestamp is not None and
                    (not isinstance(actual_timestamp, (int, float)) or not math.isclose(actual_timestamp, timestamp, abs_tol=1e-6))):
                raise ValueError("Invalid frame timestamp")
            annotations: list[Annotation] = []
            for raw in item["annotations"]:
                kind = raw.get("type")
                annotation = Point(**raw) if kind == "point" else BoundingBox(**raw) if kind == "bbox" else None
                if annotation is None or annotation.type != kind:
                    raise ValueError("Unknown annotation type")
                validate_annotation(annotation, info.width, info.height)
                if annotation.id in ids:
                    raise ValueError("Duplicate annotation ID")
                ids.add(annotation.id)
                annotations.append(annotation)
            if not annotations:
                raise ValueError("Empty frames must be omitted")
            frames[index] = annotations
        return info, frames
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Malformed annotation project: {exc}") from exc


def load_project(path: str | Path, expected_media: MediaInfo | None = None) -> tuple[MediaInfo, dict[int, list[Annotation]]]:
    try:
        with Path(path).open(encoding="utf-8") as stream:
            return decode_project(json.load(stream), expected_media)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load annotation JSON: {exc}") from exc


def save_project(path: str | Path, info: MediaInfo, frames: dict[int, list[Annotation]]) -> None:
    """Write to a sibling temp file, sync, then atomically replace destination."""
    target = Path(path)
    payload = encode_project(info, frames)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent,
                                         prefix=f".{target.name}.", suffix=".tmp", delete=False) as stream:
            temp_path = stream.name
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, target)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
