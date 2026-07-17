"""main.py 装配纯函数的单测。

冒烟测已经覆盖 build_pet 的运行时行为；本文件专门测 ensure_config /
build_pet 的**返回契约**（类型、字段、连接关系）便于 spec 漂移时早发现。
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest

_HAS_QT = True
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    _HAS_QT = False

pytestmark = pytest.mark.skipif(not _HAS_QT, reason="PyQt6 未装，跳过装配测")

ROOT = Path(__file__).parent.parent
ASSETS_DIR = ROOT / "assets"


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv or ["test"])
    assert isinstance(app, QApplication)
    return app


@pytest.fixture
def frozen_now_fn() -> Callable[[], datetime]:
    frozen = datetime(2026, 7, 13, 14, 0, 0)
    return lambda: frozen


# ---------- A. build_pet 契约 ----------


def test_build_pet_returns_expected_tuple(
    qapp: QApplication, frozen_now_fn: Callable[[], datetime]
) -> None:
    """(pet, scheduler, tracker) 类型精确。"""
    from komari.app.bootstrap import build_pet
    from komari.domain.harassment import HarassmentTracker
    from komari.domain.scheduler import Scheduler
    from komari.infrastructure.config import Config
    from komari.ui.pet import Pet

    pet, sched, tracker = build_pet(
        config=Config(),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        assert isinstance(pet, Pet)
        assert isinstance(sched, Scheduler)
        assert isinstance(tracker, HarassmentTracker)
    finally:
        pet.close()


def test_build_pet_connects_all_three_signals(
    qapp: QApplication, frozen_now_fn: Callable[[], datetime]
) -> None:
    """签名要求：三条 signal 都被 pet 订阅了（含反骚扰，需 harassment_enabled=True）。

    v0.2 默认封存后，harassment_detected 只有 `Config(harassment_enabled=True)` 才 connect。
    见 specs/01 §3.3、tests/test_pet_smoke.py 的 F 组测试。
    """
    from komari.app.bootstrap import build_pet
    from komari.infrastructure.config import Config

    pet, sched, tracker = build_pet(
        config=Config(harassment_enabled=True),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        # PyQt 里 signal.connect() 后可以从 receivers() 拿到订阅数
        # 但因为 receivers() 需要 signal 索引，我们用 emit + slot 的方式间接测：
        # emit 一次 → pet 应有反应（bubble 出现），说明 connect 成功
        sched.idle_expired.emit()
        assert pet._bubble is not None

        pet._bubble.close()
        pet._bubble = None
        sched.deep_night_entered.emit()
        assert pet._bubble is not None

        pet._bubble.close()
        pet._bubble = None
        tracker.harassment_detected.emit(1)
        assert pet._bubble is not None
    finally:
        pet.close()


def test_build_pet_does_not_connect_harassment_when_disabled(
    qapp: QApplication, frozen_now_fn: Callable[[], datetime]
) -> None:
    """默认 Config() 下 tracker.harassment_detected 没被 connect（保险 1/3）。

    直接 emit signal，pet 应该完全无感知 —— 状态不变，也不冒泡。
    """
    from komari.app.bootstrap import build_pet
    from komari.domain.harassment import HarassmentLevel
    from komari.infrastructure.config import Config
    from komari.ui.pet import PetState

    pet, _sched, tracker = build_pet(
        config=Config(),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        tracker.harassment_detected.emit(int(HarassmentLevel.WARN))
        assert pet._state == PetState.IDLE
        assert pet._bubble is None
    finally:
        pet.close()


# ---------- B. ensure_config 首次启动 ----------


def test_ensure_config_reads_existing_file(qapp: QApplication, tmp_path: Path) -> None:
    """已有 config.json → 不弹窗，直接读。"""
    from komari.app.bootstrap import ensure_config
    from komari.infrastructure.config import Config

    p = tmp_path / "config.json"
    p.write_text(
        json.dumps({"user_nickname": "小鞠", "muted": True}, ensure_ascii=False),
        encoding="utf-8",
    )
    cfg = ensure_config(p)
    assert isinstance(cfg, Config)
    assert cfg.user_nickname == "小鞠"
    assert cfg.muted is True


def test_ensure_config_writes_to_disk_on_first_launch(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """文件不存在 → 弹窗（mock 掉走默认路径）→ 落盘。"""
    from komari.app import bootstrap as main
    from komari.infrastructure.config import Config

    # mock ask_nickname，模拟用户输入
    monkeypatch.setattr(main, "ask_nickname", lambda parent=None: "温水")

    p = tmp_path / "sub" / "config.json"  # sub 目录不存在，测 mkdir 兜底
    cfg = main.ensure_config(p)
    assert isinstance(cfg, Config)
    assert cfg.user_nickname == "温水"
    assert p.exists()
    # 磁盘上落的值也对
    from komari.infrastructure.config import load_config

    reloaded = load_config(p)
    assert reloaded.user_nickname == "温水"


# ---------- C. install_global_activity_hook 降级路径 ----------


def test_install_hook_returns_none_when_pynput_import_fails(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pynput 不可用时静默返回 None，不 raise。"""
    import builtins

    from komari.app.bootstrap import install_global_activity_hook
    from komari.domain.scheduler import Scheduler

    real_import = builtins.__import__

    def _fake_import(name: str, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        if name.startswith("pynput"):
            raise ImportError("simulated missing pynput")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", _fake_import)

    sched = Scheduler(lambda: datetime(2026, 7, 13, 14, 0, 0))
    result = install_global_activity_hook(sched)
    assert result is None
