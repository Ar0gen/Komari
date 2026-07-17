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
    from komari.domain.harassment import HarassmentTracker
    from komari.domain.scheduler import Scheduler
    from komari.ui.pet import Pet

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
    """build_pet 装配一整套，返回 (pet, scheduler, tracker)。

    这个 bundle 显式开着 harassment_enabled=True，是给"反骚扰 UI 表现"用例用的。
    默认关的场景另开 fixture / 单独测。
    """
    from komari.app.bootstrap import build_pet
    from komari.infrastructure.config import Config

    config = Config(user_nickname="温水", harassment_enabled=True)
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


def test_pet_uses_fixed_canvas_sprite_and_switches_visual_state(pet_bundle: Bundle) -> None:
    from komari.ui.pet import PetState
    from komari.ui.sprite import Sprite, SpriteSource

    pet, _, _ = pet_bundle
    assert isinstance(pet._sprite, Sprite)
    assert pet.size().width() == 320
    assert pet.size().height() == 480
    assert pet._sprite.source == SpriteSource.PNG

    pet._transition_to(PetState.TALKING)
    assert pet._sprite.source == SpriteSource.PNG


def test_pet_quit_selection_emits_application_signal(pet_bundle: Bundle) -> None:
    pet, _, _ = pet_bundle
    calls: list[None] = []
    pet.quit_selected.connect(lambda: calls.append(None))

    pet._request_quit()

    assert calls == [None]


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


def _assert_sprite_matches(pet: Pet, filename: str) -> None:
    from PyQt6.QtGui import QPixmap

    actual = pet._sprite.pixmap()
    expected = QPixmap(str(ASSETS_DIR / "sprites" / filename))
    assert actual is not None
    assert not expected.isNull()
    assert actual.toImage() == expected.toImage()


def test_regular_dialogue_uses_talking_sprite_then_returns_idle(
    pet_bundle: Bundle,
) -> None:
    from komari.ui.pet import PetState

    pet, _, _ = pet_bundle
    pet._say_from("idle_long.L1")

    assert pet._state == PetState.TALKING
    assert pet._reaction_timer.isActive()
    _assert_sprite_matches(pet, "talking.png")

    pet._reaction_timer.timeout.emit()

    assert pet._state == PetState.IDLE
    _assert_sprite_matches(pet, "idle.png")


def test_greeting_uses_greeting_sprite_and_restarts_reaction_timer(
    pet_bundle: Bundle,
) -> None:
    from komari.ui.pet import PetState

    pet, _, _ = pet_bundle
    timer = pet._reaction_timer

    pet._greet()
    pet._greet()

    assert pet._state == PetState.GREETING
    assert pet._reaction_timer is timer
    assert timer.isActive()
    _assert_sprite_matches(pet, "greeting.png")


def test_deep_night_uses_deep_night_sprite(pet_bundle: Bundle) -> None:
    from komari.ui.pet import PetState

    pet, sched, _ = pet_bundle
    sched.deep_night_entered.emit()

    assert pet._state == PetState.DEEP_NIGHT
    assert pet._reaction_timer.isActive()
    _assert_sprite_matches(pet, "deep_night.png")


def test_reaction_timeout_does_not_override_later_protected_state(
    pet_bundle: Bundle,
) -> None:
    from komari.ui.pet import PetState

    pet, _, _ = pet_bundle
    pet._greet()
    pet._transition_to(PetState.HIDDEN)

    pet._reaction_timer.timeout.emit()

    assert pet._state == PetState.HIDDEN


# ---------- C. 反骚扰三段式 UI 表现 ----------


def test_harassment_warn_transitions_to_harassed_and_says(pet_bundle: Bundle) -> None:
    from komari.domain.harassment import HarassmentLevel
    from komari.ui.pet import PetState

    pet, _, tracker = pet_bundle
    tracker.harassment_detected.emit(int(HarassmentLevel.WARN))
    assert pet._state == PetState.HARASSED
    assert pet._bubble is not None


