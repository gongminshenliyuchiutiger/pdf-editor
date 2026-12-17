"""批次工具對話框：批次圖片印章、批次加入頁碼、批次加入文字／圖片浮水印。"""

import os
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from pdf_manager import load_stamp_as_png
from widgets import ModernComboBox, ModernSpinBox


def parse_page_range(mode: str, custom_text: str, total_pages: int) -> list[int]:
    """解析頁面範圍設定，回傳由 0 開始的排序頁碼索引清單。"""
    if total_pages <= 0:
        return []
    if mode == "all":
        return list(range(total_pages))
    if mode == "odd":
        return [i for i in range(total_pages) if (i + 1) % 2 == 1]
    if mode == "even":
        return [i for i in range(total_pages) if (i + 1) % 2 == 0]

    # 自訂範圍：支援 "1-3, 5, 8-10" 或中文逗號
    pages = set()
    raw = (custom_text or "").replace("，", ",").replace(" ", "")
    for part in raw.split(","):
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if bounds[0].isdigit() and bounds[1].isdigit():
                a, b = int(bounds[0]), int(bounds[1])
                if a > b:
                    a, b = b, a
                for p in range(max(1, a), min(total_pages, b) + 1):
                    pages.add(p - 1)
        elif part.isdigit():
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p - 1)
    return sorted(pages)


def _make_range_selector(total_pages: int) -> tuple[QWidget, ModernComboBox, QLineEdit]:
    """建立共用的頁面範圍選擇列（全部／奇數／偶數／自訂範圍）。"""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)

    mode_combo = ModernComboBox()
    mode_combo.addItem(f"全部頁面 (1-{total_pages})", "all")
    mode_combo.addItem("僅奇數頁", "odd")
    mode_combo.addItem("僅偶數頁", "even")
    mode_combo.addItem("自訂頁碼範圍", "custom")

    custom_edit = QLineEdit()
    custom_edit.setPlaceholderText(f"例：1-3, 5（共 {total_pages} 頁）")
    custom_edit.setEnabled(False)
    custom_edit.setStyleSheet(
        "QLineEdit { background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; padding: 4px 8px; }"
        "QLineEdit:focus { border: 1.5px solid #4F46E5; background: #FFFFFF; }"
        "QLineEdit:disabled { color: #94A3B8; background: #F1F5F9; }"
    )
    mode_combo.currentIndexChanged.connect(
        lambda _i: custom_edit.setEnabled(mode_combo.currentData() == "custom")
    )

    row.addWidget(mode_combo, 1)
    row.addWidget(custom_edit, 1)
    return box, mode_combo, custom_edit


def _make_opacity_row(default_val: int, presets: tuple[int, ...]) -> tuple[QWidget, ModernSpinBox]:
    """建立無滑桿的數值盒＋快選百分比按鈕列。"""
    w = QWidget()
    row = QHBoxLayout(w)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(5)

    spin = ModernSpinBox()
    spin.setRange(5, 100)
    spin.setSuffix("%")
    spin.setValue(default_val)
    spin.setFixedWidth(78)
    row.addWidget(spin)

    for pct in presets:
        b = QPushButton(f"{pct}%")
        b.setFixedHeight(26)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setStyleSheet(
            "QPushButton { background: #F1F5F9; color: #475569; border: 1px solid #E2E8F0; border-radius: 5px; padding: 0 7px; font-size: 11px; }"
            "QPushButton:hover { background: #E2E8F0; color: #0F172A; }"
        )
        b.clicked.connect(lambda _c=False, v=pct: spin.setValue(v))
        row.addWidget(b)
    row.addStretch()
    return w, spin


def _style_color_pick_btn(btn: QPushButton, c: QColor) -> None:
    fg = "#0F172A" if c.lightness() > 145 else "#FFFFFF"
    btn.setStyleSheet(
        f"background-color: {c.name()}; color: {fg}; border: 1px solid #CBD5E1; border-radius: 6px; font-weight: 600; font-size: 11px; padding: 4px 10px;"
    )
    btn.setText(c.name().upper())


