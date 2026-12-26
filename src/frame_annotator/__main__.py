"""Launch the Qt desktop application."""

import sys

from PySide6.QtWidgets import QApplication

from .gui.window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    if len(sys.argv) > 1:
        window.open_media(sys.argv[1])
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
