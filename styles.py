"""極簡現代亮色介面樣式表（無外部圖片依賴，零廉價視覺）。"""

PREMIUM_LIGHT_THEME = """
/* 全域基礎設定 */
QMainWindow {
    background-color: #F8FAFC;
    color: #0F172A;
}

QWidget {
    font-family: 'Microsoft JhengHei UI', 'Segoe UI Variable', 'Segoe UI', sans-serif;
    font-size: 13px;
    color: #1E293B;
}

/* 頂部工具列 */
QToolBar {
    background-color: #FFFFFF;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    padding: 6px 12px;
    spacing: 4px;
}

QToolButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 8px;
    color: #475569;
    font-weight: 500;
}

QToolButton:hover {
    background-color: #F1F5F9;
    color: #1E293B;
}

QToolButton:checked {
    background-color: #EEF2FF;
    color: #3730A3;
    border: 1px solid #C7D2FE;
}

QToolButton:pressed {
    background-color: #E0E7FF;
}

QToolButton:disabled {
    color: #CBD5E1;
}

QToolBar::separator {
    background-color: #E2E8F0;
    width: 1px;
    margin: 5px 6px;
}

/* 縮放比例按鈕 */
QPushButton#ZoomResetBtn {
    background-color: transparent;
    color: #475569;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
    font-weight: 600;
    min-width: 52px;
}

QPushButton#ZoomResetBtn:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

/* 畫布檢視區 */
QGraphicsView {
    background-color: #E2E8F0;
    border: none;
}

/* 空白歡迎畫面 */
QWidget#EmptyStatePage {
    background-color: #F1F5F9;
}

QFrame#EmptyCard {
    background-color: #FFFFFF;
    border: 1.5px dashed #CBD5E1;
    border-radius: 14px;
}

QLabel#EmptyIcon {
    color: #94A3B8;
    background: transparent;
}

QLabel#EmptyTitle {
    font-size: 16px;
    font-weight: 600;
    color: #1E293B;
    background: transparent;
}

QLabel#EmptySubtitle {
    font-size: 13px;
    color: #64748B;
    background: transparent;
}

QPushButton#EmptyOpenBtn {
    background-color: #334155;
    color: #FFFFFF;
    border: none;
    border-radius: 7px;
    padding: 9px 22px;
    font-weight: 600;
    font-size: 13px;
}

QPushButton#EmptyOpenBtn:hover {
    background-color: #1E293B;
}

QPushButton#EmptyOpenBtn:pressed {
    background-color: #0F172A;
}

/* 左側頁面縮圖欄 */
QWidget#SidebarContainer {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}

QLabel#SidebarHeader {
    font-size: 12px;
    font-weight: 600;
    color: #64748B;
    padding: 10px 14px 6px 14px;
    background: transparent;
}

QLabel#PageCounter {
    font-size: 11px;
    color: #94A3B8;
    padding: 10px 14px 6px 0px;
    background: transparent;
}

QListWidget {
    background-color: #FFFFFF;
    border: none;
    outline: none;
    padding: 8px 10px;
}

QListWidget::item {
    background-color: #F8FAFC;
    padding: 8px;
    border-radius: 8px;
    color: #475569;
    margin-bottom: 8px;
    border: 1px solid #E2E8F0;
}

QListWidget::item:hover {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
}

QListWidget::item:selected {
    background-color: #EEF2FF;
    color: #3730A3;
    border: 1.5px solid #6366F1;
}

/* 分隔線 */
QSplitter::handle {
    background-color: #E2E8F0;
    width: 1px;
}

/* 右側屬性面板 */
QDockWidget {
    background-color: #FFFFFF;
    border-left: 1px solid #E2E8F0;
}

QDockWidget::title {
    background-color: #FFFFFF;
    padding: 10px 14px;
    border-bottom: 1px solid #E2E8F0;
    font-size: 12px;
    font-weight: 600;
    color: #475569;
}

QWidget#PropertiesPanel {
    background-color: #FFFFFF;
}

QLabel#PropModeBadge {
    background-color: #F1F5F9;
    color: #475569;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
}

QGroupBox {
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    margin-top: 16px;
    padding: 14px 10px 10px 10px;
    font-size: 12px;
    font-weight: 600;
    color: #475569;
    background-color: #FFFFFF;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 5px;
    background-color: #FFFFFF;
}

QLabel {
    color: #475569;
    background-color: transparent;
}

/* 表單輸入元件 */
QPushButton {
    background-color: #334155;
    border: none;
    color: #FFFFFF;
    padding: 7px 14px;
    border-radius: 6px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #1E293B;
}

QPushButton:pressed {
    background-color: #0F172A;
}

QSpinBox, QFontComboBox, QComboBox {
    background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    color: #0F172A;
    padding: 4px 8px;
    border-radius: 6px;
    min-height: 20px;
}

QSpinBox:hover, QFontComboBox:hover, QComboBox:hover {
    border: 1px solid #94A3B8;
    background-color: #FFFFFF;
}

QSpinBox:focus, QFontComboBox:focus, QComboBox:focus {
    border: 1.5px solid #4F46E5;
    background-color: #FFFFFF;
}

/* 現代扁平數值微調元件（無立體邊框） */
QFrame#ModernSpinBox {
    background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
}

QFrame#ModernSpinBox:hover {
    border: 1px solid #94A3B8;
    background-color: #FFFFFF;
}

QSpinBox#ModernSpinInner {
    background-color: transparent;
    border: none;
    padding: 0px 2px;
    min-height: 0px;
    color: #0F172A;
}

QToolButton#SpinStepBtn {
    background-color: transparent;
    border: none;
    border-radius: 3px;
    padding: 0px;
}

QToolButton#SpinStepBtn:hover {
    background-color: #E2E8F0;
}

QToolButton#SpinStepBtn:pressed {
    background-color: #CBD5E1;
}

/* 現代字型與通用下拉選單（移除原生立體下拉鈕） */
QFontComboBox#ModernFontCombo, QComboBox#ModernFontCombo {
    padding-right: 24px;
}

QFontComboBox#ModernFontCombo::drop-down, QComboBox#ModernFontCombo::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background: transparent;
}

QFontComboBox#ModernFontCombo::down-arrow, QComboBox#ModernFontCombo::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}

/* 現代核取方塊 */
QCheckBox {
    spacing: 6px;
    color: #475569;
    background: transparent;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #CBD5E1;
    background-color: #FFFFFF;
}

QCheckBox::indicator:hover {
    border: 1px solid #6366F1;
}

QCheckBox::indicator:checked {
    background-color: #4F46E5;
    border: 1px solid #4F46E5;
}

/* 頁面操作微型工具列 */
QFrame#PageOpsBar {
    background-color: #F8FAFC;
    border-top: 1px solid #E2E8F0;
    border-bottom: 1px solid #E2E8F0;
}

QToolButton#PageOpBtn {
    background-color: transparent;
    border: none;
    border-radius: 5px;
    padding: 5px;
}

QToolButton#PageOpBtn:hover {
    background-color: #E2E8F0;
}

QToolButton#PageOpBtn:pressed {
    background-color: #CBD5E1;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #E2E8F0;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #4F46E5;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1.5px solid #4F46E5;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

/* 底部操作提示條 */
QFrame#StatusStrip {
    background-color: #F8FAFC;
    border-top: 1px solid #E2E8F0;
}

QLabel#StatusHint {
    font-size: 11px;
    color: #64748B;
    background: transparent;
}

/* 底部置中頁尾（低調質感） */
QFrame#FooterBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
}

QPushButton#FbLinkBtn {
    background-color: transparent;
    border: none;
    color: #94A3B8;
    font-size: 11px;
    font-weight: 400;
    padding: 1px 6px;
}

QPushButton#FbLinkBtn:hover {
    color: #64748B;
    background-color: transparent;
}

QLabel#CopyrightLabel {
    color: #94A3B8;
    font-size: 11px;
    font-weight: 400;
    background: transparent;
}

/* 捲軸 */
QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #CBD5E1;
    min-height: 24px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: transparent;
    height: 8px;
    margin: 0px;
}

QScrollBar::handle:horizontal {
    background: #CBD5E1;
    min-width: 24px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: #94A3B8;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
"""
