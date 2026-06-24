from PyQt6.QtWidgets import QDoubleSpinBox
from ui.panels.base_settings_panel import BaseSettingsPanel

from dataclasses import dataclass

@dataclass
class NumericField:
    label:      str
    suffix:     str     = ""
    minimum:    float   = 0.0
    maximum:    float   = 1.0
    step:       float   = 1.0
    default:    float   = 0.0


class NumericSettingsPanel(BaseSettingsPanel):

    def __init__(self, field: NumericField, parent=None):
        self.field   = field        # single NumericField, no list
        self._spinbox = None        # single spinbox, no dict
        super().__init__(parent)

    def _build_ui(self) -> None:
        self._spinbox = QDoubleSpinBox()
        self._spinbox.setMinimum(self.field.minimum)
        self._spinbox.setMaximum(self.field.maximum)
        self._spinbox.setSingleStep(self.field.step)
        self._spinbox.setValue(self.field.default)
        if self.field.suffix:
            self._spinbox.setSuffix(f" {self.field.suffix}")
        self.form.addRow(self.field.label, self._spinbox)

    def get_values(self) -> dict:
        key = self.field.label.lower().replace(" ", "_").rstrip(":")
        return {key: self._spinbox.value()}
