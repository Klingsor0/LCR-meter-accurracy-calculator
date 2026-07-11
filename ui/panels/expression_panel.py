"""
ExpressionPanel — two full-width read-only text boxes showing the substituted
accuracy formula for each uncertainty row (u_1 and u_2).

No section title is shown; the boxes appear immediately after the accuracy
panel.  Each box is one line wide and wraps horizontally if needed.
Font is monospace so that numeric columns stay visually aligned.
"""

from PyQt6.QtWidgets import QWidget, QGridLayout, QLineEdit
from PyQt6.QtGui import QFont


class ExpressionPanel(QWidget):
    """Two stacked read-only line fields showing the full substituted expression."""

    def __init__(self, parent=None):
        super().__init__(parent)

        mono = QFont("Monospace")
        mono.setStyleHint(QFont.StyleHint.Monospace)

        # --- Row 1: primary measurement (e.g. Z or Cs) ---
        self._row1 = QLineEdit()
        self._row1.setReadOnly(True)
        self._row1.setFont(mono)
        self._row1.setPlaceholderText("—")

        # --- Row 2: secondary parameter (e.g. PH, D, Q, Rs) ---
        self._row2 = QLineEdit()
        self._row2.setReadOnly(True)
        self._row2.setFont(mono)
        self._row2.setPlaceholderText("—")

        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._row1, 0, 0)
        layout.addWidget(self._row2, 1, 0)

    def add_to_grid(self, grid: "QGridLayout", start_row: int) -> int:
        """Places both line fields into the master grid, each spanning all 8 columns.

        Returns the next available row after the two fields.
        """
        grid.addWidget(self._row1, start_row,     0, 1, 8)
        grid.addWidget(self._row2, start_row + 1, 0, 1, 8)
        return start_row + 2

    def display(self, row1_text: str, row2_text: str | None) -> None:
        """Sets the text for both expression rows.

        row2_text may be None when the parameter has no secondary formula
        (e.g. a future parameter with only one measurand); the second field
        is cleared in that case.
        """
        self._row1.setText(row1_text)
        self._row2.setText(row2_text if row2_text is not None else "")

    def clear(self) -> None:
        """Resets both fields (called when inputs change before re-calculation)."""
        self._row1.clear()
        self._row2.clear()
