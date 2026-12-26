# Frame Annotator

A lightweight, CPU-only desktop application for manual image and video annotation. Mark labeled keypoints and bounding boxes in original-resolution pixel coordinates, one frame at a time. Requires Python 3.11 or newer; designed for macOS ARM64 and other desktop systems with Qt support.

## Install and launch

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
frame-annotator
```

You can optionally pass a media path: `frame-annotator /path/to/clip.mov`. No GPU, Docker, or cloud service is required. OpenCV's installed codecs determine which MP4/MOV/AVI files can be decoded.

## Workflow

1. Choose **File → Open media** to load a PNG, JPEG, BMP, TIFF, MP4, MOV or AVI. Corrupt or unsupported media displays an error without replacing the open project.
2. Choose **Point** or **Box** from the toolbar. Click to create a point or drag to create a box; enter a label in the prompt. The sidebar's **Default label** pre-fills that prompt.
3. Choose **Select** to click an annotation. Drag a point or box to move it, or drag a box edge/corner to resize. Double-click a sidebar row, or use **Edit selected**, to edit its label and pixel coordinates. **Delete selected** removes it.
4. Navigate with the timeline slider, frame-number spin box, arrow buttons or keyboard. **Play** advances at the video's reported FPS. **Copy from previous frame** duplicates annotations with new IDs. **Clear current frame** asks for confirmation.
5. Every change saves automatically beside the media as `<media filename>.annotations.json`. Reopening that media loads the saved annotations. Use **File → Import JSON** or **Export JSON** to exchange a project with matching media metadata.

The canvas fits media to its window initially while preserving aspect ratio. Scroll to zoom, middle-drag or select **Pan** to move the viewport, and use **Fit** to reset. **Show overlays** hides annotation drawings without deleting data.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| Left / Right | Previous / next frame |
| Space | Play / pause |
| P / B | Point / box mode |
| Delete | Delete selected annotation |
| Ctrl/Cmd+Z | Undo |
| Ctrl/Cmd+Shift+Z | Redo |
| Ctrl/Cmd+S | Save |
| Ctrl/Cmd+O | Open media |
| Ctrl/Cmd++ / Ctrl/Cmd+- / Ctrl/Cmd+0 | Zoom in / out / fit |

Typing in label and numeric fields takes priority over annotation shortcuts. Ctrl/Cmd+S still saves while editing.

## Tests

```sh
python -m pytest -q
```

Tests create temporary synthetic images and AVI files. Qt GUI tests use its offscreen platform and need no display server.

See [architecture](docs/architecture.md) and [annotation format](docs/annotation-format.md) for extension points and JSON details. Licensed under [MIT](LICENSE).
