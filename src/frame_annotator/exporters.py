"""Portable JSON import and export entry points."""

from pathlib import Path

from .state import ProjectState
from .storage import save_project


def export_json(state: ProjectState, path: str | Path) -> None:
    save_project(path, state.info, state.frames)


def import_json(state: ProjectState, path: str | Path) -> None:
    state.import_json(path)
