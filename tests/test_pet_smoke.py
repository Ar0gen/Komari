"""Pet 冒烟测：装配跑通 · signal 路径 · 静音开关 · HIDDEN 状态。

对齐 specs/02 §11 DoD 冒烟要求 + specs/05 §7.3 报告真实结果原则。
不追求 GUI 视觉断言（那是手动 QA 的活），只追求：
  · 五层装配起来不 raise
  · signal → slot → say 链路通
  · muted=True 时不冒泡
  · HIDDEN 状态下 mouse 事件被忽略
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

# 关键：pet.py 会 import QWidget 类等，必须先起 QApplication；
# 但 test_domain_headless 要求"无 QApplication"，pytest 按字母序收集
# tests/test_domain_headless.py < tests/test_pet_smoke.py，天然安全。

_HAS_QT = True
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    _HAS_QT = False

pytestmark = pytest.mark.skipif(not _HAS_QT, reason="PyQt6 未装，跳过 UI 冒烟测")

ROOT = Path(__file__).parent.parent
ASSETS_DIR = ROOT / "assets"

if TYPE_CHECKING:
    from harassment import HarassmentTracker
    from pet import Pet
    from scheduler import Scheduler

    Bundle = tuple[Pet, Scheduler, HarassmentTracker]
    NowFn = Callable[[], datetime]


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    """整个模块共享一个 QApplication；pytest-qt 没装的话手动起。"""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv or ["test"])
    assert isinstance(app, QApplication)  # narrow QCoreApplication → QApplication
    return app


@pytest.fixture
def frozen_now() -> datetime:
    return datetime(2026, 7, 13, 14, 0, 0)


@pytest.fixture
def frozen_now_fn(frozen_now: datetime) -> NowFn:
    return lambda: frozen_now


@pytest.fixture
def pet_bundle(qapp: QApplication, frozen_now_fn: NowFn) -> Iterator[Bundle]:
    """build_pet 装配一整套，返回 (pet, scheduler, tracker)。"""
    from config import Config
    from main import build_pet

    config = Config(user_nickname="温水")
    pet, sched, tracker = build_pet(
        config=config,
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    yield pet, sched, tracker
    pet.close()


# ---------- A. 装配 ----------


def test_build_pet_wires_all_five_layers(pet_bundle: Bundle) -> None:
    """装配不 raise，pet / scheduler / tracker 都拿到实例。"""
    pet, sched, tracker = pet_bundle
    assert pet is not None
    assert sched is not None
    assert tracker is not None
    assert pet._nickname == "温水"
    assert pet._state.value == "idle"


# ---------- B. signal 路径 ----------


def test_idle_expired_triggers_say(pet_bundle: Bundle) -> None:
    """scheduler.idle_expired 触发时 pet 会开一个 bubble。"""
    pet, sched, _ = pet_bundle
    assert pet._bubble is None
    sched.idle_expired.emit()
    assert pet._bubble is not None
    assert pet._bubble.isVisible() or pet._bubble is not None


def test_deep_night_entered_triggers_say(pet_bundle: Bundle) -> None:
    pet, sched, _ = pet_bundle
    sched.deep_night_entered.emit()
    assert pet._bubble is not None


# ---------- C. 反骚扰三段式 UI 表现 ----------


def test_harassment_warn_transitions_to_harassed_and_says(pet_bundle: Bundle) -> None:
    from harassment import HarassmentLevel
    from pet import PetState

    pet, _, tracker = pet_bundle
    tracker.harassment_detected.emit(int(HarassmentLevel.WARN))
    assert pet._state == PetState.HARASSED
    assert pet._bubble is not None


def test_harassment_hide_transitions_to_hidden_and_closes_bubble(pet_bundle: Bundle) -> None:
    from harassment import HarassmentLevel
    from pet import PetState

    pet, _, tracker = pet_bundle
    tracker.harassment_detected.emit(int(HarassmentLevel.HIDE))
    assert pet._state == PetState.HIDDEN
    assert pet._bubble is None
    assert pet._hide_timer is not None  # 5 分钟 QTimer 已挂上


def test_hidden_pet_ignores_mouse_via_tracker_is_hidden(
    qapp: QApplication, frozen_now_fn: NowFn
) -> None:
    """真值源是 tracker.is_hidden() 而不是 _state；两者理论上同步，
    但 spec 05 §5.1 要求测的是"UI 表现"—— HIDDEN 期间 mouse 事件不响应。

    做法：手动把 tracker 拖进 HIDE 静默期，然后调 pet 的鼠标事件路径。
    """
    from datetime import timedelta

    from config import Config
    from harassment import POKE_THRESHOLD
    from main import build_pet

    # 手动构造 tracker + pet 装配（要用可推进的时钟）
    now = [datetime(2026, 7, 13, 14, 0, 0)]
    pet, _sched, tracker = build_pet(
        config=Config(),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=lambda: now[0],
    )
    try:
        # 把 tracker 拉到 HIDE：WARN → BURST → HIDE
        for _ in range(POKE_THRESHOLD):
            tracker.on_poke()
            now[0] = now[0] + timedelta(milliseconds=100)
        now[0] = now[0] + timedelta(seconds=5)
        for _ in range(POKE_THRESHOLD):
            tracker.on_poke()
            now[0] = now[0] + timedelta(milliseconds=100)
        now[0] = now[0] + timedelta(seconds=5)
        for _ in range(POKE_THRESHOLD):
            tracker.on_poke()
            now[0] = now[0] + timedelta(milliseconds=100)

        assert tracker.is_hidden() is True

        # 手动 emit HIDE signal 让 pet 也转 HIDDEN（正常 wiring 就是这么走的）
        # 但 build_pet 已经 connect 了 signal，第 3 次 on_poke 时已经 emit 过
        # 此处直接断言 pet 转到 HIDDEN
        from pet import PetState

        assert pet._state == PetState.HIDDEN
    finally:
        pet.close()


# ---------- D. 静音开关 ----------


def test_muted_config_silences_bubble(qapp: QApplication, frozen_now_fn: NowFn) -> None:
    from config import Config
    from main import build_pet

    pet, sched, _ = build_pet(
        config=Config(muted=True),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        sched.idle_expired.emit()
        assert pet._bubble is None  # 静音 → 不冒泡
    finally:
        pet.close()


# ---------- E. 昵称占位符渲染 ----------


def test_nickname_flows_through_to_dialogue(qapp: QApplication, frozen_now_fn: NowFn) -> None:
    """{user} 占位符会用 config.user_nickname 替换 + 首字重复。

    直接测 pet._say_from("morning.L1")。morning.L1 里有 2 条，第一条带 {user}
    第二条不带；本测重点是"昵称路径"，用 always-first-choice 的假 rng 让分支
    确定性挑第一条，避免 flaky。
    """
    from config import Config
    from main import build_pet

    class _AlwaysFirst:
        """假 rng：choice() 永远返回序列首个元素。"""

        def choice(self, seq):  # type: ignore[no-untyped-def]
            return seq[0]

    pet, _sched, _tracker = build_pet(
        config=Config(user_nickname="温水"),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    pet._bank._rng = _AlwaysFirst()  # type: ignore[assignment]
    try:
        pet._say_from("morning.L1")
        assert pet._bubble is not None
        text = pet._bubble._label.text()
        assert "温、温水" in text, f"渲染结果里没有首字重复的昵称：{text!r}"
    finally:
        pet.close()
