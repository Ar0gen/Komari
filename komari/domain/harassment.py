"""领域层：反骚扰三段式追踪器（specs/01 §3.3）。

规则：
  - **WARN**  ：30 秒窗口内累积 3 次 poke → 发 signal(1)，播 L2 软警告台词
  - **BURST** ：WARN 后 60 秒内又满 3 次 → 发 signal(2)，播 L3 招牌"去死"
  - **HIDE**  ：BURST 后 60 秒内又满 3 次 → 发 signal(3) + 5 分钟静默
                静默期间 poke 被吞掉，is_hidden() 返回 True

跟 specs/04-architecture.md §5 对齐：领域层可脱离 GUI 跑单测；
HarassmentTracker 继承 QObject（§5 明文例外）是为了发 signal，
但不依赖 QWidget / QApplication，headless 能构造与喂事件。

跟 specs/04 §3.2 对齐：时间源通过 now_fn 依赖注入，
Tracker 内部禁止直接读实时钟。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from enum import IntEnum

from PyQt6.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

# 阈值（对齐 specs/01 §3.3 全部明文）
POKE_WINDOW = timedelta(seconds=30)  # WARN 触发的滑动窗口
ESCALATE_WINDOW = timedelta(seconds=60)  # WARN → BURST / BURST → HIDE 的上限间隔
HIDE_DURATION = timedelta(minutes=5)  # HIDE 后静默 5 分钟
POKE_THRESHOLD = 3  # "≥ 3 次"，取等号触发


class HarassmentLevel(IntEnum):
    """三段式等级。用 IntEnum 便于 signal 携带 int 值 + 内部代码可读。"""

    WARN = 1
    BURST = 2
    HIDE = 3


class HarassmentTracker(QObject):
    """反骚扰计数器。

    - `on_poke(source=...)`：UI 层每次戳事件时调用；source 只是给日志用，不影响判定。
    - `is_hidden()`：只读查询，Pet 层用来判定当前是否处在"跑掉"状态。
    - `harassment_detected(int)`：signal，参数是 HarassmentLevel.value（1/2/3）。

    状态用三个字段描述：
      * `_stage`        ：当前处在哪一段（None / WARN / BURST）；HIDE 不入 stage，
                          因为触发 HIDE 就直接进入静默期，静默结束后完全清零
      * `_last_trigger` ：上次触发（WARN/BURST）的时间，用于判定升级窗口是否过期
      * `_hide_until`   ：HIDE 静默解除时间；None 表示不在静默期
    """

    harassment_detected = pyqtSignal(int)

    def __init__(
        self,
        now_fn: Callable[[], datetime],
        *,
        parent: QObject | None = None,
    ) -> None:
        """
        Args:
            now_fn: 每次调用返回"当前时间"快照。测试传假时钟，生产传 `datetime.now`。
            parent: Qt 对象树父节点；main.py 装配时传主 widget，避免 GC 掉。
        """
        super().__init__(parent)
        self._now = now_fn

        # 窗口内的戳时间戳；on_poke 每次调用时清理过期项
        self._pokes: list[datetime] = []
        # 当前所处段：None=未触发；WARN=已发过 WARN，等升 BURST；BURST=已发过 BURST，等升 HIDE
        self._stage: HarassmentLevel | None = None
        # 上次触发（WARN/BURST）时间，用于判定升级窗口
        self._last_trigger: datetime | None = None
        # HIDE 静默解除时间；None 表示不在静默期
        self._hide_until: datetime | None = None

    # ---------- 外部接口 ----------

    def on_poke(self, source: str = "") -> None:
        """UI 层收到戳事件时调用。

        Args:
            source: 事件来源标签（"double_click" / "drag" / "right_click" 等），
                只写日志用，不影响判定逻辑。
        """
        now = self._now()

        # 静默期：poke 直接吞掉，对齐 spec §3.3 "5 分钟内不再响应任何交互"
        if self._hide_until is not None and now < self._hide_until:
            logger.debug("poke swallowed (in hide) from %s at %s", source, now)
            return

        # 静默期结束：完全清零，下一次 poke 从 WARN 段起算
        if self._hide_until is not None and now >= self._hide_until:
            self._reset_all()

        # 升级窗口过期检查：距上次触发超过 60 秒 → 冷却回未触发段
        # （spec §3.3 "1 分钟内再犯"隐含"隔了 1 分钟不算再犯"）
        if self._last_trigger is not None and now - self._last_trigger > ESCALATE_WINDOW:
            self._stage = None
            self._last_trigger = None

        # 清窗口外旧 poke，记录本次
        self._prune_expired_pokes(now)
        self._pokes.append(now)

        if len(self._pokes) < POKE_THRESHOLD:
            return

        # 满 3 次：按当前段升级到下一段
        next_level = self._next_level()
        self._pokes.clear()
        self._last_trigger = now
        if next_level == HarassmentLevel.HIDE:
            self._hide_until = now + HIDE_DURATION
            # HIDE 触发后不进 stage；静默结束后 _reset_all 会清 _stage
        else:
            self._stage = next_level

        logger.info("harassment_detected level=%s at %s", next_level.name, now)
        self.harassment_detected.emit(int(next_level))

    def is_hidden(self) -> bool:
        """当前是否处在 HIDE 静默期。Pet 层用来判定要不要转 HIDDEN 状态。"""
        if self._hide_until is None:
            return False
        return self._now() < self._hide_until

    # ---------- 内部 ----------

    def _next_level(self) -> HarassmentLevel:
        """根据当前 _stage 推导下一段等级。"""
        if self._stage is None:
            return HarassmentLevel.WARN
        if self._stage == HarassmentLevel.WARN:
            return HarassmentLevel.BURST
        # _stage == BURST
        return HarassmentLevel.HIDE

    def _prune_expired_pokes(self, now: datetime) -> None:
        """把窗口外（>POKE_WINDOW 前）的 poke 丢掉。"""
        threshold = now - POKE_WINDOW
        self._pokes = [t for t in self._pokes if t >= threshold]

    def _reset_all(self) -> None:
        """HIDE 静默结束后完全清零，从下一次 poke 起从 WARN 段起算。"""
        self._pokes.clear()
        self._stage = None
        self._last_trigger = None
        self._hide_until = None
