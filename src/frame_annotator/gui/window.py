"""Main desktop window and user-facing annotation workflows."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QMessageBox, QPushButton, QSlider, QSpinBox, QSplitter,
                               QToolBar, QVBoxLayout, QWidget)

from ..exporters import export_json, import_json
from ..media import MediaError, MediaReader
from ..models import Annotation, BoundingBox, Point
from ..state import ProjectState
from .canvas import AnnotationCanvas


class AnnotationDialog(QDialog):
    """Edit a label and original-resolution pixel coordinates."""

    def __init__(self, annotation: Annotation, width: int, height: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit annotation")
        layout = QFormLayout(self)
        self.label = QLineEdit(annotation.label)
        layout.addRow("Label", self.label)
        self.coordinates: dict[str, QDoubleSpinBox] = {}
        names = ("x", "y") if isinstance(annotation, Point) else ("x_min", "y_min", "x_max", "y_max")
        for name in names:
            field = QDoubleSpinBox()
            field.setDecimals(2)
            field.setRange(0, width if name.startswith("x") else height)
            field.setValue(getattr(annotation, name))
            layout.addRow(name, field)
            self.coordinates[name] = field
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def result_annotation(self, original: Annotation) -> Annotation:
        return replace(original, label=self.label.text().strip(),
                       **{name: field.value() for name, field in self.coordinates.items()})


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Frame Annotator")
        self.resize(1200, 800)
        self.reader: MediaReader | None = None
        self.state: ProjectState | None = None
        self.canvas = AnnotationCanvas()
        self.canvas.created.connect(self._create_annotation)
        self.canvas.changed.connect(self._change_annotation)
        self.canvas.selected.connect(self._selection_changed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._next_playback_frame)
        self._build_ui()
        self._build_actions()
        QApplication.instance().installEventFilter(self)

    def _build_ui(self) -> None:
        splitter = QSplitter()
        splitter.addWidget(self.canvas)
        sidebar = QWidget()
        side = QVBoxLayout(sidebar)
        side.addWidget(QLabel("Default label"))
        self.label_input = QLineEdit("object")
        side.addWidget(self.label_input)
        self.overlay_toggle = QCheckBox("Show overlays")
        self.overlay_toggle.setChecked(True)
        self.overlay_toggle.toggled.connect(self._toggle_overlays)
        side.addWidget(self.overlay_toggle)
        side.addWidget(QLabel("Current frame annotations"))
        self.annotation_list = QListWidget()
        self.annotation_list.currentItemChanged.connect(self._list_selection_changed)
        self.annotation_list.itemDoubleClicked.connect(lambda _: self._edit_selected())
        side.addWidget(self.annotation_list)
        edit_button = QPushButton("Edit selected")
        edit_button.clicked.connect(self._edit_selected)
        side.addWidget(edit_button)
        delete_button = QPushButton("Delete selected")
        delete_button.clicked.connect(self._delete_selected)
        side.addWidget(delete_button)
        copy_button = QPushButton("Copy from previous frame")
        copy_button.clicked.connect(self._copy_previous)
        side.addWidget(copy_button)
        clear_button = QPushButton("Clear current frame…")
        clear_button.clicked.connect(self._clear_frame)
        side.addWidget(clear_button)
        splitter.addWidget(sidebar)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)

        timeline = QWidget()
        row = QHBoxLayout(timeline)
        self.previous_button = QPushButton("◀")
        self.previous_button.clicked.connect(lambda: self._step(-1))
        row.addWidget(self.previous_button)
        self.play_button = QPushButton("Play")
        self.play_button.clicked.connect(self._play_pause)
        row.addWidget(self.play_button)
        self.next_button = QPushButton("▶")
        self.next_button.clicked.connect(lambda: self._step(1))
        row.addWidget(self.next_button)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(self._show_frame)
        row.addWidget(self.slider, 1)
        self.frame_spin = QSpinBox()
        self.frame_spin.setRange(0, 0)
        self.frame_spin.valueChanged.connect(self._show_frame)
        row.addWidget(self.frame_spin)
        self.frame_label = QLabel("Frame 0 / 0 · —")
        row.addWidget(self.frame_label)
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.addWidget(splitter, 1)
        layout.addWidget(timeline)
        self.setCentralWidget(outer)
        self.statusBar().showMessage("Open media to begin")

    def _action(self, label: str, callback, shortcut: str | None = None, menu=None) -> QAction:
        action = QAction(label, self)
        action.triggered.connect(lambda _checked=False: callback())
        if menu:
            menu.addAction(action)
        self.addAction(action)
        return action

    def _build_actions(self) -> None:
        file_menu = self.menuBar().addMenu("File")
        self._action("Open media…", self._open_media, "Ctrl+O", file_menu)
        self._action("Import JSON…", self._import_json, None, file_menu)
        self._action("Export JSON…", self._export_json, None, file_menu)
        self._action("Save", self._save, "Ctrl+S", file_menu)
        edit_menu = self.menuBar().addMenu("Edit")
        self._action("Undo", self._undo, "Ctrl+Z", edit_menu)
        self._action("Redo", self._redo, "Ctrl+Shift+Z", edit_menu)
        self._action("Delete selected", self._delete_selected, "Delete", edit_menu)
        view_menu = self.menuBar().addMenu("View")
        self._action("Zoom in", lambda: self.canvas.zoom_by(1.25), "Ctrl++", view_menu)
        self._action("Zoom out", lambda: self.canvas.zoom_by(0.8), "Ctrl+-", view_menu)
        self._action("Fit to window", self.canvas.fit, "Ctrl+0", view_menu)
        navigate = self.menuBar().addMenu("Navigate")
        self._action("Previous frame", lambda: self._step(-1), "Left", navigate)
        self._action("Next frame", lambda: self._step(1), "Right", navigate)
        self._action("Play / pause", self._play_pause, "Space", navigate)
        toolbar = QToolBar("Tools", self)
        self.addToolBar(toolbar)
        for name, shortcut in (("Select", None), ("Point", "P"), ("Box", "B"), ("Pan", None)):
            action = self._action(name, lambda mode=name.lower(): self._set_mode(mode), shortcut)
            toolbar.addAction(action)
        toolbar.addSeparator()
        for name, factor in (("Zoom +", 1.25), ("Zoom −", 0.8)):
            toolbar.addAction(self._action(name, lambda amount=factor: self.canvas.zoom_by(amount)))
        toolbar.addAction(self._action("Fit", self.canvas.fit))

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt API
        if event.type() != QEvent.Type.KeyPress or QApplication.activeModalWidget():
            return False
        if QApplication.activeWindow() is not self:
            return False
        modifiers = event.modifiers()
        command = bool(modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier))
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        if modifiers & Qt.KeyboardModifier.AltModifier:
            return False
        key = event.key()
        focused = QApplication.focusWidget()
        if isinstance(focused, (QLineEdit, QAbstractSpinBox)) and not (command and key == Qt.Key.Key_S):
            return False
        callback = None
        if command:
            callback = {
                (Qt.Key.Key_O, False): self._open_media,
                (Qt.Key.Key_S, False): self._save,
                (Qt.Key.Key_Z, False): self._undo,
                (Qt.Key.Key_Z, True): self._redo,
                (Qt.Key.Key_0, False): self.canvas.fit,
                (Qt.Key.Key_Plus, True): lambda: self.canvas.zoom_by(1.25),
                (Qt.Key.Key_Equal, False): lambda: self.canvas.zoom_by(1.25),
                (Qt.Key.Key_Minus, False): lambda: self.canvas.zoom_by(0.8),
            }.get((key, shift))
        elif not shift:
            callback = {
                Qt.Key.Key_Left: lambda: self._step(-1),
                Qt.Key.Key_Right: lambda: self._step(1),
                Qt.Key.Key_Space: self._play_pause,
                Qt.Key.Key_P: lambda: self._set_mode("point"),
                Qt.Key.Key_B: lambda: self._set_mode("box"),
                Qt.Key.Key_Delete: self._delete_selected,
                Qt.Key.Key_Backspace: self._delete_selected,
            }.get(key)
        if callback:
            callback()
            return True
        return False

    def _set_mode(self, mode: str) -> None:
        self.canvas.mode = mode
        self.statusBar().showMessage(f"{mode.title()} mode")

    def _open_media(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open media", "", "Media (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.mp4 *.mov *.avi)")
        if path:
            self.open_media(path)

    def open_media(self, path: str | Path) -> None:
        """Open media and its automatically saved sibling project, if present."""
        candidate: MediaReader | None = None
        try:
            candidate = MediaReader(path)
            project = ProjectState(candidate.info, str(candidate.path) + ".annotations.json")
            first = candidate.frame(0)
        except (MediaError, ValueError, OSError) as exc:
            if candidate:
                candidate.close()
            QMessageBox.warning(self, "Cannot open media", str(exc))
            return
        self.timer.stop()
        self.play_button.setText("Play")
        if self.reader:
            self.reader.close()
        self.reader, self.state = candidate, project
        self.canvas.fit()
        self.canvas.selected_id = None
        self.canvas.set_frame(first)
        self.slider.blockSignals(True)
        self.frame_spin.blockSignals(True)
        self.slider.setRange(0, candidate.info.frame_count - 1)
        self.frame_spin.setRange(0, candidate.info.frame_count - 1)
        self.slider.setValue(0)
        self.frame_spin.setValue(0)
        self.slider.blockSignals(False)
        self.frame_spin.blockSignals(False)
        self._refresh()
        self.setWindowTitle(f"Frame Annotator — {candidate.path.name}")

    def _show_frame(self, index: int) -> None:
        if not self.reader or not self.state or index == self.state.index:
            return
        try:
            frame = self.reader.frame(index)
        except MediaError as exc:
            self.timer.stop()
            QMessageBox.warning(self, "Frame error", str(exc))
            self._refresh()
            return
        self.state.set_index(index)
        self.canvas.selected_id = None
        self.canvas.set_frame(frame)
        self._refresh()

    def _step(self, amount: int) -> None:
        if self.state:
            self._show_frame(max(0, min(self.state.info.frame_count - 1, self.state.index + amount)))

    def _next_playback_frame(self) -> None:
        if not self.state or self.state.index == self.state.info.frame_count - 1:
            self._play_pause()
        else:
            self._step(1)

    def _play_pause(self) -> None:
        if not self.reader or self.reader.info.type != "video":
            return
        if self.timer.isActive():
            self.timer.stop()
            self.play_button.setText("Play")
        else:
            self.timer.start(max(1, round(1000 / self.reader.info.fps)))
            self.play_button.setText("Pause")

    def _refresh(self) -> None:
        if not self.reader or not self.state:
            return
        self.canvas.annotations = self.state.annotations()
        self.canvas.update()
        self.annotation_list.blockSignals(True)
        self.annotation_list.clear()
        for item in self.canvas.annotations:
            description = (f"({item.x:.1f}, {item.y:.1f})" if isinstance(item, Point) else
                           f"({item.x_min:.1f}, {item.y_min:.1f})–({item.x_max:.1f}, {item.y_max:.1f})")
            row = QListWidgetItem(f"{item.type}: {item.label} {description}")
            row.setData(Qt.ItemDataRole.UserRole, item.id)
            self.annotation_list.addItem(row)
            if item.id == self.canvas.selected_id:
                self.annotation_list.setCurrentItem(row)
        self.annotation_list.blockSignals(False)
        index = self.state.index
        self.slider.blockSignals(True)
        self.frame_spin.blockSignals(True)
        self.slider.setValue(index)
        self.frame_spin.setValue(index)
        self.slider.blockSignals(False)
        self.frame_spin.blockSignals(False)
        timestamp = self.reader.timestamp(index)
        self.frame_label.setText(f"Frame {index} of {self.state.info.frame_count} · " +
                                 (f"{timestamp:.3f} s" if timestamp is not None else "image"))
        self.statusBar().showMessage(f"{self.state.info.width} × {self.state.info.height} original pixels")

    def _selection_changed(self, annotation_id: str | None) -> None:
        self.canvas.selected_id = annotation_id
        self._refresh()

    def _list_selection_changed(self, current, previous) -> None:
        self.canvas.selected_id = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.canvas.update()

    def _toggle_overlays(self, checked: bool) -> None:
        self.canvas.show_overlays = checked
        self.canvas.update()

    def _create_annotation(self, data: tuple) -> None:
        if not self.state:
            return
        label, ok = QInputDialog.getText(self, "Annotation label", "Label", text=self.label_input.text())
        if not ok:
            return
        try:
            annotation = Point.create(label, *data[1:]) if data[0] == "point" else BoundingBox.create(label, *data[1:])
            self.state.add(annotation)
            self.canvas.selected_id = annotation.id
            self._refresh()
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Annotation error", str(exc))

    def _change_annotation(self, annotation: Annotation) -> None:
        if self.state:
            try:
                self.state.update(annotation)
                self._refresh()
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Annotation error", str(exc))

    def _selected_annotation(self) -> Annotation | None:
        if not self.state:
            return None
        return next((item for item in self.state.annotations() if item.id == self.canvas.selected_id), None)

    def _edit_selected(self) -> None:
        item = self._selected_annotation()
        if not item or not self.state:
            return
        dialog = AnnotationDialog(item, self.state.info.width, self.state.info.height, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.state.update(dialog.result_annotation(item))
                self._refresh()
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Annotation error", str(exc))

    def _delete_selected(self) -> None:
        if self.state and self.canvas.selected_id:
            try:
                self.state.delete(self.canvas.selected_id)
                self.canvas.selected_id = None
                self._refresh()
            except (KeyError, OSError) as exc:
                QMessageBox.warning(self, "Annotation error", str(exc))

    def _copy_previous(self) -> None:
        if self.state:
            try:
                self.state.copy_previous()
                self._refresh()
            except OSError as exc:
                QMessageBox.warning(self, "Save error", str(exc))

    def _clear_frame(self) -> None:
        if self.state and self.state.annotations() and QMessageBox.question(
                self, "Clear frame", "Delete all annotations on this frame?") == QMessageBox.StandardButton.Yes:
            try:
                self.state.clear()
                self.canvas.selected_id = None
                self._refresh()
            except OSError as exc:
                QMessageBox.warning(self, "Save error", str(exc))

    def _undo(self) -> None:
        if self.state:
            try:
                self.state.undo()
                self.canvas.selected_id = None
                self._refresh()
            except OSError as exc:
                QMessageBox.warning(self, "Save error", str(exc))

    def _redo(self) -> None:
        if self.state:
            try:
                self.state.redo()
                self.canvas.selected_id = None
                self._refresh()
            except OSError as exc:
                QMessageBox.warning(self, "Save error", str(exc))

    def _save(self) -> None:
        if self.state:
            try:
                self.state.save()
                self.statusBar().showMessage(f"Saved {self.state.save_path}")
            except OSError as exc:
                QMessageBox.warning(self, "Save error", str(exc))

    def _import_json(self) -> None:
        if not self.state:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import JSON", "", "JSON (*.json)")
        if path:
            try:
                import_json(self.state, path)
                self._refresh()
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Import error", str(exc))

    def _export_json(self) -> None:
        if not self.state:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", "annotations.json", "JSON (*.json)")
        if path:
            try:
                export_json(self.state, path)
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Export error", str(exc))

    def closeEvent(self, event) -> None:  # noqa: N802
        self.timer.stop()
        QApplication.instance().removeEventFilter(self)
        if self.reader:
            self.reader.close()
        super().closeEvent(event)
