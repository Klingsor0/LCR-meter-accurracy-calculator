from PyQt6.QtWidgets import QWidget, QGridLayout, QDoubleSpinBox, QLabel
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt
from accuracy.enums import Parameter
from dataclasses import dataclass

@dataclass
class FieldDef:
    label:      str
    suffix:     str
    minimum:    float
    maximum:    float
    acc_suffix: str = "%"    # ← new: accuracy display unit, defaults to %


_FIELD_MAP: dict[Parameter, tuple[FieldDef, FieldDef]] = {
    Parameter.z_ph:  (FieldDef("Z",  "ohm", 1e-5,      99.9999e6,   "%"),   FieldDef("PH", "deg", -180.0,  180.0,     "deg")),
    Parameter.cs_d:  (FieldDef("Cs", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.cp_d:  (FieldDef("Cp", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.cs_rs: (FieldDef("Cs", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("Rs", "ohm", 1e-5,    99.9999e6, "%")),
    Parameter.ls_d:  (FieldDef("Ls", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.lp_d:  (FieldDef("Lp", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.ls_q:  (FieldDef("Ls", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Q",  "",    0.01,    99999.9,   "%")),
    Parameter.lp_q:  (FieldDef("Lp", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Q",  "",    0.01,    99999.9,   "%")),
    Parameter.ls_rs: (FieldDef("Ls", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Rs", "ohm", 1e-5,    99.9999e6, "%")),
}


class MeasurementValuePanel(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        #self._build_ui()

    def add_to_grid(self, grid: QGridLayout, start_row: int) -> int:
        # --- Store grid reference for _apply_field ---
        # _apply_field relabels widgets but does not need to know
        # the grid — it only touches the already-created label/unit
        # widgets directly. No change needed there.

        # --- Create widgets ---
        # Previously done in _build_ui, now done here on first placement.
        self._spinbox_1 = self._make_spinbox()
        self._spinbox_2 = self._make_spinbox()

        self._label_1 = self._make_label("")
        self._label_2 = self._make_label("")
        self._unit_1  = QLabel("")
        self._unit_2  = QLabel("")

        # --- Place into shared grid at start_row ---
        # col:  0(space)  1(label)        2(spinbox)       3(unit)
        grid.addWidget(self._label_1,   start_row, 1)
        grid.addWidget(self._spinbox_1, start_row, 2)
        grid.addWidget(self._unit_1,    start_row, 3)

        # col:  4(space)  5(label)        6(spinbox)       7(unit)
        grid.addWidget(self._label_2,   start_row, 5)
        grid.addWidget(self._spinbox_2, start_row, 6)
        grid.addWidget(self._unit_2,    start_row, 7)

        # --- Initialize labels for the first parameter ---
        self.update_fields(next(iter(Parameter)))

        # --- One row used ---
        return start_row + 1    

    def _make_spinbox(self) -> QDoubleSpinBox:
            # --- Shared spinbox factory ---
            # Decimals and initial range are provisional.
            sb = QDoubleSpinBox()
            sb.setDecimals(12)
            sb.setMinimum(0.0)
            sb.setMaximum(1e9)
            return sb

    def update_fields(self, parameter: Parameter) -> None:
        # --- Called whenever the parameter combobox changes ---
        # Relabels both rows and reconfigures spinbox constraints.
        # No widgets are created or destroyed — just reconfigured.
        field_1, field_2 = _FIELD_MAP[parameter]

        self._apply_field(0, field_1, self._spinbox_1)
        self._apply_field(1, field_2, self._spinbox_2)

    def _apply_field(self, row: int, field: FieldDef, spinbox: QDoubleSpinBox) -> None:
        # --- Select the right label and unit widget by row index ---
        label_widget = self._label_1 if row == 0 else self._label_2
        unit_widget  = self._unit_1  if row == 0 else self._unit_2

        unit_str = f"({field.suffix})" if field.suffix else ""
        label_widget.setText(f"{field.label} =")
        unit_widget.setText(unit_str)

        spinbox.blockSignals(True)
        spinbox.setMinimum(field.minimum)
        spinbox.setMaximum(field.maximum)
        spinbox.setValue(field.minimum)
        spinbox.setSuffix("")       # unit now shown in the separate unit label
        spinbox.blockSignals(False)

    def get_values(self) -> dict:
        # --- Returns the two measured values as a flat dict ---
        # Keys match what AccuracyCalculator.from_panel() expects.
        try:
            v1 = float(self._spinbox_1.text())
        except ValueError:
            raise ValueError(
                f"Invalid value for {self._label_1.text()} — must be a number."
        )
        try:
            v2 = float(self._spinbox_2.text())
        except ValueError:
            raise ValueError(
                f"Invalid value for {self._label_2.text()} — must be a number."
            )
        return {"value_1": v1, "value_2": v2}

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return lbl
