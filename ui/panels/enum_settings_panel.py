from PyQt6.QtWidgets import QComboBox
from ui.panels.base_settings_panel import BaseSettingsPanel

class EnumSettingsPanel(BaseSettingsPanel):

    def __init__(self,  fields: list[tuple[str, type]], parent=None):
        self.fields = fields
        self._combos = {}
        super().__init__( parent)

    def _build_ui(self) -> None:
        for label, enum_class in self.fields:
            combo = QComboBox()

            for member in enum_class:
                combo.addItem(member.value, userData=member)


            key = label.lower().replace(" ", "_").rstrip(":")
            self._combos[key] = combo

            self.form.addRow(label, combo)

    def get_values(self) -> dict:
        return {key: combo.currentData() for key, combo in self._combos.items()}
