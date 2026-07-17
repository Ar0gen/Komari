"""领域层触发器：idle 无操作 + 深夜时段检测。

跟 specs/04-architecture.md §5 对齐：领域层可脱离 GUI 跑单测；
Scheduler 继承 QObject（§5 唯一例外）是为了发 Qt signal，
但不依赖 QWidget / QApplication，headless 能构造与 tick。

跟 specs/04 §3.2 对齐：时间源通过 now_fn 依赖注入，
Scheduler 内部禁止直接调 datetime.now()。

本 PR (PR-4) 不做反骚扰三段式（specs/01 §3.3），那部分需要 UI 层
把"戳"事件转成 signal 送进来，独立在 PR-5 里做。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from PyQt6.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

# 阈值（对齐 specs/01 §3.5 场景总表）
DEFAULT_IDLE_TIMEOUT = timedelta(minutes=30)
# 深夜时段 = [DEFAULT_DEEP_NIGHT_HOUR, 24) ∪ [0, DEFAULT_DEEP_NIGHT_END_HOUR)
# 即：23:00 起进入深夜，一直到次日 05:00 才回白天（specs/01 §3.5）。
DEFAULT_DEEP_NIGHT_HOUR = 23
DEFAULT_DEEP_NIGHT_END_HOUR = 5


class Scheduler(QObject):
    """时钟触发器。

    - `idle_expired`：距上次用户交互超过 `idle_timeout` 时发一次；
      再次触发需要新的一次 `on_user_activity()` 重置。
    - `deep_night_entered`：本地时间进入深夜时段（默认 23:00–次日 05:00，
      对齐 specs/01 §3.5）时发一次；离开深夜后再进入才会再发（防抖，不 spam）。

    调用方（应用层 main.py）自行用 QTimer 每秒喂 `tick()`；
    Scheduler 本身不启动定时器，方便领域层脱离 Qt 事件循环跑单测。
    """

    idle_expired = pyqtSignal()
    deep_night_entered = pyqtSignal()

    def __init__(
        self,
        now_fn: Callable[[], datetime],
        *,
        idle_timeout: timedelta = DEFAULT_IDLE_TIMEOUT,
        deep_night_hour: int = DEFAULT_DEEP_NIGHT_HOUR,
        deep_night_end_hour: int = DEFAULT_DEEP_NIGHT_END_HOUR,
        parent: QObject | None = None,
    ) -> None:
        """
        Args:
            now_fn: 每次调用返回"当前时间"快照。测试传假时钟，生产传 `datetime.now`。
            idle_timeout: idle 阈值，默认 30 分钟（specs/01 §3.5）。
            deep_night_hour: 深夜起点小时数（本地时间），默认 23（specs/01 §3.5）。
            deep_night_end_hour: 深夜结束小时数（本地时间，开区间上界），
                默认 5，即 05:00 起回白天。凌晨 0–5 点仍算深夜（specs/01 §3.5）。
            parent: Qt 对象树父节点；main.py 装配时传主 widget，避免 GC 掉。
        """
        super().__init__(parent)
        self._now = now_fn
        self._idle_timeout = idle_timeout
        self._deep_night_hour = deep_night_hour
        self._deep_night_end_hour = deep_night_end_hour

        # 状态：最后一次活跃时间；进程起来就算一次活跃
        self._last_activity: datetime = now_fn()
        # 本轮 idle 是否已经发过 signal（避免连续发）
        self._idle_fired: bool = False
        # 当前是否处在深夜时段（用于"进入才发一次"的防抖）
        self._in_deep_night: bool = self._is_deep_night_hour(self._last_activity.hour)

    # ---------- 外部接口 ----------

    def on_user_activity(self) -> None:
        """用户产生任何交互（点击 / 拖拽 / 键鼠 hook）时调用，重置 idle 计数。"""
        self._last_activity = self._now()
        self._idle_fired = False

    def tick(self) -> None:
        """外部定时驱动，每秒调用一次即可。判定 idle 与深夜边界并发 signal。"""
        now = self._now()
        self._check_idle(now)
        self._check_deep_night(now)

    # ---------- 判定内部 ----------

    def _check_idle(self, now: datetime) -> None:
        if self._idle_fired:
            return
        if now - self._last_activity >= self._idle_timeout:
            logger.debug("idle_expired at %s", now.isoformat(timespec="seconds"))
            self._idle_fired = True
            self.idle_expired.emit()

    def _check_deep_night(self, now: datetime) -> None:
        is_night = self._is_deep_night_hour(now.hour)
        # 边界：白天 -> 深夜 才发；已经在深夜或者还在白天都不发。
        # 深夜跨零点（23:xx → 00:xx）仍算深夜，标志不重置，因此不会重发。
        # 只有到 05:00 回到白天时标志才复位，等次日 23:00 才会再发一次。
        if is_night and not self._in_deep_night:
            logger.debug("deep_night_entered at %s", now.isoformat(timespec="seconds"))
            self._in_deep_night = True
            self.deep_night_entered.emit()
        elif not is_night and self._in_deep_night:
            self._in_deep_night = False

    def _is_deep_night_hour(self, hour: int) -> bool:
        """深夜时段：[deep_night_hour, 24) ∪ [0, deep_night_end_hour)。

        默认 23:00 起，一直持续到次日 05:00 才回白天（specs/01 §3.5）。
        """
        return hour >= self._deep_night_hour or hour < self._deep_night_end_hour
