import sys
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from ui.main_window import MainWindow


def _resource(relative: str) -> str:
    # When frozen by PyInstaller --onefile, files are extracted to sys._MEIPASS.
    # When running from source, they live next to this file.
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return str(base / relative)


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(_resource("assets/icon.png")))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
