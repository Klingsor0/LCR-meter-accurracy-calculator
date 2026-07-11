from PyQt6.QtWidgets import QMainWindow, QWidget, QGridLayout, QPushButton, QLabel, QFrame, QMessageBox
from accuracy.calculator import AccuracyCalculator

from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt

from ui.panels.settings_panel import SettingsPanel
from ui.panels.measurement_value_panel import MeasurementValuePanel
from ui.panels.measurement_accuracy_panel import MeasurementAccuracyPanel
from ui.panels.expression_panel import ExpressionPanel

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Accuracy Calculator")
        self.setMinimumWidth(700)
        self._build_ui()

    def _build_ui(self):
        container = QWidget()
        self.setCentralWidget(container)

        self.grid = QGridLayout(container)
        self.grid.setSpacing(8)
        self.grid.setContentsMargins(16, 16, 16, 16)

        # --- Column stretch and width policy ---
        # Columns 0 and 4 are white space gaps.
        # Columns 2 and 6 are the spinbox/display columns — they stretch.
        # All other columns are fixed to their content width.
        self.grid.setColumnMinimumWidth(0, 20)
        self.grid.setColumnMinimumWidth(4, 20)
        self.grid.setColumnStretch(2, 1)
        self.grid.setColumnStretch(6, 1)

        # layout    = QVBoxLayout(container)
        # layout.setSpacing(16)

        self.settings         = SettingsPanel()
        self.measurement      = MeasurementValuePanel()
        self.accuracy         = MeasurementAccuracyPanel()
        self.expression_panel = ExpressionPanel()

# --- Wire parameter selection → dynamic relabeling ---
# currentIndexChanged fires every time the user picks a new parameter.
# currentData() returns the typed Parameter enum member.
        # --- add_to_grid must come before signal wiring ---
        row = 0
        row = self._add_separator(row, "Settings")
        row = self.settings.add_to_grid(self.grid, row)      # ← creates _combo_parameter

        self.settings.parameter_combo.currentIndexChanged.connect(
                    lambda: self.measurement.update_fields(
                    self.settings.parameter_combo.currentData()
            )
        )

        self.settings.parameter_combo.currentIndexChanged.connect(
                    lambda: self.accuracy.update_labels(
                    self.settings.parameter_combo.currentData()
            )
        )

        # --- Add sections to master grid in order ---
        # Each add_to_grid() call returns the next available row.
        # Separators are inserted between sections by MainWindow.
        row = self._add_separator(row, "Measurement Value")
        row = self.measurement.add_to_grid(self.grid, row)

        row = self._add_separator(row, "Measurement Accuracy")
        row = self.accuracy.add_to_grid(self.grid, row)

        # --- Expression rows: two full-width read-only fields, no heading ---
        # Placed directly below accuracy panel; show the substituted formula
        # for each uncertainty after Calculate is pressed.
        row = self.expression_panel.add_to_grid(self.grid, row)

        # --- Calculate button spans all 8 columns ---
        self.btn_calculate = QPushButton("Calculate")
        self.btn_calculate.clicked.connect(self._on_calculate)
        self.grid.addWidget(self.btn_calculate, row, 0, 1, 8)
        row += 1

        # --- Push everything up when window is resized ---
        self.grid.setRowStretch(row, 1)


    def _add_separator(self, row: int, title: str) -> int:
        # --- What this method does ---
        # Inserts a titled horizontal separator into the master grid.
        # Returns the next available row after the separator.
        # Owned by MainWindow since separators are a layout concern,
        # not a panel concern.

        # --- Small bold title label ---
        lbl = QLabel(title)
        font = QFont()
        font.setBold(True)
        lbl.setFont(font)
        self.grid.addWidget(lbl, row, 0, 1, 8)
        row += 1

        # --- Horizontal line via QFrame ---
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        self.grid.addWidget(line, row, 0, 1, 8)
        row += 1

        return row 
    def _on_parameter_changed(self, parameter) -> None:
        # --- Single slot updates both panels at once ---
        # Keeps the wiring in one place instead of two separate connects.
        self.measurement.update_fields(parameter)
        self.accuracy.update_labels(parameter)  

    def _on_calculate(self) -> None:
        try:
            values = {
                **self.settings.get_values(),
                **self.measurement.get_values(),
            }
            # --- Wire to calculator once it is ready ---
            calc = AccuracyCalculator.from_panel(values)
            self.accuracy.display(calc.u_1, calc.u_2)

            from accuracy.expression_printer import ExpressionPrinter
            printer = ExpressionPrinter(calc)
            self.expression_panel.display(printer.format_row1(), printer.format_row2())

        except ValueError as e:
            # empty strings, empty fields, invalid input
            QMessageBox.warning(self, "Input Error", str(e))

        except KeyError as e:
            # missing table entry for a valid enum combination
            QMessageBox.warning(self, "Undefined Combination",
                f"No data available for the selected combination:\n{e}")

        except ZeroDivisionError:
            # formula divided by zero — impedance or oscillator level too small
            QMessageBox.warning(self, "Calculation Error",
            "Division by zero — check impedance and oscillator level values.")

        except Exception as e:
            # unexpected — should not happen, but never let it reach the user silently
            QMessageBox.critical(self, "Unexpected Error",
                f"An unexpected error occurred:\n{type(e).__name__}: {e}")

    def _debug_values(self):
        values = {
                **self.settings.get_values(),
                **self.measurement.get_values(),
                }
        for key, val in values.items():
            print(f"  {key:<25} {val}")

