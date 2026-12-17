"""右側高效率緊湊屬性面板（全面移除滑桿，採用單行雙欄排版＋百分比快選膠囊，免捲動直達所有設定）。"""

from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from fa_icons import fa_icon
from locales import STRINGS
from widgets import ModernComboBox, ModernFontComboBox, ModernSpinBox

PRESET_COLORS = [
    "#1E293B",  # 墨黑
    "#EF4444",  # 紅
    "#F59E0B",  # 琥珀黃
    "#10B981",  # 翠綠
    "#3B82F6",  # 鈷藍
    "#6366F1",  # 靛藍
    "#EC4899",  # 玫紅
]

OPACITY_PRESETS = (25, 50, 75, 100)


class PropertiesPanel(QWidget):
    """高效率緊湊智慧屬性面板（零滑桿、單行雙欄、依選取物件自動精簡顯示）。"""

    propertyChanged = pyqtSignal(dict)
    straightenRequested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("PropertiesPanel")
        self.setMinimumWidth(252)
        self.current_properties = {
            "color": QColor("#EF4444"),
            "opacity": 100,
            "width": 2,
            "font_family": "Microsoft JhengHei",
            "font_size": 14,
            "text_bg_enabled": False,
            "text_bg_color": QColor("#FEF9C3"),
            "text_bg_opacity": 85,
            "text_border_width": 0,
            "text_border_color": QColor("#475569"),
            "text_align": "left",
            "arrow_mode": "end",
            "arrow_style": "solid",
            "line_style": "solid",
            "fill_enabled": False,
            "fill_color": QColor("#FEF9C3"),
            "fill_opacity": 40,
        }
        self._setup_ui()

    def _make_chip_btn(self, text: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedHeight(22)
        btn.setStyleSheet(
            "QPushButton { background-color: #F1F5F9; color: #475569; border: 1px solid #E2E8F0; "
            "border-radius: 5px; padding: 0 5px; font-size: 11px; font-weight: 500; }"
            "QPushButton:hover { background-color: #E2E8F0; color: #0F172A; }"
        )
        btn.clicked.connect(slot)
        return btn

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.mode_badge = QLabel(STRINGS["prop_mode_default"])
        self.mode_badge.setObjectName("PropModeBadge")
        layout.addWidget(self.mode_badge)

        # --- 1. 外觀群組（顏色 + 快選色點 + 不透明度數值盒與快選膠囊） ---
        self.color_group = QGroupBox(STRINGS["prop_appearance"])
        color_layout = QVBoxLayout(self.color_group)
        color_layout.setContentsMargins(8, 8, 8, 8)
        color_layout.setSpacing(6)

        self.color_block = QWidget()
        cb_layout = QVBoxLayout(self.color_block)
        cb_layout.setContentsMargins(0, 0, 0, 0)
        cb_layout.setSpacing(6)

        # 主色按鈕與快選圓點緊湊排列
        color_row = QHBoxLayout()
        color_row.setSpacing(5)
        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(64, 24)
        self.color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.color_btn.clicked.connect(lambda: self._pick_color("color", self.color_btn))
        self._style_color_btn(self.color_btn, self.current_properties["color"])
        color_row.addWidget(self.color_btn)

        for hex_code in PRESET_COLORS:
            swatch = QPushButton()
            swatch.setFixedSize(18, 18)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setToolTip(hex_code)
            swatch.setStyleSheet(
                f"QPushButton {{ background-color: {hex_code}; border: 1px solid #CBD5E1; border-radius: 9px; padding: 0; }}"
                f"QPushButton:hover {{ border: 2px solid #0F172A; }}"
            )
            swatch.clicked.connect(lambda _c=False, c=hex_code: self.emit_change("color", QColor(c)))
            color_row.addWidget(swatch)
        color_row.addStretch()
        cb_layout.addLayout(color_row)
        color_layout.addWidget(self.color_block)

        # 不透明度：數值輸入盒 + 快選膠囊（取代滑桿）
        op_row = QHBoxLayout()
        op_row.setSpacing(4)
        op_row.addWidget(QLabel(STRINGS["prop_opacity"]))
        self.opacity_spin = ModernSpinBox()
        self.opacity_spin.setRange(10, 100)
        self.opacity_spin.setSuffix("%")
        self.opacity_spin.setValue(100)
        self.opacity_spin.setFixedWidth(72)
        self.opacity_spin.valueChanged.connect(lambda v: self.emit_change("opacity", v))
        op_row.addWidget(self.opacity_spin)
        op_row.addStretch()
        color_layout.addLayout(op_row)

        op_chips = QHBoxLayout()
        op_chips.setSpacing(4)
        for pct in OPACITY_PRESETS:
            op_chips.addWidget(
                self._make_chip_btn(f"{pct}%", lambda _c=False, v=pct: self._set_spin_and_emit(self.opacity_spin, "opacity", v))
            )
        color_layout.addLayout(op_chips)
        layout.addWidget(self.color_group)

        # --- 2. 線條與填滿群組（單行雙欄：線寬 + 線型；下方一行：填滿勾選 + 色塊 + 透明度） ---
        self.stroke_group = QGroupBox(STRINGS["prop_stroke_size"])
        stroke_v = QVBoxLayout(self.stroke_group)
        stroke_v.setContentsMargins(8, 8, 8, 8)
        stroke_v.setSpacing(6)

        stroke_row = QHBoxLayout()
        stroke_row.setSpacing(6)
        self.width_spin = ModernSpinBox()
        self.width_spin.setRange(0, 60)
        self.width_spin.setSuffix(" px")
        self.width_spin.setValue(2)
        self.width_spin.valueChanged.connect(lambda v: self.emit_change("width", v))
        stroke_row.addWidget(self.width_spin, 1)

        self.line_style_combo = ModernComboBox()
        self.line_style_combo.addItem(STRINGS["line_style_solid"], "solid")
        self.line_style_combo.addItem(STRINGS["line_style_dash"], "dash")
        self.line_style_combo.addItem(STRINGS["line_style_dot"], "dot")
        self.line_style_combo.currentIndexChanged.connect(
            lambda _idx: self.emit_change("line_style", self.line_style_combo.currentData())
        )
        stroke_row.addWidget(self.line_style_combo, 1)
        stroke_v.addLayout(stroke_row)

        # 形狀填滿列（矩形／圓形用：勾選 + 填滿色 + 填滿透明度數值盒）
        self.fill_container = QWidget()
        fill_row = QHBoxLayout(self.fill_container)
        fill_row.setContentsMargins(0, 0, 0, 0)
        fill_row.setSpacing(5)
        self.fill_check = QCheckBox(STRINGS["prop_fill"])
        self.fill_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fill_check.toggled.connect(lambda checked: self.emit_change("fill_enabled", checked))

        self.fill_color_btn = QPushButton()
        self.fill_color_btn.setFixedSize(62, 26)
        self.fill_color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fill_color_btn.clicked.connect(lambda: self._pick_color("fill_color", self.fill_color_btn))
        self._style_color_btn(self.fill_color_btn, self.current_properties["fill_color"])

        self.fill_opacity_spin = ModernSpinBox()
        self.fill_opacity_spin.setRange(0, 100)
        self.fill_opacity_spin.setSuffix("%")
        self.fill_opacity_spin.setValue(40)
        self.fill_opacity_spin.setFixedWidth(72)
        self.fill_opacity_spin.valueChanged.connect(lambda v: self.emit_change("fill_opacity", v))

        fill_row.addWidget(self.fill_check)
        fill_row.addWidget(self.fill_color_btn)
        fill_row.addWidget(self.fill_opacity_spin, 1)
        stroke_v.addWidget(self.fill_container)
        layout.addWidget(self.stroke_group)

        # --- 3. 箭頭設定群組（單行雙欄：箭頭類型 + 樣式） ---
        self.connector_group = QGroupBox(STRINGS["prop_connector"])
        conn_v = QVBoxLayout(self.connector_group)
        conn_v.setContentsMargins(8, 8, 8, 8)
        conn_v.setSpacing(6)

        conn_row = QHBoxLayout()
        conn_row.setSpacing(6)
        self.arrow_mode_combo = ModernComboBox()
        self.arrow_mode_combo.addItem(STRINGS["arrow_mode_none"], "none")
        self.arrow_mode_combo.addItem(STRINGS["arrow_mode_end"], "end")
        self.arrow_mode_combo.addItem(STRINGS["arrow_mode_both"], "both")
        self.arrow_mode_combo.setCurrentIndex(1)
        self.arrow_mode_combo.currentIndexChanged.connect(
            lambda _idx: self.emit_change("arrow_mode", self.arrow_mode_combo.currentData())
        )
        conn_row.addWidget(self.arrow_mode_combo, 1)

        self.arrow_style_combo = ModernComboBox()
        self.arrow_style_combo.addItem(STRINGS["arrow_style_solid"], "solid")
        self.arrow_style_combo.addItem(STRINGS["arrow_style_open"], "open")
        self.arrow_style_combo.addItem(STRINGS["arrow_style_stealth"], "stealth")
        self.arrow_style_combo.addItem(STRINGS["arrow_style_dot"], "dot")
        self.arrow_style_combo.currentIndexChanged.connect(
            lambda _idx: self.emit_change("arrow_style", self.arrow_style_combo.currentData())
        )
        conn_row.addWidget(self.arrow_style_combo, 1)
        conn_v.addLayout(conn_row)

        self.straighten_btn = self._make_chip_btn(STRINGS["prop_straighten"], self.straightenRequested.emit)
        self.straighten_btn.setFixedHeight(26)
        self.straighten_btn.setVisible(False)
        conn_v.addWidget(self.straighten_btn)
        layout.addWidget(self.connector_group)

        # --- 4. 文字與區塊群組（緊湊單行雙欄，零滑桿） ---
        self.text_group = QGroupBox(STRINGS["prop_text"])
        text_layout = QVBoxLayout(self.text_group)
        text_layout.setContentsMargins(8, 8, 8, 8)
        text_layout.setSpacing(6)

        self.font_combo = ModernFontComboBox()
        self.font_combo.setCurrentFont(QFont("Microsoft JhengHei"))
        self.font_combo.currentFontChanged.connect(lambda f: self.emit_change("font_family", f.family()))
        text_layout.addWidget(self.font_combo)

        # 字級 + 對齊三鈕同一行
        size_align_row = QHBoxLayout()
        size_align_row.setSpacing(4)
        self.font_size_spin = ModernSpinBox()
        self.font_size_spin.setRange(6, 200)
        self.font_size_spin.setSuffix(" pt")
        self.font_size_spin.setValue(14)
        self.font_size_spin.valueChanged.connect(lambda v: self.emit_change("font_size", v))
        size_align_row.addWidget(self.font_size_spin, 1)

        self.align_btns: dict[str, QToolButton] = {}
        for key, icon_name in (("left", "align-left"), ("center", "align-center"), ("right", "align-right")):
            ab = QToolButton()
            ab.setCheckable(True)
            ab.setIcon(fa_icon(icon_name, color="#475569", active_color="#3730A3", size=12))
            ab.setIconSize(QSize(12, 12))
            ab.setFixedSize(28, 28)
            ab.setCursor(Qt.CursorShape.PointingHandCursor)
            ab.clicked.connect(lambda _c=False, a=key: self._on_align_clicked(a))
            size_align_row.addWidget(ab)
            self.align_btns[key] = ab
        self.align_btns["left"].setChecked(True)
        text_layout.addLayout(size_align_row)

        # 底色勾選 + 底色塊 + 底色透明度同一行（無滑桿！）
        bg_row = QHBoxLayout()
        bg_row.setSpacing(5)
        self.text_bg_check = QCheckBox("底色")
        self.text_bg_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.text_bg_check.toggled.connect(lambda checked: self.emit_change("text_bg_enabled", checked))

        self.text_bg_btn = QPushButton()
        self.text_bg_btn.setFixedSize(62, 26)
        self.text_bg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.text_bg_btn.clicked.connect(lambda: self._pick_color("text_bg_color", self.text_bg_btn))
        self._style_color_btn(self.text_bg_btn, self.current_properties["text_bg_color"])

        self.bg_opacity_spin = ModernSpinBox()
        self.bg_opacity_spin.setRange(0, 100)
        self.bg_opacity_spin.setSuffix("%")
        self.bg_opacity_spin.setValue(85)
        self.bg_opacity_spin.setFixedWidth(72)
        self.bg_opacity_spin.valueChanged.connect(lambda v: self.emit_change("text_bg_opacity", v))

        bg_row.addWidget(self.text_bg_check)
        bg_row.addWidget(self.text_bg_btn)
        bg_row.addWidget(self.bg_opacity_spin, 1)
        text_layout.addLayout(bg_row)

        # 外框粗細 + 外框色塊同一行
        border_row = QHBoxLayout()
        border_row.setSpacing(5)
        border_row.addWidget(QLabel("外框"))
        self.text_border_spin = ModernSpinBox()
        self.text_border_spin.setRange(0, 20)
        self.text_border_spin.setSuffix(" px")
        self.text_border_spin.setValue(0)
        self.text_border_spin.valueChanged.connect(lambda v: self.emit_change("text_border_width", v))

        self.text_border_btn = QPushButton()
        self.text_border_btn.setFixedSize(62, 26)
        self.text_border_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.text_border_btn.clicked.connect(lambda: self._pick_color("text_border_color", self.text_border_btn))
        self._style_color_btn(self.text_border_btn, self.current_properties["text_border_color"])

        border_row.addWidget(self.text_border_spin, 1)
        border_row.addWidget(self.text_border_btn)
        text_layout.addLayout(border_row)

        whiteout_btn = self._make_chip_btn(STRINGS["prop_whiteout_preset"], self._apply_whiteout_preset)
        whiteout_btn.setFixedHeight(25)
        text_layout.addWidget(whiteout_btn)
        layout.addWidget(self.text_group)

        # --- 5. 位置與尺寸（緊湊 2x2 網格） ---
        self.geo_group = QGroupBox(STRINGS["prop_geometry"])
        geo_grid = QGridLayout(self.geo_group)
        geo_grid.setContentsMargins(8, 8, 8, 8)
        geo_grid.setSpacing(5)

        self.x_spin = ModernSpinBox()
        self.x_spin.setRange(-10000, 10000)
        self.x_spin.setPrefix("X ")
        self.x_spin.valueChanged.connect(lambda v: self.emit_change("x", v))

        self.y_spin = ModernSpinBox()
        self.y_spin.setRange(-10000, 10000)
        self.y_spin.setPrefix("Y ")
        self.y_spin.valueChanged.connect(lambda v: self.emit_change("y", v))

        self.w_spin = ModernSpinBox()
        self.w_spin.setRange(1, 10000)
        self.w_spin.setPrefix("W ")
        self.w_spin.valueChanged.connect(lambda v: self.emit_change("w", v))

        self.h_spin = ModernSpinBox()
        self.h_spin.setRange(1, 10000)
        self.h_spin.setPrefix("H ")
        self.h_spin.valueChanged.connect(lambda v: self.emit_change("h", v))

        geo_grid.addWidget(self.x_spin, 0, 0)
        geo_grid.addWidget(self.y_spin, 0, 1)
        geo_grid.addWidget(self.w_spin, 1, 0)
        geo_grid.addWidget(self.h_spin, 1, 1)
        layout.addWidget(self.geo_group)

        layout.addStretch()

    def _set_spin_and_emit(self, spin: ModernSpinBox, key: str, value: int) -> None:
        spin.blockSignals(True)
        spin.setValue(value)
        spin.blockSignals(False)
        self.emit_change(key, value)

    def _on_align_clicked(self, align: str) -> None:
        for k, btn in self.align_btns.items():
            btn.setChecked(k == align)
        self.emit_change("text_align", align)

    def _apply_whiteout_preset(self) -> None:
        white = QColor("#FFFFFF")
        self.current_properties["text_bg_enabled"] = True
        self.current_properties["text_bg_color"] = white
        self.current_properties["text_bg_opacity"] = 100
        self.current_properties["text_border_width"] = 0

        self.text_bg_check.blockSignals(True)
        self.bg_opacity_spin.blockSignals(True)
        self.text_border_spin.blockSignals(True)
        self.text_bg_check.setChecked(True)
        self._style_color_btn(self.text_bg_btn, white)
        self.bg_opacity_spin.setValue(100)
        self.text_border_spin.setValue(0)
        self.text_bg_check.blockSignals(False)
        self.bg_opacity_spin.blockSignals(False)
        self.text_border_spin.blockSignals(False)

        self.propertyChanged.emit(
            {
                "text_bg_enabled": True,
                "text_bg_color": white,
                "text_bg_opacity": 100,
                "text_border_width": 0,
            }
        )

    def _style_color_btn(self, btn: QPushButton, c: QColor) -> None:
        text_color = "#0F172A" if c.lightness() > 145 else "#FFFFFF"
        btn.setStyleSheet(
            f"background-color: {c.name()}; color: {text_color}; "
            f"border: 1px solid #CBD5E1; border-radius: 5px; font-weight: 600; font-size: 10px; padding: 0 4px;"
        )
        btn.setText(c.name().upper())

    def _pick_color(self, key: str, btn: QPushButton) -> None:
        color = QColorDialog.getColor(
            self.current_properties[key],
            self,
            STRINGS["choose_color"],
        )
        if color.isValid():
            self._style_color_btn(btn, color)
            if key == "text_bg_color" and not self.text_bg_check.isChecked():
                self.text_bg_check.blockSignals(True)
                self.text_bg_check.setChecked(True)
                self.text_bg_check.blockSignals(False)
                self.current_properties["text_bg_enabled"] = True
                self.propertyChanged.emit({"text_bg_enabled": True, "text_bg_color": color})
                return
            if key == "fill_color" and not self.fill_check.isChecked():
                self.fill_check.blockSignals(True)
                self.fill_check.setChecked(True)
                self.fill_check.blockSignals(False)
                self.current_properties["fill_enabled"] = True
                self.propertyChanged.emit({"fill_enabled": True, "fill_color": color})
                return
            self.emit_change(key, color)

    def emit_change(self, key: str, value) -> None:
        self.current_properties[key] = value
        if key == "color":
            self._style_color_btn(self.color_btn, value)
        elif key == "text_bg_color":
            self._style_color_btn(self.text_bg_btn, value)
        elif key == "text_border_color":
            self._style_color_btn(self.text_border_btn, value)
        elif key == "fill_color":
            self._style_color_btn(self.fill_color_btn, value)
        self.propertyChanged.emit({key: value})

    def _set_combo_by_data(self, combo: ModernComboBox, value: str) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def set_properties(self, props: dict, selection_count: int = 0) -> None:
        controls = (
            self.opacity_spin,
            self.width_spin,
            self.line_style_combo,
            self.fill_check,
            self.fill_opacity_spin,
            self.arrow_mode_combo,
            self.arrow_style_combo,
            self.font_combo,
            self.font_size_spin,
            self.text_bg_check,
            self.bg_opacity_spin,
            self.text_border_spin,
            self.x_spin,
            self.y_spin,
            self.w_spin,
            self.h_spin,
        )
        self.blockSignals(True)
        for ctrl in controls:
            ctrl.blockSignals(True)

        has_geometry = "x" in props
        category = props.get("category", "default")
        self.geo_group.setVisible(has_geometry)

        # 智慧收納：僅顯示與目前物件相關之控制群組
        if category == "image":
            self.color_block.setVisible(False)
            self.stroke_group.setVisible(False)
            self.connector_group.setVisible(False)
            self.text_group.setVisible(False)
        elif category == "connector":
            self.color_block.setVisible(True)
            self.stroke_group.setVisible(True)
            self.line_style_combo.setVisible(True)
            self.fill_container.setVisible(False)
            self.connector_group.setVisible(True)
            self.text_group.setVisible(False)
        elif category == "text":
            self.color_block.setVisible(True)
            self.stroke_group.setVisible(False)
            self.connector_group.setVisible(False)
            self.text_group.setVisible(True)
        elif category == "shape":
            self.color_block.setVisible(True)
            self.stroke_group.setVisible(True)
            self.line_style_combo.setVisible(True)
            self.fill_container.setVisible(True)
            self.connector_group.setVisible(False)
            self.text_group.setVisible(False)
        elif category == "path":
            self.color_block.setVisible(True)
            self.stroke_group.setVisible(True)
            self.line_style_combo.setVisible(False)
            self.fill_container.setVisible(False)
            self.connector_group.setVisible(False)
            self.text_group.setVisible(False)
        else:
            self.color_block.setVisible(True)
            self.stroke_group.setVisible(True)
            self.line_style_combo.setVisible(True)
            self.fill_container.setVisible(True)
            self.connector_group.setVisible(True)
            self.text_group.setVisible(True)

        self.straighten_btn.setVisible(bool(props.get("curved", False)))

        if selection_count > 1:
            name = STRINGS["type_multi"].format(count=selection_count)
            self.mode_badge.setText(STRINGS["prop_mode_selected"].format(name=name))
        elif has_geometry and props.get("item_type"):
            self.mode_badge.setText(STRINGS["prop_mode_selected"].format(name=props["item_type"]))
        else:
            self.mode_badge.setText(STRINGS["prop_mode_default"])

        if "color" in props:
            self.current_properties["color"] = QColor(props["color"])
            self._style_color_btn(self.color_btn, self.current_properties["color"])
        if "opacity" in props:
            self.opacity_spin.setValue(int(props["opacity"]))
        if "width" in props:
            self.width_spin.setValue(int(props["width"]))
        if "line_style" in props:
            self._set_combo_by_data(self.line_style_combo, props["line_style"])
        if "fill_enabled" in props:
            self.fill_check.setChecked(bool(props["fill_enabled"]))
        if "fill_color" in props:
            self.current_properties["fill_color"] = QColor(props["fill_color"])
            self._style_color_btn(self.fill_color_btn, self.current_properties["fill_color"])
        if "fill_opacity" in props:
            self.fill_opacity_spin.setValue(int(props["fill_opacity"]))
        if "arrow_mode" in props:
            self._set_combo_by_data(self.arrow_mode_combo, props["arrow_mode"])
        if "arrow_style" in props:
            self._set_combo_by_data(self.arrow_style_combo, props["arrow_style"])
        if "font_family" in props:
            self.font_combo.setCurrentFont(QFont(props["font_family"]))
        if "font_size" in props:
            self.font_size_spin.setValue(int(props["font_size"]))
        if "text_align" in props:
            for k, btn in self.align_btns.items():
                btn.setChecked(k == props["text_align"])
        if "text_bg_enabled" in props:
            self.text_bg_check.setChecked(bool(props["text_bg_enabled"]))
        if "text_bg_color" in props:
            self.current_properties["text_bg_color"] = QColor(props["text_bg_color"])
            self._style_color_btn(self.text_bg_btn, self.current_properties["text_bg_color"])
        if "text_bg_opacity" in props:
            self.bg_opacity_spin.setValue(int(props["text_bg_opacity"]))
        if "text_border_width" in props:
            self.text_border_spin.setValue(int(props["text_border_width"]))
        if "text_border_color" in props:
            self.current_properties["text_border_color"] = QColor(props["text_border_color"])
            self._style_color_btn(self.text_border_btn, self.current_properties["text_border_color"])

        if has_geometry:
            self.x_spin.setValue(int(round(props["x"])))
            self.y_spin.setValue(int(round(props["y"])))
            if "w" in props and "h" in props:
                self.w_spin.setValue(max(1, int(round(props["w"]))))
                self.h_spin.setValue(max(1, int(round(props["h"]))))
                self.w_spin.setEnabled(True)
                self.h_spin.setEnabled(True)
            else:
                self.w_spin.setEnabled(False)
                self.h_spin.setEnabled(False)

        for ctrl in controls:
            ctrl.blockSignals(False)
        self.blockSignals(False)

    def clear_properties(self) -> None:
        self.geo_group.setVisible(False)
        self.mode_badge.setText(STRINGS["prop_mode_default"])
