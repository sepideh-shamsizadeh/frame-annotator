# Perception Studio

A modular, extensible platform for computer vision,
visual perception, and robotics research.

Perception Studio aims to provide practical tools for developing,
visualizing, and evaluating perception algorithms, with an emphasis
on usability, computational efficiency, modularity, and reproducibility.

## Development Roadmap

- [x] Manual image and video annotation
- [ ] Intelligent annotation and automatic propagation
- [ ] Image processing and preprocessing
- [ ] Feature extraction and matching
- [ ] Object detection and segmentation
- [ ] Object and keypoint tracking
- [ ] Camera calibration and geometric vision
- [ ] Evaluation and benchmarking
- [ ] 3D reconstruction
- [ ] Sensor fusion and robotics integration

## Current Module: Annotation Studio

A lightweight, CPU-only desktop application for manual image
and video annotation.

### Features

- Image and video loading
- Frame-by-frame navigation
- Labeled keypoint annotation
- Bounding box annotation
- Original-resolution pixel coordinates
- Annotation editing and deletion
- Copy annotations between frames
- Automatic saving
- JSON import and export
- Zoom, pan, and overlay visualization
- Undo and redo
- Keyboard shortcuts

## Installation

Requires Python 3.11 or newer. Designed for macOS ARM64
and other desktop systems with Qt support.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
frame-annotator
```

Optionally, pass a media path:

```sh
frame-annotator /path/to/clip.mov
```

No GPU, Docker, or cloud service is required.

Supported video codecs depend on the installed OpenCV version.

## Annotation Workflow

1. Open an image or video via **File → Open media**.
2. Select **Point** or **Box** to create an annotation.
3. Enter an annotation label.
4. Use **Select** to move, resize, or edit annotations.
5. Navigate through video frames using the timeline,
   frame-number field, or keyboard.
6. Copy annotations from the previous frame when needed.
7. Import or export annotations in JSON format.

Supported media formats include PNG, JPEG, BMP, TIFF,
MP4, MOV, and AVI, subject to codec support.

Annotations are automatically saved beside the media as:

`<media filename>.annotations.json`

The canvas supports zooming, panning, aspect-ratio-preserving
display, and annotation overlay visibility controls.

## Keyboard Shortcuts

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
| Ctrl/Cmd++ | Zoom in |
| Ctrl/Cmd+- | Zoom out |
| Ctrl/Cmd+0 | Fit to window |

Typing in label and numeric fields takes priority over
annotation shortcuts. Ctrl/Cmd+S still saves while editing.

## Testing

```sh
python -m pytest -q
```

Tests create temporary synthetic images and AVI files.
Qt GUI tests use the offscreen platform and require
no display server.

## Documentation

- [Architecture](docs/architecture.md)
- [Annotation Format](docs/annotation-format.md)

## Project Goals

- Explore classical and modern computer vision algorithms.
- Develop reusable perception components.
- Evaluate algorithms through reproducible benchmarks.
- Provide accessible tools for researchers and engineers.
- Support real-world computer vision and robotics applications.

## Project Status

Perception Studio is under active development.
Annotation Studio is currently the first functional module.
Additional modules will be introduced incrementally.

## License

Licensed under the [MIT License](LICENSE).
