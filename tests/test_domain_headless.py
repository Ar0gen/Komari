"""领域层不允许悄悄依赖 PyQt。specs/04 §5 硬校验。

任何未来的 PR 只要给 dialogue.py 加了 PyQt 依赖，这里立刻挂。

例外：Scheduler 需要继承 QObject 才能发 signal（§5 明文允许），
所以对 scheduler.py 只封 QtWidgets/QtGui，不封 QtCore。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

# dialogue.py / assets_loader.py 是"纯领域/纯数据"，PyQt 一点都不能沾
FORBIDDEN_ALL_QT = ("PyQt6", "QtWidgets", "QtGui", "QtCore")
# scheduler.py 是"领域层但需要 QObject/signal"，只封 UI 相关子模块
FORBIDDEN_UI_QT = ("QtWidgets", "QtGui")


def test_dialogue_module_headless() -> None:
    """dialogue.py 能在没有 QApplication 的情况下 import 并使用。"""
    # 若 PyQt 已被别的测试载入，只要 QApplication 实例没起就算过
    if "PyQt6.QtWidgets" in sys.modules:
        from PyQt6.QtWidgets import QApplication

        assert QApplication.instance() is None, "本测要求在无 QApplication 时跑"

    from komari.domain.dialogue import DialogueBank

    bank = DialogueBank(lines={"greet": {"L0": ["嗯。"]}})
    assert bank.render("greet.L0") == "嗯。"


def test_assets_loader_module_headless() -> None:
    """assets_loader.py 同样不允许依赖 Qt。"""
    from komari.infrastructure.assets_loader import load_lines

    # 缺文件降级，无异常
    result = load_lines(ROOT / "definitely-not-existing.yaml")
    assert isinstance(result, dict)


def test_scheduler_module_headless() -> None:
    """scheduler.py 能在没有 QApplication 的情况下 import 并构造 + tick。

    §5 明文允许 Scheduler 继承 QObject 发 signal，QObject 不需要 QApplication 实例。
    """
    if "PyQt6.QtWidgets" in sys.modules:
        from PyQt6.QtWidgets import QApplication

        assert QApplication.instance() is None, "本测要求在无 QApplication 时跑"

    from datetime import datetime

    from komari.domain.scheduler import Scheduler

    now = datetime(2026, 7, 13, 14, 0, 0)
    sched = Scheduler(lambda: now)
    sched.tick()  # 不该 raise，不该崩


def test_harassment_module_headless() -> None:
    """harassment.py 同样是 §5 例外：继承 QObject 允许，但 QWidget 不允许。"""
    if "PyQt6.QtWidgets" in sys.modules:
        from PyQt6.QtWidgets import QApplication

        assert QApplication.instance() is None, "本测要求在无 QApplication 时跑"

    from datetime import datetime

    from komari.domain.harassment import HarassmentTracker

    now = datetime(2026, 7, 13, 14, 0, 0)
    tracker = HarassmentTracker(lambda: now)
    tracker.on_poke()  # 不该 raise，不该崩
    assert tracker.is_hidden() is False


def test_config_module_headless() -> None:
    """config.py 是数据层，PyQt 一点都不能沾（比 scheduler/harassment 更严）。"""
    from komari.infrastructure.config import Config, load_config

    # 缺文件降级，无异常，也不需要 QApplication
    cfg = load_config(ROOT / "definitely-not-existing.json")
    assert isinstance(cfg, Config)


def test_dialogue_source_has_no_qt_imports() -> None:
    """静态检查 dialogue.py 源码里没有 PyQt 字样（比 runtime 检查更硬）。"""
    src = (ROOT / "komari" / "domain" / "dialogue.py").read_text(encoding="utf-8")
    hits = [word for word in FORBIDDEN_ALL_QT if word in src]
    assert not hits, f"dialogue.py 领域层不允许出现：{hits}"


def test_assets_loader_source_has_no_qt_imports() -> None:
    """静态检查 assets_loader.py 同样无 PyQt。"""
    src = (ROOT / "komari" / "infrastructure" / "assets_loader.py").read_text(encoding="utf-8")
    hits = [word for word in FORBIDDEN_ALL_QT if word in src]
    assert not hits, f"assets_loader.py 数据层不允许出现：{hits}"


def test_scheduler_source_has_no_ui_qt() -> None:
    """静态检查 scheduler.py 源码里没有 UI 层 Qt 字样（QtCore 允许，§5 例外）。"""
    src = (ROOT / "komari" / "domain" / "scheduler.py").read_text(encoding="utf-8")
    hits = [word for word in FORBIDDEN_UI_QT if word in src]
    assert not hits, f"scheduler.py 领域层不允许出现 UI Qt：{hits}"


def test_harassment_source_has_no_ui_qt() -> None:
    """静态检查 harassment.py 同样只封 UI 层 Qt（QtCore 允许，§5 例外）。"""
    src = (ROOT / "komari" / "domain" / "harassment.py").read_text(encoding="utf-8")
    hits = [word for word in FORBIDDEN_UI_QT if word in src]
    assert not hits, f"harassment.py 领域层不允许出现 UI Qt：{hits}"


def test_config_source_has_no_qt_imports() -> None:
    """静态检查 config.py 数据层，PyQt 一点都不能沾。"""
    src = (ROOT / "komari" / "infrastructure" / "config.py").read_text(encoding="utf-8")
    hits = [word for word in FORBIDDEN_ALL_QT if word in src]
    assert not hits, f"config.py 数据层不允许出现：{hits}"
