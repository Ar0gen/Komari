"""PR-10 系统托盘与设置窗口行为契约。"""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

_HAS_QT = True
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    _HAS_QT = False

pytestmark = pytest.mark.skipif(not _HAS_QT, reason="PyQt6 未装，跳过托盘 UI 测试")

ROOT = Path(__file__).parent.parent
IDLE_ICON = ROOT / "assets" / "sprites" / "idle.png"

if TYPE_CHECKING:
    from komari.ui.settings_window import SettingsWindow


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv or ["test"])
    assert isinstance(app, QApplication)
    return app


@pytest.fixture
def settings_window(qapp: QApplication) -> Iterator[SettingsWindow]:
    from komari.infrastructure.config import Config
    from komari.ui.settings_window import SettingsWindow

    window = SettingsWindow(config=Config(user_nickname="温水"), save_fn=lambda _cfg: None)
    yield window
    window.close()


def test_settings_window_initializes_supported_fields(qapp: QApplication) -> None:
    from PyQt6.QtCore import QObject

    from komari.infrastructure.config import Config
    from komari.ui.settings_window import SettingsWindow

    config = Config(
        user_nickname="温水",
        deep_mode=True,
        muted=True,
        allow_lewd_jokes=True,
        harassment_enabled=True,
    )
    window = SettingsWindow(config=config, save_fn=lambda _cfg: None)
    try:
        assert window._nickname_edit.text() == "温水"
        assert window._deep_mode.isChecked() is True
        assert window._muted.isChecked() is True
        assert window._allow_lewd_jokes.isChecked() is True
        assert (
            "harass"
            not in " ".join(child.objectName() for child in window.findChildren(QObject)).lower()
        )
    finally:
        window.close()


def test_settings_save_builds_new_config_and_preserves_hidden_field(
    qapp: QApplication,
) -> None:
    from PyQt6.QtWidgets import QDialogButtonBox

    from komari.infrastructure.config import Config
    from komari.ui.settings_window import SettingsWindow

    saved: list[Config] = []
    original = Config(user_nickname="旧称呼", harassment_enabled=True)
    window = SettingsWindow(config=original, save_fn=saved.append)
    try:
        window._nickname_edit.setText("  新称呼  ")
        window._deep_mode.setChecked(True)
        window._muted.setChecked(True)
        window._allow_lewd_jokes.setChecked(True)

        save_button = window._buttons.button(QDialogButtonBox.StandardButton.Save)
        assert save_button is not None
        save_button.click()

        assert saved == [
            Config(
                user_nickname="新称呼",
                deep_mode=True,
                muted=True,
                allow_lewd_jokes=True,
                harassment_enabled=True,
            )
        ]
        assert window._status.text() == "已保存，重启后生效"
    finally:
        window.close()


def test_settings_empty_nickname_uses_default(qapp: QApplication) -> None:
    from PyQt6.QtWidgets import QDialogButtonBox

    from komari.infrastructure.config import Config
    from komari.ui.settings_window import SettingsWindow

    saved: list[Config] = []
    window = SettingsWindow(config=Config(user_nickname="旧称呼"), save_fn=saved.append)
    try:
        window._nickname_edit.setText("   ")
        save_button = window._buttons.button(QDialogButtonBox.StandardButton.Save)
        assert save_button is not None
        save_button.click()
        assert saved[0].user_nickname == Config().user_nickname
    finally:
        window.close()


def test_settings_cancel_does_not_save(qapp: QApplication) -> None:
    from PyQt6.QtWidgets import QDialogButtonBox

    from komari.infrastructure.config import Config
    from komari.ui.settings_window import SettingsWindow

    saved: list[Config] = []
    window = SettingsWindow(config=Config(), save_fn=saved.append)
    window.show()
    cancel_button = window._buttons.button(QDialogButtonBox.StandardButton.Cancel)
    assert cancel_button is not None
    cancel_button.click()

    assert saved == []
    assert window.isHidden()


def test_tray_toggle_updates_pet_visibility_and_action_text(
    qapp: QApplication, settings_window: SettingsWindow
) -> None:
    from PyQt6.QtWidgets import QWidget

    from komari.ui.tray import TrayController

    pet = QWidget()
    pet.show()
    controller = TrayController(
        pet=pet,
        settings_window=settings_window,
        quit_fn=lambda: None,
        icon_path=IDLE_ICON,
    )
    try:
        controller.toggle_pet()
        assert pet.isHidden()
        assert controller._toggle_action.text() == "显示小鞠"

        controller.toggle_pet()
        assert pet.isVisible()
        assert controller._toggle_action.text() == "隐藏小鞠"
    finally:
        controller.close()
        pet.close()


