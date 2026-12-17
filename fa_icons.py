"""輕量級 Font Awesome 6 向量字型圖示模組（僅載入精簡子集，零外部依賴）。"""

import os
import sys
from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap


# Font Awesome 6 字元碼對照表
SOLID_GLYPHS = {
    "folder-open": "\uf07c",
    "file-export": "\uf56e",
    "undo": "\uf2ea",
    "redo": "\uf2f9",
    "copy": "\uf0c5",
    "paste": "\uf0ea",
    "select": "\uf245",
    "hand": "\uf256",
    "pen": "\uf304",
    "highlighter": "\uf591",
    "font": "\uf031",
    "square": "\uf0c8",
    "circle": "\uf111",
    "trash": "\uf2ed",
    "flip-h": "\uf07e",
    "flip-v": "\uf07d",
    "zoom-in": "\uf00e",
    "zoom-out": "\uf010",
    "fit": "\uf065",
    "file-pdf": "\uf1c1",
    "sliders": "\uf1de",
    "prev": "\uf053",
    "next": "\uf054",
    "close": "\uf00d",
    "check": "\uf00c",
    "minus": "\uf068",
    "plus": "\u002b",
    "line": "\uf715",
    "arrow": "\uf178",
    "curve": "\uf55b",
    "chevron-up": "\uf077",
    "chevron-down": "\uf078",
    "page-add": "\ue494",
    "clone": "\uf24d",
    "rotate": "\uf2f1",
    "image": "\uf03e",
    "stamp": "\uf5bf",
    "align-left": "\uf036",
    "align-center": "\uf037",
    "align-right": "\uf038",
    "text-block": "\uf1dd",
}

REGULAR_GLYPHS = {
    "square": "\uf0c8",
    "circle": "\uf111",
    "file-pdf": "\uf1c1",
    "folder-open": "\uf07c",
    "copy": "\uf0c5",
    "trash": "\uf2ed",
    "hand": "\uf256",
    "clone": "\uf24d",
    "file": "\uf15b",
    "square-plus": "\uf0fe",
    "image": "\uf03e",
    "note": "\uf249",
}

BRANDS_GLYPHS = {
    "facebook": "\uf09a",
    "facebook-f": "\uf39e",
    "square-facebook": "\uf082",
}

_FONT_FAMILIES = {}
_INITIALIZED = False


def _resource_path(relative_path: str) -> str:
    """取得開發環境或 PyInstaller 單檔封裝後的資源路徑。"""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, relative_path)


def init_fa_fonts() -> None:
    """載入精簡版 Font Awesome 6 字型檔至 Qt 字型資料庫。"""
    global _INITIALIZED
    if _INITIALIZED:
        return

    mapping = {
        "solid": "assets/fa6-solid.ttf",
        "regular": "assets/fa6-regular.ttf",
        "brands": "assets/fa6-brands.ttf",
    }
    for style, rel_path in mapping.items():
        full_path = _resource_path(rel_path)
        if os.path.exists(full_path):
            font_id = QFontDatabase.addApplicationFont(full_path)
            if font_id != -1:
                families = QFontDatabase.applicationFontFamilies(font_id)
                if families:
                    _FONT_FAMILIES[style] = families[0]

    _INITIALIZED = True


def get_glyph(name: str, style: str = "solid") -> str:
    """依圖示名稱與風格取得對應的 Unicode 字元。"""
    if style == "brands":
        return BRANDS_GLYPHS.get(name, "")
    if style == "regular":
        return REGULAR_GLYPHS.get(name, SOLID_GLYPHS.get(name, ""))
    return SOLID_GLYPHS.get(name, "")


def get_fa_font(style: str = "solid", pixel_size: int = 14) -> QFont:
    """回傳指定風格與像素大小的 Font Awesome QFont 物件。"""
    init_fa_fonts()
    family = _FONT_FAMILIES.get(style, "")
    font = QFont(family) if family else QFont()
    font.setPixelSize(pixel_size)
    if style == "solid":
        font.setWeight(QFont.Weight.Black)
    else:
        font.setWeight(QFont.Weight.Normal)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def _render_pixmap(glyph: str, style: str, color: str, size: int) -> QPixmap:
    """以 2x 高解析度繪製單色 Font Awesome 向量字型成 QPixmap。"""
    dpr = 2
    px_size = size * dpr
    pixmap = QPixmap(px_size, px_size)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setPen(QColor(color))

    # 預留些微內距避免高寬圖示邊緣被裁切
    font = get_fa_font(style=style, pixel_size=int(size * 0.82))
    painter.setFont(font)
    painter.drawText(QRect(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    return pixmap


def fa_icon(
    name: str,
    color: str = "#475569",
    active_color: str = "#3730A3",
    disabled_color: str = "#CBD5E1",
    size: int = 16,
    style: str = "solid",
) -> QIcon:
    """建立支援一般、選取/啟用與停用狀態的 Font Awesome QIcon。"""
    init_fa_fonts()
    glyph = get_glyph(name, style=style)
    icon = QIcon()
    if not glyph:
        return icon

    normal_pm = _render_pixmap(glyph, style, color, size)
    active_pm = _render_pixmap(glyph, style, active_color, size)
    disabled_pm = _render_pixmap(glyph, style, disabled_color, size)

    icon.addPixmap(normal_pm, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(active_pm, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(active_pm, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(active_pm, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(active_pm, QIcon.Mode.Selected, QIcon.State.Off)
    icon.addPixmap(active_pm, QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(disabled_pm, QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(disabled_pm, QIcon.Mode.Disabled, QIcon.State.On)
    return icon
