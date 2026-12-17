"""PDF 編輯器程式進入點。"""

import sys
from PyQt6.QtWidgets import QApplication
from app_ui import MainWindow
from fa_icons import init_fa_fonts
from styles import PREMIUM_LIGHT_THEME


def main():
    app = QApplication(sys.argv)
    init_fa_fonts()
    app.setStyleSheet(PREMIUM_LIGHT_THEME)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
