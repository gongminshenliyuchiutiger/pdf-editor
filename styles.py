PREMIUM_LIGHT_THEME = """
/* Global Application Styles */
QMainWindow {
    background-color: #F8F9FA;
    color: #1F2937;
}

QWidget {
    font-family: 'Segoe UI Variable', 'Segoe UI', 'Roboto', 'Helvetica Neue', sans-serif;
    font-size: 14px;
    color: #1F2937;
    background-color: #F8F9FA; 
}

/* Graphics View */
QGraphicsView {
    background-color: #E5E7EB;
    border: none;
}


/* Toolbar Styling */
QToolBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E5E7EB;
    padding: 10px 16px;
    spacing: 12px;
}

QToolButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 14px;
    color: #4B5563; /* Gray-600 */
    font-weight: 500;
}

QToolButton:hover {
    background-color: #F9FAFB;
    color: #4F46E5; /* Indigo-600 */
    border: 1px solid #E5E7EB;
}

QToolButton:checked {
    background-color: #EEF2FF; /* Indigo-50 */
    color: #4F46E5;
    border: 1px solid #C7D2FE; /* Indigo-200 */
}

QToolButton:pressed {
    background-color: #E0E7FF;
}

QToolBar::separator {
    background-color: #E5E7EB;
    width: 1px;
    margin: 4px 8px;
}

/* Sidebar Styling */
QListWidget {
    background-color: #FFFFFF;
    border-right: 1px solid #E5E7EB;
    outline: none;
    padding: 12px;
}

QListWidget::item {
    background-color: #FFFFFF;
    padding: 12px;
    border-radius: 8px;
    color: #374151;
    margin-bottom: 8px;
    border: 1px solid #F3F4F6;
}

QListWidget::item:hover {
    background-color: #F9FAFB;
    border: 1px solid #E5E7EB;
}

QListWidget::item:selected {
    background-color: #EEF2FF;
    color: #4F46E5;
    border: 1px solid #6366F1; /* Indigo-500 */
}

/* Splitter */
QSplitter::handle {
    background-color: #E5E7EB;
    width: 1px;
}

/* Dock Widget & Panels */
QDockWidget {
    titlebar-close-icon: url(close.png);
    titlebar-normal-icon: url(float.png);
}

QDockWidget::title {
    background-color: #FFFFFF;
    padding: 12px; 
    border-bottom: 1px solid #E5E7EB;
    font-weight: 600;
    color: #111827; /* Gray-900 */
}

QWidget#PropertiesPanel {
     background-color: #FFFFFF;
}

QGroupBox {
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    margin-top: 24px;
    padding-top: 20px;
    padding-bottom: 12px;
    padding-left: 12px;
    padding-right: 12px;
    font-weight: 600;
    color: #4F46E5;
    background-color: #FFFFFF;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 4px;
    background-color: transparent; /* Fix color block */
}

/* Form Controls */
QLabel {
    color: #4B5563;
    font-weight: 500;
    background-color: transparent; /* Fix color block */
}

QPushButton {
    background-color: #4F46E5;
    border: none;
    color: #ffffff;
    padding: 8px 16px;
    border-radius: 6px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #4338CA; /* Indigo-700 */
}

QPushButton:pressed {
    background-color: #3730A3;
}

QSpinBox, QFontComboBox, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #D1D5DB;
    color: #1F2937;
    padding: 6px;
    border-radius: 6px;
    min-height: 20px;
}

QSpinBox::up-button, QSpinBox::down-button {
    border: none;
    background: transparent;
    width: 16px;
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: #F3F4F6;
    border-radius: 2px;
}

QSpinBox:hover, QFontComboBox:hover, QComboBox:hover {
    border: 1px solid #4F46E5;
}

QSpinBox:focus, QFontComboBox:focus, QComboBox:focus {
    border: 2px solid #4F46E5;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox::down-arrow {
    image: url(down_arrow.png); /* Using default arrow usually fine if no image */
    width: 12px;
    height: 12px;
}

/* Status Bar */
QStatusBar {
    background-color: #FFFFFF;
    color: #6B7280;
    border-top: 1px solid #E5E7EB;
}

QScrollBar:vertical {
    border: none;
    background: #F3F4F6;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #D1D5DB;
    min-height: 20px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #9CA3AF;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""
