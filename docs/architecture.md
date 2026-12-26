# Architecture

Frame Annotator is a small `src/` Python package with a Qt presentation layer and independent data modules.

| Module | Responsibility |
| --- | --- |
| `media.py` | Decode images and seek video frames via OpenCV; report original resolution, FPS and frame count. |
| `models.py` | Immutable point/box records, unique IDs and media metadata; coordinate validation. |
| `geometry.py` | Invertible original-pixel ↔ viewport transform for fitting, zooming and panning. |
| `storage.py` | Schema-versioned JSON encoding/validation and atomic file replacement. |
| `state.py` | Per-frame annotations, undo/redo snapshots, copy-previous and autosave. |
| `exporters.py` | Public JSON import/export functions. |
| `gui/canvas.py` | Draw media and overlays; emit interaction events with original-pixel coordinates. |
| `gui/window.py` | Qt controls, file dialogs, navigation, playback and keyboard commands. |

## Data flow

`MediaReader.frame(index)` returns BGR pixels. The window changes the stored frame index only after decoding that requested frame successfully. The canvas converts it to a copied RGB `QImage`, preventing lifetime issues with NumPy memory. The same `ViewTransform` maps image coordinates into painting coordinates and maps mouse coordinates back into original pixels. The canvas emits proposed annotation objects; `ProjectState` validates, persists and records them in undo history before the UI refreshes.

Video frames are requested by zero-based index. OpenCV seek is checked against its reported position; an inconsistent seek retries by decoding from frame zero. Some codecs may not report accurate frame counts or support random access efficiently. A decode error leaves the last successfully displayed frame selected.

State snapshots copy small annotation lists, not image pixels. Media remains on disk and only the current frame is decoded, keeping memory usage modest. Each mutation writes a temporary JSON file in the destination directory, fsyncs it and atomically replaces the previous save. The prior file remains intact if replacement fails.

## Extension points

Add new annotation types in `models.py`, validation and schema handling in `storage.py`, and drawing/interaction handling in `gui/canvas.py`. Keep exporter-specific formats in `exporters.py` without coupling them to Qt. Tests use synthetic media and direct model/state assertions, plus focused offscreen GUI tests.
