import sys
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow

# --- What this block does ---
# Every PyQt6 app needs exactly one QApplication instance.
# It manages the event loop the invisible engine that listens
# for mouse clicks, keyboard input, repaints, timers, etc.
# sys.argv is passed so Qt can handle command-line arguments if needed.

def main():
    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()           # Windows are hidden by default — .show() makes it visible

    sys.exit(app.exec())    # app.exec() starts the event loop and blocks here
                            # sys.exit() ensures the exit code propagates to the OS

if __name__ == "__main__":
    main()
