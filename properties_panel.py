from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QSpinBox, 
                             QPushButton, QColorDialog, QSlider, QHBoxLayout, QGroupBox, QFontComboBox)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from locales import STRINGS

class PropertiesPanel(QWidget):
    propertyChanged = pyqtSignal(dict) # Emits {"color": QColor, "width": int, ...}

    def __init__(self):
        super().__init__()
        self.current_properties = {
            "color": QColor(255, 0, 0),
            "width": 2,
            "opacity": 255,
            "font_family": "Arial",
            "font_size": 12
        }
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        # Color Group
        color_group = QGroupBox(STRINGS["prop_appearance"])
        color_layout = QVBoxLayout()
        
        # Color Button
        self.color_btn = QPushButton()
        self.color_btn.setFixedHeight(30)
        self.color_btn.clicked.connect(self.choose_color)
        self.update_color_btn()
        color_layout.addWidget(QLabel(STRINGS["prop_color"] + ":"))
        color_layout.addWidget(self.color_btn)
        
        color_group.setLayout(color_layout)
        layout.addWidget(color_group)
        
        # Stroke Group
        stroke_group = QGroupBox(STRINGS["prop_stroke_size"])
        stroke_layout = QVBoxLayout()
        
        # Width/Size
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 100)
        self.width_spin.setValue(2)
        self.width_spin.valueChanged.connect(lambda v: self.emit_change("width", v))
        stroke_layout.addWidget(QLabel(STRINGS["prop_width_size"] + ":"))
        stroke_layout.addWidget(self.width_spin)
        
        stroke_group.setLayout(stroke_layout)
        layout.addWidget(stroke_group)
        
        # Text Group
        text_group = QGroupBox(STRINGS["prop_text"])
        text_layout = QVBoxLayout()
        
        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(lambda f: self.emit_change("font_family", f.family()))
        text_layout.addWidget(QLabel(STRINGS["prop_font"] + ":"))
        text_layout.addWidget(self.font_combo)
        
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 200)
        self.font_size_spin.setValue(12)
        self.font_size_spin.valueChanged.connect(lambda v: self.emit_change("font_size", v))
        text_layout.addWidget(QLabel(STRINGS["prop_size"] + ":"))
        text_layout.addWidget(self.font_size_spin)
        
        text_group.setLayout(text_layout)
        layout.addWidget(text_group)
        
        # Geometry Group
        self.geo_group = QGroupBox(STRINGS["prop_geometry"])
        geo_layout = QVBoxLayout()
        
        self.x_spin = QSpinBox()
        self.x_spin.setRange(-10000, 10000)
        self.x_spin.setPrefix("X: ")
        self.x_spin.valueChanged.connect(lambda v: self.emit_change("x", v))
        geo_layout.addWidget(self.x_spin)
        
        self.y_spin = QSpinBox()
        self.y_spin.setRange(-10000, 10000)
        self.y_spin.setPrefix("Y: ")
        self.y_spin.valueChanged.connect(lambda v: self.emit_change("y", v))
        geo_layout.addWidget(self.y_spin)
        
        self.w_spin = QSpinBox()
        self.w_spin.setRange(1, 10000)
        self.w_spin.setPrefix("W: ")
        self.w_spin.valueChanged.connect(lambda v: self.emit_change("w", v))
        geo_layout.addWidget(self.w_spin)
        
        self.h_spin = QSpinBox()
        self.h_spin.setRange(1, 10000)
        self.h_spin.setPrefix("H: ")
        self.h_spin.valueChanged.connect(lambda v: self.emit_change("h", v))
        geo_layout.addWidget(self.h_spin)
        
        self.geo_group.setLayout(geo_layout)
        layout.addWidget(self.geo_group)
        
        layout.addStretch()

    def update_color_btn(self):
        c = self.current_properties["color"]
        text_color = "black" if c.lightness() > 128 else "white"
        self.color_btn.setStyleSheet(f"background-color: {c.name()}; color: {text_color}; border: 1px solid #555;")
        self.color_btn.setText(c.name())

    def choose_color(self):
        color = QColorDialog.getColor(self.current_properties["color"], self, "Select Color")
        if color.isValid():
            self.emit_change("color", color)

    def emit_change(self, key, value):
        self.current_properties[key] = value
        if key == "color":
            self.update_color_btn()
        self.propertyChanged.emit({key: value})

    def set_properties(self, props):
        """Called when selection changes to update UI"""
        self.blockSignals(True) # Avoid loops (Panel signals)
        
        # Block child signals to prevent internal logic execution (lambdas)
        self.width_spin.blockSignals(True)
        self.font_combo.blockSignals(True)
        self.font_size_spin.blockSignals(True)
        self.x_spin.blockSignals(True)
        self.y_spin.blockSignals(True)
        self.w_spin.blockSignals(True)
        self.h_spin.blockSignals(True)
        
        # Show/Hide Geometry based on selection (Defaults don't have geometry)
        has_geometry = "x" in props
        self.geo_group.setVisible(has_geometry)
        
        if "color" in props:
            self.current_properties["color"] = props["color"]
            self.update_color_btn()
            
        if "width" in props:
            self.current_properties["width"] = props["width"]
            self.width_spin.setValue(props["width"])
            
        if "font_family" in props:
            self.font_combo.setCurrentFont(QFont(props["font_family"]))
            
        if "font_size" in props:
            self.font_size_spin.setValue(props["font_size"])
            
        # Geometry
        if has_geometry:
            self.x_spin.setValue(int(props["x"]))
            self.y_spin.setValue(int(props["y"]))
            
            if "w" in props:
                self.w_spin.setValue(int(props["w"]))
                self.w_spin.setEnabled(True)
                self.h_spin.setValue(int(props["h"]))
                self.h_spin.setEnabled(True)
            else:
                self.w_spin.setEnabled(False)
                self.h_spin.setEnabled(False)
        
        # Unblock child signals
        self.width_spin.blockSignals(False)
        self.font_combo.blockSignals(False)
        self.font_size_spin.blockSignals(False)
        self.x_spin.blockSignals(False)
        self.y_spin.blockSignals(False)
        self.w_spin.blockSignals(False)
        self.h_spin.blockSignals(False)

        self.blockSignals(False)
        self.setEnabled(True) # Always enabled now

    def clear_properties(self):
        # Switch to "Default Settings" mode. 
        # Ideally, we should receive current default settings here.
        # For now, just keep UI enabled but hide geometry.
        self.geo_group.setVisible(False)
        self.setEnabled(True)
