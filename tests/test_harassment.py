"""HarassmentTracker 单测：三段式升级 / 冷却 / HIDE 静默 / 依赖注入。

对齐 specs/01 §3.3 反骚扰三段式规则，
specs/04 §3.2（时钟依赖注入）、§4.2（signal 命名）、§5（headless）。

刻意用 list.append 回调订阅代替 QSignalSpy —— signal 只带一个 int 参，
土办法足够断言，也便于在无 QApplication 环境里跑。
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from komari.domain.harassment import (
    ESCALATE_WINDOW,
    HIDE_DURATION,
    POKE_THRESHOLD,
    POKE_WINDOW,
    HarassmentLevel,
    HarassmentTracker,
)

ROOT = Path(__file__).parent.parent

Clock = tuple[Callable[[], datetime], list[datetime]]


# ---------- 工具 ----------


def make_clock(initial: datetime) -> Clock:
    """返回 (now_fn, holder)。holder[0] 是可写的"当前时间"，测试步进它。"""
    holder = [initial]

    def now_fn() -> datetime:
        return holder[0]

    return now_fn, holder


def step(holder: list[datetime], **kwargs: float) -> None:
    """holder[0] += timedelta(**kwargs)，让测试代码更利落。"""
    holder[0] = holder[0] + timedelta(**kwargs)


def poke_n_times(
    tracker: HarassmentTracker, holder: list[datetime], n: int, *, gap_ms: int = 100
) -> None:
    """喂 n 次 poke，每次相隔 gap_ms 毫秒，保证都落在 30 秒窗口内。"""
    for _ in range(n):
        tracker.on_poke()
        step(holder, milliseconds=gap_ms)


# ---------- Fixtures ----------


@pytest.fixture
def midday() -> datetime:
    return datetime(2026, 7, 13, 14, 0, 0)


@pytest.fixture
def clock(midday: datetime) -> Clock:
    return make_clock(midday)


@pytest.fixture
def tracker(clock: Clock) -> HarassmentTracker:
    now_fn, _ = clock
    return HarassmentTracker(now_fn)


@pytest.fixture
def levels(tracker: HarassmentTracker) -> list[int]:
    """订阅 harassment_detected，收到的 level 顺序追到 list 里。"""
    got: list[int] = []
    tracker.harassment_detected.connect(lambda lv: got.append(lv))
    return got


# ---------- A. WARN 触发 ----------


def test_warn_not_fired_before_threshold(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """POKE_THRESHOLD-1 次不触发。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD - 1)
    assert levels == []


