"""桌宠 MVP 入口。"""

import sys

from PyQt6.QtWidgets import QApplication

from pet import Pet


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    pet = Pet()
    pet.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
