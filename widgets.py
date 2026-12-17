"""現代扁平化表單元件：徹底消除 Windows 原生 3D 立體上下按鈕與下拉箭頭邊框。"""

from PyQt6.QtCore import Qt, QRect, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QFontComboBox,
    QFrame,
    QHBoxLayout,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
)
from fa_icons import fa_icon, get_fa_font, get_glyph


class ModernSpinBox(QFrame):
    """結合無按鈕 QSpinBox 與 Font Awesome 上下微調箭頭的扁平數值輸入框。"""

    valueChanged = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ModernSpinBox")
        self.setFixedHeight(30)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 1, 2, 1)
        layout.setSpacing(2)

        self._spin = QSpinBox(self)
        self._spin.setObjectName("ModernSpinInner")
        self._spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._spin.setFrame(False)
        self._spin.valueChanged.connect(self.valueChanged.emit)
        layout.addWidget(self._spin, 1)

        # 右側垂直堆疊的極簡上下微調按鈕（取代原生立體按鈕）
        btn_col = QVBoxLayout()
        btn_col.setContentsMargins(0, 1, 0, 1)
        btn_col.setSpacing(0)

        self._up_btn = QToolButton(self)
        self._up_btn.setObjectName("SpinStepBtn")
        self._up_btn.setIcon(fa_icon("chevron-up", color="#64748B", active_color="#1E293B", size=9))
        self._up_btn.setIconSize(QSize(9, 9))
        self._up_btn.setFixedSize(18, 13)
        self._up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._up_btn.setAutoRepeat(True)
        self._up_btn.setAutoRepeatDelay(300)
        self._up_btn.setAutoRepeatInterval(60)
        self._up_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._up_btn.clicked.connect(self._spin.stepUp)

        self._down_btn = QToolButton(self)
        self._down_btn.setObjectName("SpinStepBtn")
        self._down_btn.setIcon(fa_icon("chevron-down", color="#64748B", active_color="#1E293B", size=9))
        self._down_btn.setIconSize(QSize(9, 9))
        self._down_btn.setFixedSize(18, 13)
        self._down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._down_btn.setAutoRepeat(True)
        self._down_btn.setAutoRepeatDelay(300)
        self._down_btn.setAutoRepeatInterval(60)
        self._down_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._down_btn.clicked.connect(self._spin.stepDown)

        btn_col.addWidget(self._up_btn)
        btn_col.addWidget(self._down_btn)
        layout.addLayout(btn_col)

    def setRange(self, minimum: int, maximum: int) -> None:
        self._spin.setRange(minimum, maximum)

    def setValue(self, val: int) -> None:
        self._spin.setValue(val)

    def value(self) -> int:
        return self._spin.value()

    def setPrefix(self, prefix: str) -> None:
        self._spin.setPrefix(prefix)

    def setSuffix(self, suffix: str) -> None:
        self._spin.setSuffix(suffix)

    def blockSignals(self, block: bool) -> bool:
        self._spin.blockSignals(block)
        return super().blockSignals(block)


class ModernFontComboBox(QFontComboBox):
    """自繪極簡扁平 Font Awesome 下拉箭頭的字型選擇器，消除原生立體按鈕。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ModernFontCombo")
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        color = "#94A3B8" if not self.isEnabled() else "#64748B"
        painter.setPen(QColor(color))
        painter.setFont(get_fa_font(style="solid", pixel_size=10))
        arrow_rect = QRect(self.width() - 24, 0, 20, self.height())
        painter.drawText(arrow_rect, Qt.AlignmentFlag.AlignCenter, get_glyph("chevron-down", "solid"))
        painter.end()


class ModernComboBox(QComboBox):
    """自繪極簡扁平 Font Awesome 下拉箭頭的通用下拉選單，消除原生立體按鈕。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ModernFontCombo")
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        color = "#94A3B8" if not self.isEnabled() else "#64748B"
        painter.setPen(QColor(color))
        painter.setFont(get_fa_font(style="solid", pixel_size=10))
        arrow_rect = QRect(self.width() - 24, 0, 20, self.height())
        painter.drawText(arrow_rect, Qt.AlignmentFlag.AlignCenter, get_glyph("chevron-down", "solid"))
        painter.end()