def test_tray_single_click_toggles_but_other_activation_does_not(
    qapp: QApplication, settings_window: SettingsWindow
) -> None:
    from PyQt6.QtWidgets import QSystemTrayIcon, QWidget

    from komari.ui.tray import TrayController

    pet = QWidget()
    pet.show()
    controller = TrayController(
        pet=pet,
        settings_window=settings_window,
        quit_fn=lambda: None,
        icon_path=IDLE_ICON,
    )
    try:
        controller.on_activated(QSystemTrayIcon.ActivationReason.DoubleClick)
        assert pet.isVisible()

        controller.on_activated(QSystemTrayIcon.ActivationReason.Trigger)
        assert pet.isHidden()
    finally:
        controller.close()
        pet.close()


def test_tray_reuses_injected_settings_window(
    qapp: QApplication, settings_window: SettingsWindow
) -> None:
    from PyQt6.QtWidgets import QWidget

    from komari.ui.tray import TrayController

    pet = QWidget()
    controller = TrayController(
        pet=pet,
        settings_window=settings_window,
        quit_fn=lambda: None,
        icon_path=IDLE_ICON,
    )
    try:
        first_id = id(settings_window)
        controller.show_settings()
        controller.show_settings()
        assert id(controller._settings_window) == first_id
        assert settings_window.isVisible()
    finally:
        controller.close()
        pet.close()


def test_tray_quit_hides_icon_and_calls_injected_callback(
    qapp: QApplication, settings_window: SettingsWindow
) -> None:
    from PyQt6.QtWidgets import QWidget

    from komari.ui.tray import TrayController

    calls: list[None] = []
    pet = QWidget()
    controller = TrayController(
        pet=pet,
        settings_window=settings_window,
        quit_fn=lambda: calls.append(None),
        icon_path=IDLE_ICON,
    )
    try:
        controller.quit()
        assert calls == [None]
        assert controller._tray.isVisible() is False
    finally:
        controller.close()
        pet.close()


def test_unavailable_system_tray_degrades_without_controller(
    qapp: QApplication,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from PyQt6.QtWidgets import QWidget

    from komari.app.bootstrap import install_system_tray
    from komari.infrastructure.config import Config

    caplog.set_level(logging.WARNING, logger="komari.app.bootstrap")
    pet = QWidget()
    qapp.setQuitOnLastWindowClosed(True)
    try:
        controller = install_system_tray(
            app=qapp,
            pet=pet,
            config=Config(),
            config_path=tmp_path / "config.json",
            icon_path=IDLE_ICON,
            is_available=lambda: False,
        )
        assert controller is None
        assert qapp.quitOnLastWindowClosed() is True
        assert any("系统托盘不可用" in record.message for record in caplog.records)
    finally:
        qapp.setQuitOnLastWindowClosed(True)
        pet.close()


def test_available_system_tray_enables_tray_application_lifetime(
    qapp: QApplication,
    tmp_path: Path,
) -> None:
    from PyQt6.QtWidgets import QWidget

    from komari.app.bootstrap import install_system_tray
    from komari.infrastructure.config import Config

    pet = QWidget()
    qapp.setQuitOnLastWindowClosed(True)
    controller = None
    try:
        controller = install_system_tray(
            app=qapp,
            pet=pet,
            config=Config(),
            config_path=tmp_path / "config.json",
            icon_path=IDLE_ICON,
            is_available=lambda: True,
        )
        assert controller is not None
        assert qapp.quitOnLastWindowClosed() is False
    finally:
        if controller is not None:
            controller.close()
        qapp.setQuitOnLastWindowClosed(True)
        pet.close()


def test_tray_application_lifetime_ignores_last_window_close(
    qapp: QApplication,
) -> None:
    from komari.app.bootstrap import configure_application_for_tray

    qapp.setQuitOnLastWindowClosed(True)
    try:
        configure_application_for_tray(qapp)
        assert qapp.quitOnLastWindowClosed() is False
    finally:
        qapp.setQuitOnLastWindowClosed(True)