def test_warn_fires_at_threshold(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """满 3 次 → WARN。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [HarassmentLevel.WARN]


def test_pokes_outside_window_do_not_count(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """两次 poke 间隔超过 30 秒 → 前一次出窗口，不累计。"""
    _, holder = clock
    tracker.on_poke()
    step(holder, seconds=POKE_WINDOW.total_seconds() + 1)
    tracker.on_poke()
    step(holder, seconds=1)
    tracker.on_poke()
    # 现在只有第 2、3 次在窗口内，还差 1 次
    assert levels == []
    tracker.on_poke()
    assert levels == [HarassmentLevel.WARN]


# ---------- B. WARN → BURST 升级 ----------


def test_burst_fires_when_pokes_after_warn(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """WARN 触发后，60 秒内再满 3 次 → BURST。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [HarassmentLevel.WARN]

    # 5 秒后再次戳 3 次
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [HarassmentLevel.WARN, HarassmentLevel.BURST]


def test_burst_does_not_fire_when_escalate_window_expired(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """WARN 触发后隔 >60 秒再满 3 次 → 冷却回 WARN，不是 BURST。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [HarassmentLevel.WARN]

    # 隔 61 秒（超过 ESCALATE_WINDOW=60s）
    step(holder, seconds=ESCALATE_WINDOW.total_seconds() + 1)
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [HarassmentLevel.WARN, HarassmentLevel.WARN]


# ---------- C. BURST → HIDE 升级 ----------


def test_hide_fires_after_burst_then_three_more(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """WARN → BURST → 再 3 次 → HIDE。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # WARN
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # BURST
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # HIDE
    assert levels == [HarassmentLevel.WARN, HarassmentLevel.BURST, HarassmentLevel.HIDE]


def test_hide_does_not_fire_when_escalate_window_expired_after_burst(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """BURST 后隔 >60 秒 → 冷却，再满 3 次回到 WARN（不是 HIDE）。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # WARN
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # BURST

    step(holder, seconds=ESCALATE_WINDOW.total_seconds() + 1)
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [HarassmentLevel.WARN, HarassmentLevel.BURST, HarassmentLevel.WARN]


# ---------- D. HIDE 静默期 ----------


def test_is_hidden_true_after_hide(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """HIDE 触发后 is_hidden() 返回 True。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # WARN
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # BURST
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # HIDE

    assert tracker.is_hidden() is True


def test_poke_swallowed_during_hide(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """静默期间连续 poke 不该发新 signal。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # WARN
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # BURST
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # HIDE
    assert len(levels) == 3

    # 静默期 poke 猛戳一堆
    for _ in range(20):
        tracker.on_poke()
        step(holder, milliseconds=100)
    assert len(levels) == 3  # 一个新 signal 都不许多


def test_is_hidden_false_after_hide_duration(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """HIDE 静默 5 分钟后 is_hidden() 回 False。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # WARN
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # BURST
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # HIDE

    # 时间跳到静默期结束后
    step(holder, seconds=HIDE_DURATION.total_seconds() + 1)
    assert tracker.is_hidden() is False


def test_next_cycle_after_hide_starts_from_warn(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """HIDE 静默期结束后，下一次满 3 次应该从 WARN 起。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # WARN
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # BURST
    step(holder, seconds=5)
    poke_n_times(tracker, holder, POKE_THRESHOLD)  # HIDE
    assert levels == [HarassmentLevel.WARN, HarassmentLevel.BURST, HarassmentLevel.HIDE]

    # 静默结束
    step(holder, seconds=HIDE_DURATION.total_seconds() + 1)
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert levels == [
        HarassmentLevel.WARN,
        HarassmentLevel.BURST,
        HarassmentLevel.HIDE,
        HarassmentLevel.WARN,
    ]


# ---------- E. 依赖注入可复现 & signal 契约 ----------


def test_signal_carries_int_level(
    tracker: HarassmentTracker, clock: Clock, levels: list[int]
) -> None:
    """signal 参数是 int（不是 IntEnum / str），对齐 04 §4.2 pyqtSignal(int)。"""
    _, holder = clock
    poke_n_times(tracker, holder, POKE_THRESHOLD)
    assert isinstance(levels[0], int)
    assert levels[0] == 1  # WARN 对应 1


def test_now_fn_snapshot_is_used_not_datetime_now(clock: Clock) -> None:
    """Tracker 只该走 now_fn，不该偷偷 datetime.now()。

    做法：now_fn 返回一个"永远比 POKE_WINDOW 早"的时间，
    如果 Tracker 偷读实时钟，静默判定 / 窗口清理会错乱。
    """
    now_fn, _ = clock  # midday=2026-07-13 14:00，holder 不动
    got: list[int] = []
    tracker = HarassmentTracker(now_fn)
    tracker.harassment_detected.connect(lambda lv: got.append(lv))

    # 100 次连续 poke，now_fn 永远返回同一时间
    # 第 3 次会触发 WARN；后续因为 now 不动，属于同一 30 秒窗口
    for _ in range(100):
        tracker.on_poke()

    # 至少 WARN 一次，且时间戳假若被真实钟污染会引发不可预测的升级
    assert len(got) >= 1
    assert got[0] == HarassmentLevel.WARN


def test_no_datetime_now_call_in_source() -> None:
    """静态检查：harassment.py 源码里不允许出现 `datetime.now()` 调用（specs/04 §3.2）。

    用 AST 精准判断"调用表达式"，不用子串扫描。
    """
    import ast

    src = (ROOT / "komari" / "domain" / "harassment.py").read_text(encoding="utf-8")
    tree = ast.parse(src)

    class Visitor(ast.NodeVisitor):
        offenders: list[str] = []

        def visit_Call(self, node: ast.Call) -> None:  # noqa: N802
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "now":
                value = func.value
                if isinstance(value, ast.Name) and value.id == "datetime":
                    self.offenders.append(f"line {node.lineno}: datetime.now(...)")
            self.generic_visit(node)

    visitor = Visitor()
    visitor.visit(tree)
    assert not visitor.offenders, (
        f"harassment.py 禁止直接调用 datetime.now(...)（specs/04 §3.2）：{visitor.offenders}"
    )


# ---------- F. 默认阈值断言（防 spec 漂移） ----------


def test_default_thresholds_match_spec() -> None:
    """specs/01 §3.5 明文钉死的 4 个阈值。"""
    assert POKE_WINDOW == timedelta(seconds=30)
    assert ESCALATE_WINDOW == timedelta(seconds=60)
    assert HIDE_DURATION == timedelta(minutes=5)
    assert POKE_THRESHOLD == 3


def test_harassment_levels_are_1_2_3() -> None:
    """spec 隐含的 signal 参数取值。"""
    assert HarassmentLevel.WARN == 1
    assert HarassmentLevel.BURST == 2
    assert HarassmentLevel.HIDE == 3
