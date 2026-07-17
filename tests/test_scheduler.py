"""Scheduler 单测：idle 阈值 / 深夜边界 / activity 重置 / signal 契约。

对齐 specs/04-architecture.md §3.2（时钟依赖注入）、§5（领域层无 QApplication 可跑）、
§4.2（signal 命名与语义），以及 specs/01 §3.5 idle / 深夜阈值。

刻意用 list.append 回调订阅代替 QSignalSpy —— 这两个 signal 都无参，
土办法足够断言，也便于在无 QApplication 环境里跑。
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from komari.domain.scheduler import (
    DEFAULT_DEEP_NIGHT_END_HOUR,
    DEFAULT_DEEP_NIGHT_HOUR,
    DEFAULT_IDLE_TIMEOUT,
    Scheduler,
)

ROOT = Path(__file__).parent.parent

# 类型别名：(now_fn, holder) 二元组
Clock = tuple[Callable[[], datetime], list[datetime]]


# ---------- 工具 ----------


def make_clock(initial: datetime) -> Clock:
    """返回 (now_fn, holder)。holder[0] 是可写的"当前时间"，测试步进它。"""
    holder = [initial]

    def now_fn() -> datetime:
        return holder[0]

    return now_fn, holder


# ---------- Fixtures ----------


@pytest.fixture
def midday() -> datetime:
    """默认起点：一个明确"白天且远离 idle 阈值"的时间。"""
    return datetime(2026, 7, 13, 14, 0, 0)


@pytest.fixture
def clock_at_midday(midday: datetime) -> Clock:
    return make_clock(midday)


# ---------- A. idle 触发 ----------


def test_idle_not_fired_before_timeout(clock_at_midday: Clock) -> None:
    now_fn, holder = clock_at_midday
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.idle_expired.connect(lambda: fires.append(None))

    # 走到快到 30 分钟但还差一秒
    holder[0] = holder[0] + DEFAULT_IDLE_TIMEOUT - timedelta(seconds=1)
    sched.tick()

    assert fires == []


def test_idle_fires_exactly_once_at_timeout(clock_at_midday: Clock) -> None:
    now_fn, holder = clock_at_midday
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.idle_expired.connect(lambda: fires.append(None))

    # 到点
    holder[0] = holder[0] + DEFAULT_IDLE_TIMEOUT
    sched.tick()
    # 再过几秒继续 tick，不应重复发
    holder[0] = holder[0] + timedelta(seconds=5)
    sched.tick()
    holder[0] = holder[0] + timedelta(minutes=10)
    sched.tick()

    assert len(fires) == 1


def test_on_user_activity_resets_idle(clock_at_midday: Clock) -> None:
    now_fn, holder = clock_at_midday
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.idle_expired.connect(lambda: fires.append(None))

    # 差 1 秒到点时来一次活动
    holder[0] = holder[0] + DEFAULT_IDLE_TIMEOUT - timedelta(seconds=1)
    sched.on_user_activity()

    # 又过了 25 分钟：距上次活动不到 30 min，还没超时
    holder[0] = holder[0] + timedelta(minutes=25)
    sched.tick()
    assert fires == []

    # 再过 5 分钟 1 秒：从上次活动算刚过 30 min
    holder[0] = holder[0] + timedelta(minutes=5, seconds=1)
    sched.tick()
    assert len(fires) == 1


def test_activity_after_idle_allows_next_idle(clock_at_midday: Clock) -> None:
    """idle 发过一次后，用户再交互一次，下一段 idle 又能触发。"""
    now_fn, holder = clock_at_midday
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.idle_expired.connect(lambda: fires.append(None))

    # 第 1 次 idle
    holder[0] = holder[0] + DEFAULT_IDLE_TIMEOUT
    sched.tick()
    assert len(fires) == 1

    # 用户动一下
    sched.on_user_activity()

    # 又满 30 分钟 → 第 2 次 idle
    holder[0] = holder[0] + DEFAULT_IDLE_TIMEOUT
    sched.tick()
    assert len(fires) == 2


def test_custom_idle_timeout() -> None:
    """构造参数覆盖默认阈值。"""
    start = datetime(2026, 7, 13, 14, 0, 0)
    now_fn, holder = make_clock(start)
    fires: list[None] = []
    sched = Scheduler(now_fn, idle_timeout=timedelta(seconds=10))
    sched.idle_expired.connect(lambda: fires.append(None))

    holder[0] = start + timedelta(seconds=9)
    sched.tick()
    assert fires == []

    holder[0] = start + timedelta(seconds=10)
    sched.tick()
    assert len(fires) == 1


# ---------- B. 深夜触发 ----------


def test_deep_night_not_fired_before_23() -> None:
    now_fn, holder = make_clock(datetime(2026, 7, 13, 22, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()
    assert fires == []


def test_deep_night_fires_on_crossing_23() -> None:
    """22:59 → 23:00 应发一次。"""
    now_fn, holder = make_clock(datetime(2026, 7, 13, 22, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()  # 白天，静默
    holder[0] = datetime(2026, 7, 13, 23, 0, 0)
    sched.tick()  # 越界，发一次
    assert len(fires) == 1


def test_deep_night_does_not_repeat_within_same_night() -> None:
    """23:00 已发过，继续 tick 到 23:59 不重发。"""
    now_fn, holder = make_clock(datetime(2026, 7, 13, 22, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()
    holder[0] = datetime(2026, 7, 13, 23, 0, 0)
    sched.tick()
    holder[0] = datetime(2026, 7, 13, 23, 30, 0)
    sched.tick()
    holder[0] = datetime(2026, 7, 13, 23, 59, 59)
    sched.tick()

    assert len(fires) == 1


def test_deep_night_starts_true_when_constructed_after_23() -> None:
    """启动时就 ≥23:00 → _in_deep_night 已置位，不会二次发。"""
    now_fn, _ = make_clock(datetime(2026, 7, 13, 23, 30, 0))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()
    assert fires == []


def test_deep_night_resets_after_end_hour_and_fires_next_night() -> None:
    """深夜规则：23:00 起 → 次日 05:00 结束，中间跨零点不重置。

    23:00 发一次；跨零点 00:00 仍算深夜，不重发；04:59 仍算深夜，不重发；
    05:00 回白天，标志重置；次日 22:59 静默；次日 23:00 才再发一次。
    对齐 specs/01 §3.5 修订版。
    """
    now_fn, holder = make_clock(datetime(2026, 7, 13, 22, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()  # 白天，静默
    holder[0] = datetime(2026, 7, 13, 23, 0, 0)
    sched.tick()  # 第 1 次
    assert len(fires) == 1

    # 跨零点仍是深夜，不该重发
    holder[0] = datetime(2026, 7, 14, 0, 0, 0)
    sched.tick()
    assert len(fires) == 1

    # 凌晨 04:59 仍是深夜
    holder[0] = datetime(2026, 7, 14, 4, 59, 59)
    sched.tick()
    assert len(fires) == 1

    # 05:00 回白天，标志重置
    holder[0] = datetime(2026, 7, 14, 5, 0, 0)
    sched.tick()
    holder[0] = datetime(2026, 7, 14, 12, 0, 0)
    sched.tick()

    # 次日再入夜
    holder[0] = datetime(2026, 7, 14, 22, 59, 59)
    sched.tick()
    holder[0] = datetime(2026, 7, 14, 23, 0, 0)
    sched.tick()  # 第 2 次
    assert len(fires) == 2


def test_deep_night_starts_true_when_constructed_at_early_morning() -> None:
    """凌晨 0–5 点启动 → _in_deep_night 已置位，不会发 signal（规则修订）。"""
    now_fn, _ = make_clock(datetime(2026, 7, 14, 2, 30, 0))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()
    assert fires == []


def test_deep_night_ends_exactly_at_end_hour() -> None:
    """04:59 → 05:00 视为退出深夜（开区间上界）。"""
    now_fn, holder = make_clock(datetime(2026, 7, 14, 4, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    # 起点就在深夜，_in_deep_night 已 True，tick 不该发
    sched.tick()
    assert fires == []

    # 05:00 回白天，标志重置；不发 signal（deep_night_entered 只在"进入"发）
    holder[0] = datetime(2026, 7, 14, 5, 0, 0)
    sched.tick()
    assert fires == []

    # 同日晚上再入夜 → 发一次
    holder[0] = datetime(2026, 7, 14, 23, 0, 0)
    sched.tick()
    assert len(fires) == 1


def test_custom_deep_night_hour() -> None:
    now_fn, holder = make_clock(datetime(2026, 7, 13, 20, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn, deep_night_hour=21)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    sched.tick()
    holder[0] = datetime(2026, 7, 13, 21, 0, 0)
    sched.tick()
    assert len(fires) == 1


def test_custom_deep_night_end_hour() -> None:
    """自定义深夜结束点：改成 03 时，02:59 仍算深夜，03:00 回白天。"""
    now_fn, holder = make_clock(datetime(2026, 7, 14, 2, 59, 59))
    fires: list[None] = []
    sched = Scheduler(now_fn, deep_night_end_hour=3)
    sched.deep_night_entered.connect(lambda: fires.append(None))

    # 起点在深夜，tick 不重发
    sched.tick()
    assert fires == []

    # 03:00 回白天
    holder[0] = datetime(2026, 7, 14, 3, 0, 0)
    sched.tick()
    # 同日晚上入夜
    holder[0] = datetime(2026, 7, 14, 23, 0, 0)
    sched.tick()
    assert len(fires) == 1


# ---------- C. 依赖注入可复现 ----------


def test_now_fn_snapshot_is_used_not_datetime_now(clock_at_midday: Clock) -> None:
    """Scheduler 只该走 now_fn，不该偷偷 datetime.now()。

    做法：now_fn 返回一个"永远比 idle_timeout 早"的时间，
    真的 datetime.now() 肯定 ≥ 这个时间，如果 Scheduler 偷读实时钟，idle 会立刻触发。
    """
    now_fn, _ = clock_at_midday  # midday=2026-07-13 14:00，比现实 now 至少小几年
    fires: list[None] = []
    sched = Scheduler(now_fn)
    sched.idle_expired.connect(lambda: fires.append(None))

    # 什么都不做（holder 不动），跑几十次 tick：now_fn 永远等于起点，绝不该触发
    for _ in range(50):
        sched.tick()

    assert fires == []


def test_no_datetime_now_call_in_source() -> None:
    """静态检查：scheduler.py 源码里不允许出现 `datetime.now()` 调用（specs/04 §3.2）。

    用 AST 精准判断"调用表达式"，不用子串扫描，避免 docstring 里的示例说明被误伤。
    """
    import ast

    src = (ROOT / "komari" / "domain" / "scheduler.py").read_text(encoding="utf-8")
    tree = ast.parse(src)

    class Visitor(ast.NodeVisitor):
        offenders: list[str] = []

        def visit_Call(self, node: ast.Call) -> None:  # noqa: N802
            func = node.func
            # `datetime.now(...)` —— attribute call
            if isinstance(func, ast.Attribute) and func.attr == "now":
                value = func.value
                if isinstance(value, ast.Name) and value.id == "datetime":
                    self.offenders.append(f"line {node.lineno}: datetime.now(...)")
            self.generic_visit(node)

    visitor = Visitor()
    visitor.visit(tree)
    assert not visitor.offenders, (
        f"scheduler.py 禁止直接调用 datetime.now(...)（specs/04 §3.2）：{visitor.offenders}"
    )


# ---------- D. 默认值断言（防止 spec 漂移） ----------


def test_default_idle_timeout_is_30_min() -> None:
    """specs/01 §3.5 钉死 30 分钟。"""
    assert DEFAULT_IDLE_TIMEOUT == timedelta(minutes=30)


def test_default_deep_night_hour_is_23() -> None:
    """specs/01 §3.5 钉死 23:00。"""
    assert DEFAULT_DEEP_NIGHT_HOUR == 23


def test_default_deep_night_end_hour_is_5() -> None:
    """specs/01 §3.5 修订版：凌晨 5:00 才回白天。"""
    assert DEFAULT_DEEP_NIGHT_END_HOUR == 5
