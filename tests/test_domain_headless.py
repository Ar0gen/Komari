"""领域层不允许悄悄依赖 PyQt。specs/04 §5 硬校验。

任何未来的 PR 只要给 dialogue.py 加了 PyQt 依赖，这里立刻挂。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_dialogue_module_headless() -> None:
    """dialogue.py 能在没有 QApplication 的情况下 import 并使用。"""
    # 若 PyQt 已被别的测试载入，只要 QApplication 实例没起就算过
    if "PyQt6.QtWidgets" in sys.modules:
        from PyQt6.QtWidgets import QApplication

        assert QApplication.instance() is None, "本测要求在无 QApplication 时跑"

    from dialogue import DialogueBank

    bank = DialogueBank(lines={"greet": {"L0": ["嗯。"]}})
    assert bank.render("greet.L0") == "嗯。"


def test_assets_loader_module_headless() -> None:
    """assets_loader.py 同样不允许依赖 Qt。"""
    from assets_loader import load_lines

    # 缺文件降级，无异常
    result = load_lines(ROOT / "definitely-not-existing.yaml")
    assert isinstance(result, dict)


def test_dialogue_source_has_no_qt_imports() -> None:
    """静态检查 dialogue.py 源码里没有 PyQt 字样（比 runtime 检查更硬）。"""
    src = (ROOT / "dialogue.py").read_text(encoding="utf-8")
    forbidden = ("PyQt6", "QtWidgets", "QtGui", "QtCore")
    hits = [word for word in forbidden if word in src]
    assert not hits, f"dialogue.py 领域层不允许出现：{hits}"


def test_assets_loader_source_has_no_qt_imports() -> None:
    """静态检查 assets_loader.py 同样无 PyQt。"""
    src = (ROOT / "assets_loader.py").read_text(encoding="utf-8")
    forbidden = ("PyQt6", "QtWidgets", "QtGui", "QtCore")
    hits = [word for word in forbidden if word in src]
    assert not hits, f"assets_loader.py 数据层不允许出现：{hits}"
