import sys
from PyQt6.QtWidgets import QApplication
from app_ui import MainWindow
from styles import PREMIUM_LIGHT_THEME

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(PREMIUM_LIGHT_THEME)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
