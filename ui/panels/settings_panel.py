from PyQt6.QtWidgets import QWidget, QGridLayout, QLabel, QComboBox, QDoubleSpinBox
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from ui.panels.enum_settings_panel import EnumSettingsPanel
from ui.panels.numeric_settings_panel import NumericSettingsPanel, NumericField
from accuracy.enums import (
    Model, Parameter, CableLength, IntegrationTime,
    OscillatorLevel, TemperatureRange)                      # remove once these become floats
#)

# c++ notation in classes names is used for dont breaking up with pyqt notation
# --- What this block does ---
# SettingsPanel is a container — it owns the QGridLayout
# and instantiates every sub-panel at its correct (row, col).
# It exposes a single get_values() that merges all sub-panel dicts,
# so the rest of the app only talks to this one object.

class SettingsPanel(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
    # --- Widget references initialized to None ---
        # add_to_grid() will populate them when called.
        # This ensures the property exists immediately after instantiation.
        self._combo_model      = None
        self._combo_parameter  = None
        self._combo_cable      = None
        self._combo_int_time   = None
        self._spin_frequency   = None
        self._combo_freq_unit  = None
        self._spin_osc         = None
        self._spin_temp        = None
        self._prev_freq_mult   = 1.0   # tracks the active multiplier for unit conversion

    def add_to_grid(self, grid: QGridLayout, start_row: int) -> int:
        # --- Create all sub-panel widgets ---
        # Previously instantiated in _build_ui as full panel objects.
        # Now we create the widgets directly since there is no sub-layout.

        # --- Comboboxes ---
        self._combo_model      = self._build_combobox(Model)
        self._combo_parameter  = self._build_combobox(Parameter)
        self._combo_cable      = self._build_combobox(CableLength)
        self._combo_int_time   = self._build_combobox(IntegrationTime)

        # --- Labels for combobox rows ---
        lbl_model     = self._make_label("MODEL =")
        lbl_parameter = self._make_label("PARAMETER =")
        lbl_cable     = self._make_label("CABLE LENGTH =")
        lbl_int_time  = self._make_label("INTEGRATION TIME =")

        # --- Spinboxes ---
        # Initialized in MHz; unit combo defaults to MHz below.
        self._spin_frequency = self._make_spinbox(
            minimum=0.075, maximum=30.0, step=0.0001,
            default=25.2
        )
        self._spin_frequency.setDecimals(4)
        self._spin_osc = self._make_spinbox(
            minimum=5e-3, maximum=2, step=1e-3,
            default=1.0, suffix="Vrms"
        )
        self._spin_temp = self._make_spinbox(
            minimum=0.0, maximum=55.0, step=1.0,
            default=23.0, suffix="°C"
        )

        # --- Labels for spinbox rows ---
        lbl_frequency = self._make_label("FREQUENCY =")
        lbl_osc       = self._make_label("OSCILLATOR LEVEL =")
        lbl_temp      = self._make_label("TEMPERATURE =")

        # --- Unit labels for spinbox rows ---
        unit_osc  = QLabel("")
        unit_temp = QLabel("")

        # --- Frequency unit combo (Hz / kHz / MHz — GHz exceeds instrument range) ---
        self._combo_freq_unit = QComboBox()
        self._combo_freq_unit.addItem("Hz",  userData=1.0)
        self._combo_freq_unit.addItem("kHz", userData=1e3)
        self._combo_freq_unit.addItem("MHz", userData=1e6)
        self._combo_freq_unit.blockSignals(True)
        self._combo_freq_unit.setCurrentIndex(2)   # default MHz
        self._combo_freq_unit.blockSignals(False)
        self._prev_freq_mult = 1e6
        self._combo_freq_unit.currentIndexChanged.connect(self._on_freq_unit_changed)

        # --- Row 0: Model alone on left side ---
        # col: 0(space) 1(label) 2(combobox) 3(unit)  4(space) 5-7 empty
        grid.addWidget(lbl_model,          start_row,     1)
        grid.addWidget(self._combo_model,  start_row,     2)
        # (0,1) right side intentionally left empty

        # --- Row 1: Parameter | Cable Length ---
        grid.addWidget(lbl_parameter,          start_row + 1, 1)
        grid.addWidget(self._combo_parameter,  start_row + 1, 2)
        grid.addWidget(lbl_cable,              start_row + 1, 5)
        grid.addWidget(self._combo_cable,      start_row + 1, 6)

        # --- Row 2: Frequency | Integration Time ---
        grid.addWidget(lbl_frequency,          start_row + 2, 1)
        grid.addWidget(self._spin_frequency,   start_row + 2, 2)
        grid.addWidget(self._combo_freq_unit,  start_row + 2, 3)
        grid.addWidget(lbl_int_time,           start_row + 2, 5)
        grid.addWidget(self._combo_int_time,   start_row + 2, 6)

        # --- Row 3: Oscillator Level | Temperature ---
        grid.addWidget(lbl_osc,            start_row + 3, 1)
        grid.addWidget(self._spin_osc,     start_row + 3, 2)
        grid.addWidget(unit_osc,           start_row + 3, 3)
        grid.addWidget(lbl_temp,           start_row + 3, 5)
        grid.addWidget(self._spin_temp,    start_row + 3, 6)
        grid.addWidget(unit_temp,          start_row + 3, 7)

        return start_row + 4    # 4 rows used    @property

    def _make_spinbox(
        self,
        minimum: float, maximum: float,
        step: float,    default: float,
        suffix: str = ""
    ) -> QDoubleSpinBox:
        sb = QDoubleSpinBox()
        sb.setMinimum(minimum)
        sb.setMaximum(maximum)
        sb.setSingleStep(step)
        sb.setValue(default)
        if suffix:
            sb.setSuffix(f" {suffix}")
        return sb
    def _build_combobox(self, enum_class) -> QComboBox:
        box = QComboBox()
        for member in enum_class:
            box.addItem(member.value, userData=member)
        return box
 
    @property
    def parameter_combo(self) -> QComboBox:
        # --- Guard against access before add_to_grid is called ---
        if self._combo_parameter is None:
            raise RuntimeError(
                "SettingsPanel.add_to_grid() must be called before accessing parameter_combo"
            )
        return self._combo_parameter


    # (decimals, step) per unit — step is always 100 Hz regardless of unit
    _FREQ_CFG: dict[float, tuple[int, float]] = {
        1.0: (0, 100.0),    # Hz  → step 100 Hz, 0 decimals
        1e3: (1, 0.1),      # kHz → step 0.1 kHz = 100 Hz, 1 decimal
        1e6: (4, 0.0001),   # MHz → step 0.0001 MHz = 100 Hz, 4 decimals
    }

    def _on_freq_unit_changed(self, index: int) -> None:
        new_mult = self._combo_freq_unit.itemData(index)
        current_hz = self._spin_frequency.value() * self._prev_freq_mult
        decimals, step = self._FREQ_CFG.get(new_mult, (4, 0.0001))
        self._spin_frequency.blockSignals(True)
        self._spin_frequency.setDecimals(decimals)
        self._spin_frequency.setSingleStep(step)
        self._spin_frequency.setMinimum(75e3 / new_mult)
        self._spin_frequency.setMaximum(30e6 / new_mult)
        self._spin_frequency.setValue(current_hz / new_mult)
        self._spin_frequency.blockSignals(False)
        self._prev_freq_mult = new_mult

    def get_values(self) -> dict:
        return {
            "model":            self._combo_model.currentData(),
            "parameter":        self._combo_parameter.currentData(),
            "cable_length":     self._combo_cable.currentData(),
            "integration_time": self._combo_int_time.currentData(),
            "frequency":        self._spin_frequency.value() * self._combo_freq_unit.currentData(),
            "oscillator_level": self._spin_osc.value(),
            "temperature":      self._spin_temp.value(),
        }

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return lbl
