from PyQt6.QtWidgets import QWidget, QGridLayout, QDoubleSpinBox, QLabel, QComboBox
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
    acc_suffix: str = "%"


_FIELD_MAP: dict[Parameter, tuple[FieldDef, FieldDef]] = {
    Parameter.z_ph:  (FieldDef("Z",  "ohm", 1e-5,      99.9999e6,   "%"),   FieldDef("PH", "deg", -180.0,  180.0,     "deg")),
    Parameter.cs_d:  (FieldDef("Cs", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.cp_d:  (FieldDef("Cp", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.cs_q:  (FieldDef("Cs", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("Q",  "",    0.01,    99999.9,   "%")),
    Parameter.cp_q:  (FieldDef("Cp", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("Q",  "",    0.01,    99999.9,   "%")),
    Parameter.cs_rs: (FieldDef("Cs", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("Rs", "ohm", 1e-5,    99.9999e6, "Ω")),
    Parameter.ls_d:  (FieldDef("Ls", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.lp_d:  (FieldDef("Lp", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("D",  "",    1e-6,    9.99999,   "%")),
    Parameter.ls_q:  (FieldDef("Ls", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Q",  "",    0.01,    99999.9,   "%")),
    Parameter.lp_q:  (FieldDef("Lp", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Q",  "",    0.01,    99999.9,   "%")),
    Parameter.ls_rs: (FieldDef("Ls", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Rs", "ohm", 1e-5,    99.9999e6, "Ω")),
    Parameter.cp_rp: (FieldDef("Cp", "F",   1e-17,     999.999e-6,  "%"),   FieldDef("Rp", "ohm", 1e-5,    99.9999e6, "Ω")),
    Parameter.lp_rp: (FieldDef("Lp", "H",   0.001e-9,  99.9999,     "%"),   FieldDef("Rp", "ohm", 1e-5,    99.9999e6, "Ω")),
}

# (display label, multiplier relative to base SI unit)
_PREFIX_OPTIONS: dict[str, list[tuple[str, float]]] = {
    "ohm": [("mΩ", 1e-3), ("Ω",  1.0),  ("kΩ", 1e3),  ("MΩ", 1e6)],
    "F":   [("fF", 1e-15), ("pF", 1e-12), ("nF", 1e-9), ("µF", 1e-6)],
    "H":   [("nH", 1e-9),  ("µH", 1e-6), ("mH", 1e-3), ("H",  1.0)],
}

_DEFAULT_PREFIX_INDEX: dict[str, int] = {
    "ohm": 1,   # Ω
    "F":   1,   # pF
    "H":   1,   # µH
}

# decimal places per (suffix, multiplier) — matches instrument significant figures
_DECIMALS: dict[tuple, int] = {
    ("ohm", 1e-3):  2,   # mΩ  → 0.01 mΩ = 10 µΩ
    ("ohm", 1.0):   5,   # Ω   → 0.00001 Ω = 10 µΩ
    ("ohm", 1e3):   4,   # kΩ  → 0.0001 kΩ = 0.1 Ω
    ("ohm", 1e6):   4,   # MΩ  → 0.0001 MΩ (99.9999 MΩ max)
    ("F",   1e-15): 2,   # fF  → 0.01 fF (range minimum)
    ("F",   1e-12): 5,   # pF  → 0.00001 pF = 0.01 fF
    ("F",   1e-9):  3,   # nF  → 0.001 nF = 1 pF
    ("F",   1e-6):  3,   # µF  → 0.001 µF = 1 nF (999.999 µF max)
    ("H",   1e-9):  3,   # nH  → 0.001 nH (range minimum)
    ("H",   1e-6):  3,   # µH  → 0.001 µH = 1 nH
    ("H",   1e-3):  3,   # mH  → 0.001 mH = 1 µH
    ("H",   1.0):   4,   # H   → 0.0001 H (99.9999 H max)
    ("deg", 1.0):   3,   # degrees → 0.001°
}


class MeasurementValuePanel(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._field_1: FieldDef | None = None
        self._field_2: FieldDef | None = None
        self._prev_mult_1 = 1.0
        self._prev_mult_2 = 1.0

    def add_to_grid(self, grid: QGridLayout, start_row: int) -> int:
        self._spinbox_1 = self._make_spinbox()
        self._spinbox_2 = self._make_spinbox()

        self._label_1 = self._make_label("")
        self._label_2 = self._make_label("")
        self._combo_unit_1 = QComboBox()
        self._combo_unit_2 = QComboBox()

        # col: 0(space) 1(label) 2(spinbox) 3(unit combo)
        grid.addWidget(self._label_1,      start_row, 1)
        grid.addWidget(self._spinbox_1,    start_row, 2)
        grid.addWidget(self._combo_unit_1, start_row, 3)

        # col: 4(space) 5(label) 6(spinbox) 7(unit combo)
        grid.addWidget(self._label_2,      start_row, 5)
        grid.addWidget(self._spinbox_2,    start_row, 6)
        grid.addWidget(self._combo_unit_2, start_row, 7)

        self._combo_unit_1.currentIndexChanged.connect(self._on_unit_1_changed)
        self._combo_unit_2.currentIndexChanged.connect(self._on_unit_2_changed)

        self.update_fields(next(iter(Parameter)))
        return start_row + 1

    def update_fields(self, parameter: Parameter) -> None:
        field_1, field_2 = _FIELD_MAP[parameter]
        self._apply_field(0, field_1, self._spinbox_1, self._combo_unit_1)
        self._apply_field(1, field_2, self._spinbox_2, self._combo_unit_2)

    def _apply_field(self, row: int, field: FieldDef,
                     spinbox: QDoubleSpinBox, combo: QComboBox) -> None:
        label = self._label_1 if row == 0 else self._label_2
        label.setText(f"{field.label} =")

        combo.blockSignals(True)
        combo.clear()

        if field.suffix in _PREFIX_OPTIONS:
            for text, mult in _PREFIX_OPTIONS[field.suffix]:
                combo.addItem(text, userData=mult)
            idx = _DEFAULT_PREFIX_INDEX[field.suffix]
            combo.setCurrentIndex(idx)
            combo.setEnabled(True)
            active_mult = combo.itemData(idx)
        else:
            unit_str = f"({field.suffix})" if field.suffix else ""
            combo.addItem(unit_str, userData=1.0)
            combo.setEnabled(False)
            active_mult = 1.0

        combo.blockSignals(False)

        if row == 0:
            self._field_1 = field
            self._prev_mult_1 = active_mult
        else:
            self._field_2 = field
            self._prev_mult_2 = active_mult

        self._configure_spinbox(spinbox, field, active_mult)

    def _configure_spinbox(self, spinbox: QDoubleSpinBox,
                            field: FieldDef, mult: float) -> None:
        decimals = _DECIMALS.get((field.suffix, mult), 6)
        spinbox.blockSignals(True)
        spinbox.setDecimals(decimals)
        spinbox.setMinimum(field.minimum / mult)
        spinbox.setMaximum(field.maximum / mult)
        spinbox.setValue(field.minimum / mult)
        spinbox.setSingleStep(10 ** -decimals)
        spinbox.setSuffix("")
        spinbox.blockSignals(False)

    def _on_unit_1_changed(self, index: int) -> None:
        if self._field_1 is None:
            return
        new_mult = self._combo_unit_1.itemData(index)
        current_base = self._spinbox_1.value() * self._prev_mult_1
        self._configure_spinbox(self._spinbox_1, self._field_1, new_mult)
        self._spinbox_1.setValue(current_base / new_mult)
        self._prev_mult_1 = new_mult

    def _on_unit_2_changed(self, index: int) -> None:
        if self._field_2 is None:
            return
        new_mult = self._combo_unit_2.itemData(index)
        current_base = self._spinbox_2.value() * self._prev_mult_2
        self._configure_spinbox(self._spinbox_2, self._field_2, new_mult)
        self._spinbox_2.setValue(current_base / new_mult)
        self._prev_mult_2 = new_mult

    def get_values(self) -> dict:
        try:
            v1 = self._spinbox_1.value() * (self._combo_unit_1.currentData() or 1.0)
        except (ValueError, TypeError):
            raise ValueError(
                f"Invalid value for {self._label_1.text()} — must be a number."
            )
        try:
            v2 = self._spinbox_2.value() * (self._combo_unit_2.currentData() or 1.0)
        except (ValueError, TypeError):
            raise ValueError(
                f"Invalid value for {self._label_2.text()} — must be a number."
            )
        return {"value_1": v1, "value_2": v2}

    def _make_spinbox(self) -> QDoubleSpinBox:
        sb = QDoubleSpinBox()
        sb.setDecimals(6)
        sb.setMinimum(0.0)
        sb.setMaximum(1e9)
        return sb

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return lbl
