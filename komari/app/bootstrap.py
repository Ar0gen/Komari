"""桌宠入口 · v0.2 集成装配。

装配顺序对齐 specs/04-architecture.md §1.3 依赖注入：
    config → assets_loader → dialogue → scheduler → harassment → pet

副作用集中在这一层（04 §3）：QApplication / logging / 建 data/ 目录 /
读时钟 / 装 pynput 全局 hook。所有下层模块通过参数注入拿到需要的东西，
自己不去碰 IO / 时钟 / 全局状态。
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from komari.domain.dialogue import DialogueBank
from komari.domain.harassment import HarassmentTracker
from komari.domain.scheduler import Scheduler
from komari.infrastructure.assets_loader import load_lines
from komari.infrastructure.config import Config, load_config, save_config
from komari.ui.nickname_dialog import DEFAULT_NICKNAME, ask_nickname
from komari.ui.pet import Pet
from komari.ui.settings_window import SettingsWindow
from komari.ui.tray import TrayController

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
ASSETS_DIR = ROOT / "assets"
CONFIG_PATH = DATA_DIR / "config.json"
LINES_PATH = ASSETS_DIR / "lines.yaml"
TRAY_ICON_PATH = ASSETS_DIR / "sprites" / "idle.png"

TICK_INTERVAL_MS = 1000  # scheduler.tick() 每秒喂一次（02 §9 不允许 <500ms）


def configure_application_for_tray(app: QApplication) -> None:
    """托盘常驻：关闭最后一个窗口不等于退出应用。"""
    app.setQuitOnLastWindowClosed(False)


def build_pet(
    *,
    config: Config,
    lines_path: Path,
    now_fn: Callable[[], datetime] = datetime.now,
    parent: QWidget | None = None,
) -> tuple[Pet, Scheduler, HarassmentTracker]:
    """装配对象图；抽成纯函数便于 test_main_wiring 直接测。

    Returns:
        (pet, scheduler, tracker) —— 后两个返回是为了 main() 里挂 QTimer 和
        全局键鼠 hook 时能拿到引用；不然它们会被 GC 回收（Qt 对象树只保 pet）。
    """
    lines = load_lines(lines_path)
    bank = DialogueBank(lines)
    scheduler = Scheduler(now_fn, parent=parent)
    tracker = HarassmentTracker(now_fn, parent=parent)
    pet = Pet(
        bank=bank,
        scheduler=scheduler,
        tracker=tracker,
        config=config,
        nickname=config.user_nickname,
        parent=parent,
    )
    return pet, scheduler, tracker


def ensure_config(path: Path) -> Config:
    """首次启动检测：文件不存在 → 弹昵称输入 → 落盘。"""
    if path.exists():
        return load_config(path)
    logger.info("首次启动，弹昵称输入框")
    nickname = ask_nickname()
    cfg = Config(user_nickname=nickname or DEFAULT_NICKNAME)
    path.parent.mkdir(parents=True, exist_ok=True)
    save_config(path, cfg)
    return cfg


def install_global_activity_hook(scheduler: Scheduler) -> object | None:
    """挂 pynput 全局键鼠 hook，让"用户在别的窗口敲代码"也能重置 idle。

    Returns:
        listener 元组（防 GC）；探测失败时返回 None，静默降级到
        "只有戳桌宠才算 activity"（v0.2 承诺 Windows，装不上或起不来时不崩）。
    """
    try:
        from pynput import keyboard, mouse
    except ImportError:
        logger.warning("pynput 未安装，跳过全局键鼠 hook（idle 检测降级为仅桌宠内交互）")
        return None

    def _on_activity(*_: object) -> None:
        scheduler.on_user_activity()

    try:
        kl = keyboard.Listener(on_press=_on_activity)
        ml = mouse.Listener(on_move=_on_activity, on_click=_on_activity, on_scroll=_on_activity)
        kl.start()
        ml.start()
    except Exception as exc:  # noqa: BLE001 - pynput 起 hook 的失败原因很多，一律降级
        logger.warning("pynput hook 启动失败：%s；idle 检测降级为仅桌宠内交互", exc)
        return None

    return (kl, ml)


def install_system_tray(
    *,
    app: QApplication,
    pet: QWidget,
    config: Config,
    config_path: Path,
    icon_path: Path,
    is_available: Callable[[], bool] = QSystemTrayIcon.isSystemTrayAvailable,
) -> TrayController | None:
    """装配系统托盘；平台不支持时只降级，不影响桌宠主窗口。"""
    if not is_available():
        logger.warning("系统托盘不可用，跳过托盘功能")
        return None

    configure_application_for_tray(app)
    settings = SettingsWindow(
        config=config,
        save_fn=lambda updated: save_config(config_path, updated),
    )
    controller = TrayController(
        pet=pet,
        settings_window=settings,
        quit_fn=app.quit,
        icon_path=icon_path,
    )
    controller.show()
    return controller


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    app = QApplication(sys.argv)

    config = ensure_config(CONFIG_PATH)
    logger.info(
        "config loaded: nickname=%r deep=%s muted=%s",
        config.user_nickname,
        config.deep_mode,
        config.muted,
    )

    pet, scheduler, tracker = build_pet(
        config=config,
        lines_path=LINES_PATH,
        now_fn=datetime.now,
    )
    pet.quit_selected.connect(app.quit)
    # tracker 已挂到 pet 的 signal，但没进 Qt 对象树；显式保引用防 GC。
    pet._tracker_ref = tracker  # type: ignore[attr-defined]

    # 每秒喂 scheduler.tick()（04 §3.2 时钟从应用层驱动）
    tick_timer = QTimer(pet)
    tick_timer.timeout.connect(scheduler.tick)
    tick_timer.start(TICK_INTERVAL_MS)

    # 全局键鼠 hook（探测失败时静默降级）
    activity_hook = install_global_activity_hook(scheduler)
    if activity_hook is not None:
        pet._activity_hook_ref = activity_hook  # type: ignore[attr-defined]

    pet.show()

    tray_controller = install_system_tray(
        app=app,
        pet=pet,
        config=config,
        config_path=CONFIG_PATH,
        icon_path=TRAY_ICON_PATH,
    )
    if tray_controller is not None:
        pet._tray_controller_ref = tray_controller  # type: ignore[attr-defined]

    sys.exit(app.exec())
