"""桌宠 UI 层：无边框透明置顶窗 + 拖拽 + 右键菜单 + 状态机。

跟 specs/04-architecture.md §1 分层图对齐：UI 层，向下依赖 dialogue / scheduler /
harassment 领域层与 config 数据层，全部走构造参数注入（04 §1.3）。

跟 specs/04 §2.3 对齐：使用 PetState 枚举 + _transition_to() 集中转移，
禁止散布 self._state = ...。

跟 specs/01-character-komari.md 台词与行为对齐：
  · idle_long / deep_night 通过 scheduler signal 触发（§3.5）
  · harass_warn / harass_burst / HIDDEN 通过 harassment tracker signal 触发（§3.3）
  · 昵称占位符 {user} 由 dialogue 层渲染（§3.2）

v0.1 遗留的硬编码 LINES 列表 + 定时说话 QTimer 已迁走：
  · 台词来源 → dialogue.DialogueBank
  · idle 触发 → scheduler.Scheduler.idle_expired signal
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from PyQt6.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QContextMenuEvent, QMouseEvent
from PyQt6.QtWidgets import QMenu, QWidget

from komari.domain.dialogue import DialogueBank
from komari.domain.harassment import HIDE_DURATION, HarassmentLevel, HarassmentTracker
from komari.domain.scheduler import Scheduler
from komari.infrastructure.config import Config
from komari.ui.bubble import Bubble
from komari.ui.sprite import Sprite

# 精灵资源损坏或缺失时的最终 emoji 降级。
IDLE_FRAMES = ["🌸", "😳", "🙈", "📖"]
HIDDEN_FRAME = "💨"
DEFAULT_SPRITE_DIR = Path(__file__).resolve().parents[2] / "assets" / "sprites"
DIALOGUE_DISPLAY_MS = 4000

# HIDDEN 静默时长以 harassment tracker 为唯一真相源，
# 这里用 QTimer 只是主动把 UI 拉回 IDLE；即便 timer 失效，
# tracker.is_hidden() 仍然会在 mouse 事件里拦住交互（双保险）
HIDE_DURATION_MS = int(HIDE_DURATION.total_seconds() * 1000)


class PetState(Enum):
    """宠物 UI 状态。specs/04 §2.3。"""

    IDLE = "idle"
    TALKING = "talking"
    GREETING = "greeting"
    DEEP_NIGHT = "deep_night"
    HIDDEN = "hidden"  # 反骚扰“跑掉”了
    HARASSED = "harassed"  # WARN / BURST 破防中


TRANSIENT_STATES = frozenset({PetState.TALKING, PetState.GREETING, PetState.DEEP_NIGHT})


class Pet(QWidget):
    quit_selected = pyqtSignal()

    def __init__(
        self,
        *,
        bank: DialogueBank,
        scheduler: Scheduler,
        tracker: HarassmentTracker,
        config: Config,
        nickname: str,
        sprite_dir: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """
        Args:
            bank: 台词库（领域层）
            scheduler: 时钟触发器（领域层）
            tracker: 反骚扰追踪器（领域层）
            config: 用户配置（数据层）
            nickname: 当前昵称（04 §2.1 状态归属：从 config 派生但显式传入，避免
                每次 render 都读 config.user_nickname）
            sprite_dir: 状态立绘目录；不传则使用项目运行时 assets/sprites
            parent: Qt 对象树父节点
        """
        super().__init__(parent)
        self._bank = bank
        self._scheduler = scheduler
        self._tracker = tracker
        self._config = config
        self._nickname = nickname

        self._drag_offset: QPoint | None = None
        self._bubble: Bubble | None = None
        self._state: PetState = PetState.IDLE

        # 无边框 + 置顶 + 工具窗口（不占任务栏）
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(320, 480)

        self._sprite = Sprite(
            sprite_dir=sprite_dir or DEFAULT_SPRITE_DIR,
            emoji_frames=IDLE_FRAMES,
            parent=self,
        )

        # 落点：屏幕右下角上方一点
        screen = self.screen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.right() - self.width() - 40, geo.bottom() - self.height() - 40)

        # 定时切帧（idle 动画）
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._next_frame)
        self._anim_timer.start(600)

        # 台词立绘与气泡使用同一显示时长；重复反应会重启同一个 timer，
        # 不会留下旧 singleShot 提前把新状态拉回 IDLE。
        self._reaction_timer = QTimer(self)
        self._reaction_timer.setSingleShot(True)
        self._reaction_timer.setInterval(DIALOGUE_DISPLAY_MS)
        self._reaction_timer.timeout.connect(self._on_reaction_end)

        # HIDDEN 结束定时器（QTimer.singleShot 每次触发时重新起）
        self._hide_timer: QTimer | None = None

        # 订阅领域层 signal
        self._scheduler.idle_expired.connect(self.on_scheduler_idle_expired)
        self._scheduler.deep_night_entered.connect(self.on_scheduler_deep_night_entered)
        # 反骚扰 v0.2 默认封存（specs/01 §3.3）：只有 harassment_enabled=True 才接线，
        # 保险 1/3。默认关的情况下这条 signal 无人订阅。
        if self._config.harassment_enabled:
            self._tracker.harassment_detected.connect(self.on_tracker_harassment_detected)

    # ---------- 状态机 ----------
    def _transition_to(self, new_state: PetState) -> None:
        """集中状态转移（specs/04 §2.3 禁止散布 self._state = ...）。"""
        if new_state == self._state:
            return
        self._state = new_state
        if new_state in {PetState.HIDDEN, PetState.HARASSED}:
            self._reaction_timer.stop()
        if new_state == PetState.HIDDEN:
            self._sprite.set_state("hidden", fallback_text=HIDDEN_FRAME)
        elif new_state == PetState.IDLE:
            self._sprite.set_state("idle")
        elif new_state == PetState.TALKING:
            self._sprite.set_state("talking")
        elif new_state == PetState.GREETING:
            self._sprite.set_state("greeting")
        elif new_state == PetState.DEEP_NIGHT:
            self._sprite.set_state("deep_night")

    def _on_reaction_end(self) -> None:
        self._reaction_timer.stop()
        if self._state in TRANSIENT_STATES:
            self._transition_to(PetState.IDLE)

    # ---------- 动画 ----------
    def _next_frame(self) -> None:
        if self._state == PetState.HIDDEN:
            return
        self._sprite.advance_fallback_frame()

    # ---------- 说话 ----------
    def say(
        self,
        text: str,
        *,
        transient_state: PetState | None = PetState.TALKING,
    ) -> None:
        """静音开关生效时不冒泡（specs/04 §2.1 muted 状态）。"""
        if self._config.muted:
            return
        if transient_state is not None:
            self._transition_to(transient_state)
            self._reaction_timer.start()
        if self._bubble is not None:
            self._bubble.close()
        self._bubble = Bubble(text, anchor=self, duration_ms=DIALOGUE_DISPLAY_MS)
        self._bubble.show()

    def _say_from(
        self,
        key: str,
        *,
        transient_state: PetState | None = PetState.TALKING,
    ) -> None:
        """从 dialogue 挑一句并 say；缺 key 就静默。"""
        text = self._bank.render(key, user=self._nickname)
        if text is not None:
            self.say(text, transient_state=transient_state)

    # ---------- 槽：scheduler ----------
    def on_scheduler_idle_expired(self) -> None:
        """30 分钟无操作 → 姐姐属性冒头（specs/01 §3.5 idle_long）。"""
        if self._state == PetState.HIDDEN:
            return
        self._say_from("idle_long.L1")

    def on_scheduler_deep_night_entered(self) -> None:
        """进入深夜时段 → deep_night.L1（specs/01 §3.5）。"""
        if self._state == PetState.HIDDEN:
            return
        self._say_from("deep_night.L1", transient_state=PetState.DEEP_NIGHT)

    # ---------- 槽：harassment ----------
    def on_tracker_harassment_detected(self, level: int) -> None:
        """反骚扰三段式 UI 表现（specs/01 §3.3）。

        v0.2 默认封存：即便 signal 被别处手动 emit 触到这里，仍需空转（保险 3/3）。
        """
        if not self._config.harassment_enabled:
            return
        try:
            lv = HarassmentLevel(level)
        except ValueError:
            return
        if lv == HarassmentLevel.WARN:
            self._transition_to(PetState.HARASSED)
            self._say_from("harass_warn.L2", transient_state=None)
        elif lv == HarassmentLevel.BURST:
            self._transition_to(PetState.HARASSED)
            self._say_from("harass_burst.L3", transient_state=None)
        elif lv == HarassmentLevel.HIDE:
            self._transition_to(PetState.HIDDEN)
            if self._bubble is not None:
                self._bubble.close()
                self._bubble = None
            # 5 分钟后回 IDLE；tracker.is_hidden() 是 mouse 事件的判定源，
            # 此处 timer 只是主动把 UI 拉回来
            self._hide_timer = QTimer(self)
            self._hide_timer.setSingleShot(True)
            self._hide_timer.timeout.connect(self._on_hide_end)
            self._hide_timer.start(HIDE_DURATION_MS)

    def _on_hide_end(self) -> None:
        self._hide_timer = None
        self._transition_to(PetState.IDLE)

    # ---------- 交互：任何鼠标事件都算 activity + 视情况算 poke ----------
    def _record_interaction(self, poke_source: str) -> None:
        """一次交互 = 重置 idle + 视配置计入骚扰计数器。

        反骚扰 v0.2 默认封存（specs/01 §3.3）：源头切断喂给 tracker 的数据（保险 2/3）。
        """
        self._scheduler.on_user_activity()
        if self._config.harassment_enabled:
            self._tracker.on_poke(poke_source)

    def mousePressEvent(self, event: QMouseEvent | None) -> None:  # noqa: N802
        if event is None:
            return
        if self._tracker.is_hidden():
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._record_interaction("press")
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent | None) -> None:  # noqa: N802
        if event is None:
            return
        if self._tracker.is_hidden():
            event.ignore()
            return
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            if self._bubble is not None:
                self._bubble.reposition()
            # 不在拖拽里 record_interaction，避免连续移动 spam poke
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent | None) -> None:  # noqa: N802
        if event is None:
            return
        self._drag_offset = None
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent | None) -> None:  # noqa: N802
        if event is None:
            return
        if self._tracker.is_hidden():
            event.ignore()
            return
        self._record_interaction("double_click")
        self._greet()

    def _greet(self) -> None:
        self._say_from("greet.L1", transient_state=PetState.GREETING)

    def _request_quit(self) -> None:
        self.quit_selected.emit()

    def contextMenuEvent(self, event: QContextMenuEvent | None) -> None:  # noqa: N802
        if event is None:
            return
        if self._tracker.is_hidden():
            event.ignore()
            return
        self._record_interaction("right_click")

        menu = QMenu(self)

        act_hi = QAction("打招呼", self)
        act_hi.triggered.connect(self._greet)
        menu.addAction(act_hi)

        act_bye = QAction("再见", self)
        act_bye.triggered.connect(lambda: self._say_from("goodnight.L1"))
        menu.addAction(act_bye)

        menu.addSeparator()

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._request_quit)
        menu.addAction(act_quit)

        menu.exec(event.globalPos())