class BatchStampDialog(QDialog):
    """批次於多頁指定位置放入圖片或 SVG 印章。"""

    POSITIONS = [
        ("左上", "top-left"), ("上中", "top-center"), ("右上", "top-right"),
        ("左中", "mid-left"), ("置中", "center"), ("右中", "mid-right"),
        ("左下", "bottom-left"), ("下中", "bottom-center"), ("右下", "bottom-right"),
    ]

    def __init__(self, total_pages: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批次圖片／印章")
        self.setMinimumWidth(440)
        self.total_pages = total_pages
        self.loaded_stamp: tuple[bytes, int, int] | None = None
        self.selected_pos = "bottom-right"
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # 選取圖片檔 + 預覽區
        file_row = QHBoxLayout()
        self.file_label = QLabel("尚未選擇圖片檔案 (PNG / SVG / JPG)")
        self.file_label.setStyleSheet("color: #64748B;")
        pick_btn = QPushButton("選擇圖片...")
        pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pick_btn.clicked.connect(self._choose_file)
        file_row.addWidget(self.file_label, 1)
        file_row.addWidget(pick_btn)
        layout.addLayout(file_row)

        self.preview_label = QLabel("預覽區")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setFixedHeight(88)
        self.preview_label.setStyleSheet(
            "background: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 8px; color: #94A3B8;"
        )
        layout.addWidget(self.preview_label)

        form = QFormLayout()
        form.setSpacing(8)

        range_w, self.range_combo, self.range_edit = _make_range_selector(self.total_pages)
        form.addRow("套用頁面", range_w)

        # 九宮格定位
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        self.pos_group = QButtonGroup(self)
        self.pos_group.setExclusive(True)
        for idx, (label, key) in enumerate(self.POSITIONS):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setFixedHeight(26)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: #F8FAFC; color: #475569; border: 1px solid #CBD5E1; border-radius: 5px; font-size: 12px; padding: 0; }"
                "QPushButton:checked { background: #EEF2FF; color: #3730A3; border: 1.5px solid #4F46E5; font-weight: 600; }"
            )
            if key == self.selected_pos:
                btn.setChecked(True)
            btn.clicked.connect(lambda _c=False, k=key: setattr(self, "selected_pos", k))
            self.pos_group.addButton(btn)
            grid.addWidget(btn, idx // 3, idx % 3)
        form.addRow("放置位置", grid_w)

        # 邊距 X / Y
        margin_row = QHBoxLayout()
        self.margin_x = ModernSpinBox()
        self.margin_x.setRange(0, 500)
        self.margin_x.setPrefix("水平 ")
        self.margin_x.setSuffix(" px")
        self.margin_x.setValue(40)
        self.margin_y = ModernSpinBox()
        self.margin_y.setRange(0, 500)
        self.margin_y.setPrefix("垂直 ")
        self.margin_y.setSuffix(" px")
        self.margin_y.setValue(40)
        margin_row.addWidget(self.margin_x, 1)
        margin_row.addWidget(self.margin_y, 1)
        form.addRow("邊距微調", margin_row)

        # 寬度與旋轉角度
        size_row = QHBoxLayout()
        self.width_spin = ModernSpinBox()
        self.width_spin.setRange(20, 800)
        self.width_spin.setPrefix("寬 ")
        self.width_spin.setSuffix(" px")
        self.width_spin.setValue(140)
        self.rot_spin = ModernSpinBox()
        self.rot_spin.setRange(-180, 180)
        self.rot_spin.setPrefix("旋轉 ")
        self.rot_spin.setSuffix("°")
        self.rot_spin.setValue(0)
        size_row.addWidget(self.width_spin, 1)
        size_row.addWidget(self.rot_spin, 1)
        form.addRow("大小角度", size_row)

        op_w, self.opacity_spin = _make_opacity_row(85, (25, 50, 75, 100))
        form.addRow("不透明度", op_w)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("批次套用")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "選擇圖片或印章檔案",
            "",
            "圖片與向量印章 (*.png *.svg *.jpg *.jpeg)",
        )
        if not path:
            return
        loaded = load_stamp_as_png(path)
        if not loaded:
            QMessageBox.critical(self, "錯誤", "無法載入此圖片或 SVG 檔案。")
            return
        self.loaded_stamp = loaded
        self.file_label.setText(os.path.basename(path))
        pm = QPixmap()
        pm.loadFromData(loaded[0], "PNG")
        if not pm.isNull():
            self.preview_label.setPixmap(
                pm.scaled(220, 76, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )

    def _validate_and_accept(self) -> None:
        if not self.loaded_stamp:
            QMessageBox.information(self, "提示", "請先選擇一張 PNG 或 SVG 圖片檔案。")
            return
        if not parse_page_range(self.range_combo.currentData(), self.range_edit.text(), self.total_pages):
            QMessageBox.information(self, "提示", "指定的頁面範圍無效，請重新確認。")
            return
        self.accept()

    def get_config(self) -> dict:
        return {
            "stamp": self.loaded_stamp,
            "pages": parse_page_range(self.range_combo.currentData(), self.range_edit.text(), self.total_pages),
            "position": self.selected_pos,
            "margin_x": self.margin_x.value(),
            "margin_y": self.margin_y.value(),
            "width": self.width_spin.value(),
            "rotation": self.rot_spin.value(),
            "opacity": self.opacity_spin.value(),
        }


class BatchPageNumberDialog(QDialog):
    """批次於多頁加入頁碼（可自訂格式、起始編號、位置、字級與顏色）。"""

    def __init__(self, total_pages: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批次加入頁碼")
        self.setMinimumWidth(420)
        self.total_pages = total_pages
        self.text_color = QColor("#475569")
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(8)

        range_w, self.range_combo, self.range_edit = _make_range_selector(self.total_pages)
        form.addRow("套用頁面", range_w)

        self.format_combo = ModernComboBox()
        self.format_combo.addItem("1", "{n}")
        self.format_combo.addItem("1 / 10", "{n} / {total}")
        self.format_combo.addItem("第 1 頁", "第 {n} 頁")
        self.format_combo.addItem("第 1 / 10 頁", "第 {n} / {total} 頁")
        self.format_combo.addItem("- 1 -", "- {n} -")
        self.format_combo.addItem("Page 1 of 10", "Page {n} of {total}")
        self.format_combo.setCurrentIndex(3)
        form.addRow("頁碼格式", self.format_combo)

        start_row = QHBoxLayout()
        self.start_spin = ModernSpinBox()
        self.start_spin.setRange(1, 9999)
        self.start_spin.setValue(1)
        self.pos_combo = ModernComboBox()
        self.pos_combo.addItem("頁尾置中", "bottom-center")
        self.pos_combo.addItem("頁尾右下", "bottom-right")
        self.pos_combo.addItem("頁尾左下", "bottom-left")
        self.pos_combo.addItem("頁首置中", "top-center")
        self.pos_combo.addItem("頁首右上", "top-right")
        self.pos_combo.addItem("頁首左上", "top-left")
        start_row.addWidget(self.start_spin, 1)
        start_row.addWidget(self.pos_combo, 2)
        form.addRow("起始／位置", start_row)

        style_row = QHBoxLayout()
        self.font_size_spin = ModernSpinBox()
        self.font_size_spin.setRange(8, 48)
        self.font_size_spin.setSuffix(" pt")
        self.font_size_spin.setValue(12)
        self.margin_spin = ModernSpinBox()
        self.margin_spin.setRange(8, 200)
        self.margin_spin.setPrefix("邊距 ")
        self.margin_spin.setSuffix(" px")
        self.margin_spin.setValue(32)
        self.color_btn = QPushButton()
        self.color_btn.setFixedWidth(74)
        self.color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.color_btn.clicked.connect(self._pick_color)
        _style_color_pick_btn(self.color_btn, self.text_color)
        style_row.addWidget(self.font_size_spin, 1)
        style_row.addWidget(self.margin_spin, 1)
        style_row.addWidget(self.color_btn)
        form.addRow("字級／邊距", style_row)

        op_w, self.opacity_spin = _make_opacity_row(85, (50, 75, 100))
        form.addRow("不透明度", op_w)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("批次加入")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(self.text_color, self, "選擇頁碼顏色")
        if c.isValid():
            self.text_color = c
            _style_color_pick_btn(self.color_btn, c)

    def _validate_and_accept(self) -> None:
        if not parse_page_range(self.range_combo.currentData(), self.range_edit.text(), self.total_pages):
            QMessageBox.information(self, "提示", "指定的頁面範圍無效，請重新確認。")
            return
        self.accept()

    def get_config(self) -> dict:
        return {
            "pages": parse_page_range(self.range_combo.currentData(), self.range_edit.text(), self.total_pages),
            "format": self.format_combo.currentData(),
            "start_num": self.start_spin.value(),
            "position": self.pos_combo.currentData(),
            "font_size": self.font_size_spin.value(),
            "margin": self.margin_spin.value(),
            "color": QColor(self.text_color),
            "opacity": self.opacity_spin.value(),
        }


class BatchWatermarkDialog(QDialog):
    """批次於多頁加入文字或圖片浮水印（支援單一置中與滿版交錯平鋪）。"""

    def __init__(self, total_pages: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("批次加入浮水印")
        self.setMinimumWidth(440)
        self.total_pages = total_pages
        self.wm_color = QColor("#94A3B8")
        self.loaded_stamp: tuple[bytes, int, int] | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.tabs = QTabWidget()

        # 分頁 1：文字浮水印
        text_tab = QWidget()
        tf = QFormLayout(text_tab)
        tf.setSpacing(8)
        self.wm_text_edit = QLineEdit("僅供參考 CONFIDENTIAL")
        self.wm_text_edit.setStyleSheet(
            "QLineEdit { background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 6px; padding: 6px 8px; }"
            "QLineEdit:focus { border: 1.5px solid #4F46E5; background: #FFFFFF; }"
        )
        tf.addRow("浮水印文字", self.wm_text_edit)

        t_style = QHBoxLayout()
        self.wm_font_spin = ModernSpinBox()
        self.wm_font_spin.setRange(14, 160)
        self.wm_font_spin.setSuffix(" pt")
        self.wm_font_spin.setValue(42)
        self.wm_color_btn = QPushButton()
        self.wm_color_btn.setFixedWidth(82)
        self.wm_color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.wm_color_btn.clicked.connect(self._pick_color)
        _style_color_pick_btn(self.wm_color_btn, self.wm_color)
        t_style.addWidget(self.wm_font_spin, 1)
        t_style.addWidget(self.wm_color_btn)
        tf.addRow("字級／顏色", t_style)
        self.tabs.addTab(text_tab, "文字浮水印")

        # 分頁 2：圖片／SVG 浮水印
        img_tab = QWidget()
        iv = QVBoxLayout(img_tab)
        iv.setSpacing(8)
        img_row = QHBoxLayout()
        self.img_label = QLabel("尚未選擇圖片檔案 (PNG / SVG)")
        self.img_label.setStyleSheet("color: #64748B;")
        img_btn = QPushButton("選擇圖片...")
        img_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        img_btn.clicked.connect(self._choose_image)
        img_row.addWidget(self.img_label, 1)
        img_row.addWidget(img_btn)
        iv.addLayout(img_row)

        iw_row = QHBoxLayout()
        iw_row.addWidget(QLabel("單個寬度"))
        self.img_width_spin = ModernSpinBox()
        self.img_width_spin.setRange(40, 700)
        self.img_width_spin.setSuffix(" px")
        self.img_width_spin.setValue(220)
        iw_row.addWidget(self.img_width_spin, 1)
        iv.addLayout(iw_row)
        self.tabs.addTab(img_tab, "圖片／SVG 浮水印")

        layout.addWidget(self.tabs)

        # 共用設定：頁面範圍、排列方式、旋轉角度、不透明度
        common_form = QFormLayout()
        common_form.setSpacing(8)

        range_w, self.range_combo, self.range_edit = _make_range_selector(self.total_pages)
        common_form.addRow("套用頁面", range_w)

        mode_rot_row = QHBoxLayout()
        self.layout_combo = ModernComboBox()
        self.layout_combo.addItem("單一置中", "single")
        self.layout_combo.addItem("平鋪滿版（防盜用）", "tile")
        self.rot_spin = ModernSpinBox()
        self.rot_spin.setRange(-180, 180)
        self.rot_spin.setPrefix("角度 ")
        self.rot_spin.setSuffix("°")
        self.rot_spin.setValue(-35)
        mode_rot_row.addWidget(self.layout_combo, 2)
        mode_rot_row.addWidget(self.rot_spin, 1)
        common_form.addRow("排列／角度", mode_rot_row)

        op_w, self.opacity_spin = _make_opacity_row(20, (10, 20, 35, 50))
        common_form.addRow("不透明度", op_w)
        layout.addLayout(common_form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("批次加入")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(self.wm_color, self, "選擇浮水印顏色")
        if c.isValid():
            self.wm_color = c
            _style_color_pick_btn(self.wm_color_btn, c)

    def _choose_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "選擇浮水印圖片",
            "",
            "圖片與向量印章 (*.png *.svg *.jpg *.jpeg)",
        )
        if not path:
            return
        loaded = load_stamp_as_png(path)
        if not loaded:
            QMessageBox.critical(self, "錯誤", "無法載入此圖片或 SVG 檔案。")
            return
        self.loaded_stamp = loaded
        self.img_label.setText(os.path.basename(path))

    def _validate_and_accept(self) -> None:
        if self.tabs.currentIndex() == 0 and not self.wm_text_edit.text().strip():
            QMessageBox.information(self, "提示", "請輸入浮水印文字內容。")
            return
        if self.tabs.currentIndex() == 1 and not self.loaded_stamp:
            QMessageBox.information(self, "提示", "請先選擇浮水印圖片檔案。")
            return
        if not parse_page_range(self.range_combo.currentData(), self.range_edit.text(), self.total_pages):
            QMessageBox.information(self, "提示", "指定的頁面範圍無效，請重新確認。")
            return
        self.accept()

    def get_config(self) -> dict:
        return {
            "kind": "text" if self.tabs.currentIndex() == 0 else "image",
            "text": self.wm_text_edit.text().strip(),
            "font_size": self.wm_font_spin.value(),
            "color": QColor(self.wm_color),
            "stamp": self.loaded_stamp,
            "img_width": self.img_width_spin.value(),
            "pages": parse_page_range(self.range_combo.currentData(), self.range_edit.text(), self.total_pages),
            "layout": self.layout_combo.currentData(),
            "rotation": self.rot_spin.value(),
            "opacity": self.opacity_spin.value(),
        }
