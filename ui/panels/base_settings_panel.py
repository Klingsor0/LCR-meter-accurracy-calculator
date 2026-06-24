from abc import ABC, abstractmethod
from PyQt6.QtWidgets import QWidget, QFormLayout
from PyQt6.QtCore import QObject

from PyQt6.sip import wrappertype

class QWidgetABCMeta(wrappertype, type(ABC)):
    pass

class BaseSettingsPanel(QWidget): #, ABC, metaclass=QWidgetABCMeta):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.form = QFormLayout(self)
        self._build_ui()

    @abstractmethod
    def _build_ui(self) -> None: 
        ...

    @abstractmethod
    def get_values(self) -> dict:
        ...
