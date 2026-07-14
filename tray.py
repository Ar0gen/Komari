"""UI 层：系统托盘图标、菜单与窗口显隐。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QObject
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon, QWidget


class TrayController(QObject):
    """托盘行为控制器；应用退出和设置窗口都从外部注入。"""

    def __init__(
        self,
        *,
        pet: QWidget,
        settings_window: QWidget,
        quit_fn: Callable[[], None],
        icon_path: Path,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._pet = pet
        self._settings_window = settings_window
        self._quit_fn = quit_fn

        self._tray = QSystemTrayIcon(QIcon(str(icon_path)), self)
        self._tray.setToolTip("小鞠知花")

        self._menu = QMenu()
        self._toggle_action = QAction(self)
        self._toggle_action.triggered.connect(self.toggle_pet)
        self._menu.addAction(self._toggle_action)

        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self.show_settings)
        self._menu.addAction(settings_action)

        self._menu.addSeparator()

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit)
        self._menu.addAction(quit_action)

        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(self.on_activated)
        self._sync_toggle_text()

    def show(self) -> None:
        self._sync_toggle_text()
        self._tray.show()

    def close(self) -> None:
        self._tray.hide()
        self._menu.close()

    def toggle_pet(self) -> None:
        if self._pet.isVisible():
            self._pet.hide()
        else:
            self._pet.show()
            self._pet.raise_()
            self._pet.activateWindow()
        self._sync_toggle_text()

    def show_settings(self) -> None:
        self._settings_window.show()
        self._settings_window.raise_()
        self._settings_window.activateWindow()

    def quit(self) -> None:
        self._tray.hide()
        self._quit_fn()

    def on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_pet()

    def _sync_toggle_text(self) -> None:
        self._toggle_action.setText("隐藏小鞠" if self._pet.isVisible() else "显示小鞠")
