"""Annotation project state, history and automatic persistence."""

from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from .models import Annotation, MediaInfo, validate_annotation
from .storage import load_project, save_project


class ProjectState:
    """All mutations are per-project undoable and saved immediately."""

    def __init__(self, info: MediaInfo, save_path: str | Path):
        self.info = info
        self.save_path = Path(save_path)
        self.frames: dict[int, list[Annotation]] = {}
        if self.save_path.exists():
            _, self.frames = load_project(self.save_path, info)
        self.index = 0
        self._undo: list[dict[int, list[Annotation]]] = []
        self._redo: list[dict[int, list[Annotation]]] = []

    def annotations(self, index: int | None = None) -> list[Annotation]:
        return list(self.frames.get(self.index if index is None else index, []))

    def _snapshot(self) -> dict[int, list[Annotation]]:
        return {index: list(items) for index, items in self.frames.items()}

    def _commit(self, before: dict[int, list[Annotation]]) -> None:
        if self.frames == before:
            return
        try:
            self.save()
        except Exception:
            self.frames = before
            raise
        self._undo.append(before)
        self._redo.clear()

    def save(self) -> None:
        save_project(self.save_path, self.info, self.frames)

    def set_index(self, index: int) -> None:
        if not 0 <= index < self.info.frame_count:
            raise IndexError(index)
        self.index = index

    def add(self, annotation: Annotation) -> None:
        validate_annotation(annotation, self.info.width, self.info.height)
        if any(annotation.id == item.id for items in self.frames.values() for item in items):
            raise ValueError("Duplicate annotation ID")
        before = self._snapshot()
        self.frames.setdefault(self.index, []).append(annotation)
        self._commit(before)

    def update(self, annotation: Annotation) -> None:
        validate_annotation(annotation, self.info.width, self.info.height)
        before = self._snapshot()
        items = self.frames.get(self.index, [])
        for position, old in enumerate(items):
            if old.id == annotation.id and type(old) is type(annotation):
                items[position] = annotation
                self._commit(before)
                return
        raise KeyError(annotation.id)

    def delete(self, annotation_id: str) -> None:
        before = self._snapshot()
        items = self.frames.get(self.index, [])
        filtered = [item for item in items if item.id != annotation_id]
        if len(filtered) == len(items):
            raise KeyError(annotation_id)
        if filtered:
            self.frames[self.index] = filtered
        else:
            self.frames.pop(self.index, None)
        self._commit(before)

    def clear(self) -> None:
        before = self._snapshot()
        self.frames.pop(self.index, None)
        self._commit(before)

    def copy_previous(self) -> None:
        if self.index == 0:
            return
        before = self._snapshot()
        copies = [replace(item, id=str(uuid4())) for item in self.annotations(self.index - 1)]
        self.frames.setdefault(self.index, []).extend(copies)
        self._commit(before)

    def undo(self) -> bool:
        if not self._undo:
            return False
        prior = self._undo.pop()
        current = self._snapshot()
        self.frames = prior
        try:
            self.save()
        except Exception:
            self.frames = current
            self._undo.append(prior)
            raise
        self._redo.append(current)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        later = self._redo.pop()
        current = self._snapshot()
        self.frames = later
        try:
            self.save()
        except Exception:
            self.frames = current
            self._redo.append(later)
            raise
        self._undo.append(current)
        return True

    def import_json(self, path: str | Path) -> None:
        _, imported = load_project(path, self.info)
        before = self._snapshot()
        self.frames = imported
        self._commit(before)