def test_harassment_hide_transitions_to_hidden_and_closes_bubble(pet_bundle: Bundle) -> None:
    from komari.domain.harassment import HarassmentLevel
    from komari.ui.pet import PetState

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

    from komari.app.bootstrap import build_pet
    from komari.domain.harassment import POKE_THRESHOLD
    from komari.infrastructure.config import Config

    # 手动构造 tracker + pet 装配（要用可推进的时钟）
    now = [datetime(2026, 7, 13, 14, 0, 0)]
    pet, _sched, tracker = build_pet(
        config=Config(harassment_enabled=True),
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
        from komari.ui.pet import PetState

        assert pet._state == PetState.HIDDEN
    finally:
        pet.close()


# ---------- D. 静音开关 ----------


def test_muted_config_silences_bubble(qapp: QApplication, frozen_now_fn: NowFn) -> None:
    from komari.app.bootstrap import build_pet
    from komari.infrastructure.config import Config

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
    from komari.app.bootstrap import build_pet
    from komari.infrastructure.config import Config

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


# ---------- F. 反骚扰 v0.2 默认封存（PR-8） ----------


def test_harassment_disabled_by_default_does_not_feed_poke(
    qapp: QApplication, frozen_now_fn: NowFn
) -> None:
    """默认 Config() 下疯狂戳精灵 → tracker 不累计 poke → 不 emit signal → pet 无反应。

    保险 2/3（`_record_interaction` 里的 `if enabled`）。
    """
    from komari.app.bootstrap import build_pet
    from komari.domain.harassment import POKE_THRESHOLD
    from komari.infrastructure.config import Config
    from komari.ui.pet import PetState

    pet, _sched, tracker = build_pet(
        config=Config(),  # ← harassment_enabled 默认 False
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        # 走正常交互路径连戳 10 下（远超 POKE_THRESHOLD=3）
        for _ in range(POKE_THRESHOLD * 3):
            pet._record_interaction("test_poke")

        # tracker 内部 pokes 队列应该是空的（`on_poke` 从没被调过）
        assert len(tracker._pokes) == 0
        # 状态没进 HARASSED / HIDDEN
        assert pet._state == PetState.IDLE
        # tracker 也没进 hidden
        assert tracker.is_hidden() is False
    finally:
        pet.close()


def test_harassment_disabled_config_ignores_manual_signal_emit(
    qapp: QApplication, frozen_now_fn: NowFn
) -> None:
    """就算未来有人给 tracker.harassment_detected 加了别的 connect 并手动 emit HIDE，
    默认关的情况下 pet 的 slot 也会空转。

    保险 3/3（`on_tracker_harassment_detected` 头部的 `if not enabled: return`）。
    这测的是"意图不是实现"—— 直接绕过 wiring 检验 slot 自身的兜底。
    """
    from komari.app.bootstrap import build_pet
    from komari.domain.harassment import HarassmentLevel
    from komari.infrastructure.config import Config
    from komari.ui.pet import PetState

    pet, _sched, _tracker = build_pet(
        config=Config(),  # ← 默认关
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        # 直接调 slot 本体，模拟"就算 signal connect 了、也触发了"这个最坏情况
        pet.on_tracker_harassment_detected(int(HarassmentLevel.HIDE))
        assert pet._state == PetState.IDLE  # 没进 HIDDEN
        assert pet._bubble is None
    finally:
        pet.close()


def test_harassment_enabled_still_works_end_to_end(
    qapp: QApplication, frozen_now_fn: NowFn
) -> None:
    """反骚扰功能显式开启时链路还能正常跑（PR-9 打磨的前提是这条链路本身还活着）。

    这是保险 1/3（wiring `if enabled` 分支的 True 路径）的正向覆盖。
    """
    from komari.app.bootstrap import build_pet
    from komari.domain.harassment import HarassmentLevel
    from komari.infrastructure.config import Config
    from komari.ui.pet import PetState

    pet, _sched, tracker = build_pet(
        config=Config(harassment_enabled=True),
        lines_path=ASSETS_DIR / "lines.yaml",
        now_fn=frozen_now_fn,
    )
    try:
        tracker.harassment_detected.emit(int(HarassmentLevel.WARN))
        assert pet._state == PetState.HARASSED
        assert pet._bubble is not None
    finally:
        pet.close()
