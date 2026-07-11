from PyQt6.QtWidgets import (
    QWidget, QGridLayout, QLabel, QLineEdit, QSizePolicy
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from accuracy.enums import Parameter
from ui.panels.measurement_value_panel import _FIELD_MAP


class MeasurementAccuracyPanel(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
#        self._build_ui()

    def add_to_grid(self, grid: QGridLayout, start_row: int) -> int:

        # --- Create widgets ---
        self._min_1 = self._make_display()
        self._max_1 = self._make_display()
        self._min_2 = self._make_display()
        self._max_2 = self._make_display()

        self._param_label_1 = QLabel("")
        self._param_label_2 = QLabel("")

        bold = QFont()
        bold.setBold(True)
        self._param_label_1.setFont(bold)
        self._param_label_2.setFont(bold)

        self._unit_min_1 = QLabel("")
        self._unit_max_1 = QLabel("")
        self._unit_min_2 = QLabel("")
        self._unit_max_2 = QLabel("")

        lbl_min_1 = QLabel("MIN")
        lbl_max_1 = QLabel("MAX")
        lbl_min_2 = QLabel("MIN")
        lbl_max_2 = QLabel("MAX")

        for lbl in (lbl_min_1, lbl_max_1, lbl_min_2, lbl_max_2):
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # --- Left column (parameter 1) ---
        grid.addWidget(self._param_label_1, start_row + 1, 1, 1, 1)
        grid.addWidget(lbl_min_1,           start_row + 0, 1)
        grid.addWidget(self._min_1,         start_row + 0, 2)
        grid.addWidget(self._unit_min_1,    start_row + 0, 3)
        grid.addWidget(lbl_max_1,           start_row + 2, 1)
        grid.addWidget(self._max_1,         start_row + 2, 2)
        grid.addWidget(self._unit_max_1,    start_row + 2, 3)

        # --- Right column (parameter 2) ---
        grid.addWidget(self._param_label_2, start_row + 1, 5, 1, 1)
        grid.addWidget(lbl_min_2,           start_row + 0, 5)
        grid.addWidget(self._min_2,         start_row + 0, 6)
        grid.addWidget(self._unit_min_2,    start_row + 0, 7)
        grid.addWidget(lbl_max_2,           start_row + 2, 5)
        grid.addWidget(self._max_2,         start_row + 2, 6)
        grid.addWidget(self._unit_max_2,    start_row + 2, 7)

        # --- Initialize labels for first parameter ---
        self.update_labels(next(iter(Parameter)))

        # --- 3 rows used ---
        return start_row + 3


    def _make_display(self) -> QLineEdit:
        # --- Read-only QLineEdit ---
        # Looks identical to an input field but rejects user edits.
        # Right-aligned text reads more naturally as a numeric readout.
        field = QLineEdit("---")
        field.setReadOnly(True)
        field.setAlignment(Qt.AlignmentFlag.AlignRight)
        field.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        return field

    def update_labels(self, parameter: Parameter) -> None:
        # --- Called when parameter combobox changes ---
        # Relabels parameter names and units from _FIELD_MAP.
        # Does not touch the display values — those are reset to "---".
        field_1, field_2 = _FIELD_MAP[parameter]

        self._param_label_1.setText(f"{field_1.label} =")
        self._param_label_2.setText(f"{field_2.label} =")

        for lbl in (self._unit_min_1, self._unit_max_1):
            lbl.setText(field_1.acc_suffix)

        for lbl in (self._unit_min_2, self._unit_max_2):
            lbl.setText(field_2.acc_suffix)

        # --- Reset display fields when parameter changes ---
        # Avoids showing stale results from a previous calculation.
        for field in (self._min_1, self._max_1, self._min_2, self._max_2):
            field.setText("---")

    def display(self, u_1: list[float], u_2: list[float]) -> None:
        # --- Called by MainWindow when Calculate is pressed ---
        # u_1 and u_2 are the uncertainty values from the calculator.
        # Min/max derived as ± around the measured value.
        self._min_1.setText(self._fmt(-u_1))
        self._max_1.setText(self._fmt(+u_1))
        self._min_2.setText(self._fmt(-u_2))
        self._max_2.setText(self._fmt(+u_2))
#
#        self._min_1.setText(f"{u_1[0]:.6f}")
#        self._max_1.setText(f"{u_1[1]:.6f}")
#        self._min_2.setText(f"{u_2[0]:.6f}")
#        self._max_2.setText(f"{u_2[1]:.6f}")

    def _fmt(self, value: float) -> str:
        return "N/A" if math.isnan(value) else f"{value:.6f}"
#        
    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return lbl
