"""桌宠主体：无边框透明置顶窗口 + 拖拽 + 右键菜单 + 定时说话。"""

from __future__ import annotations

import random

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QAction, QContextMenuEvent, QFont, QMouseEvent
from PyQt6.QtWidgets import QLabel, QMenu, QWidget

from bubble import Bubble

# v0.1 阶段：精灵用 emoji 占位表达"害羞女高中生"氛围，
# v0.3 会换成 QMovie/立绘（见 specs/03-roadmap.md）。
IDLE_FRAMES = ["🌸", "😳", "🙈", "📖"]

# v0.1 硬编码台词池，全部为 L0/L1 结巴（见 specs/01-character-komari.md §3.1、§5）。
# L2/L3 等 v0.2 dialogue.py 分层落地后再进；此处不允许出现 OOC 直球或其他角色专属台词。
LINES = [
    "嗯、嗯，我在。",
    "你、你回来啦。",
    "……今、今天也想陪你写代码。",
    "那、那个……你没事吧？",
    "……要、要不要休息一下？",
    "嗯……做、做得不错嘛。",
]


class Pet(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._drag_offset: QPoint | None = None
        self._bubble: Bubble | None = None

        # 无边框 + 置顶 + 工具窗口（不占任务栏）
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(120, 120)

        # 精灵：用 QLabel 承载 emoji，后续替换成 QMovie/QPixmap 即可
        self._sprite = QLabel(self)
        self._sprite.setFont(QFont("Segoe UI Emoji", 72))
        self._sprite.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sprite.setGeometry(0, 0, 120, 120)
        self._frame_index = 0
        self._sprite.setText(IDLE_FRAMES[0])

        # 落点：屏幕右下角上方一点
        screen = self.screen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.right() - 160, geo.bottom() - 200)

        # 定时切帧（idle 动画）
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._next_frame)
        self._anim_timer.start(600)

        # 定时冒泡说话
        self._talk_timer = QTimer(self)
        self._talk_timer.timeout.connect(self._say_random)
        self._talk_timer.start(8000)

    # ---------- 动画 ----------
    def _next_frame(self) -> None:
        self._frame_index = (self._frame_index + 1) % len(IDLE_FRAMES)
        self._sprite.setText(IDLE_FRAMES[self._frame_index])

    # ---------- 说话 ----------
    def _say_random(self) -> None:
        self.say(random.choice(LINES))

    def say(self, text: str) -> None:
        if self._bubble is not None:
            self._bubble.close()
        self._bubble = Bubble(text, anchor=self)
        self._bubble.show()

    # ---------- 拖拽 ----------
    def mousePressEvent(self, event: QMouseEvent | None) -> None:
        if event is None:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent | None) -> None:
        if event is None:
            return
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            if self._bubble is not None:
                self._bubble.reposition()
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent | None) -> None:
        if event is None:
            return
        self._drag_offset = None
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent | None) -> None:
        self._say_random()

    # ---------- 右键菜单 ----------
    def contextMenuEvent(self, event: QContextMenuEvent | None) -> None:
        if event is None:
            return
        menu = QMenu(self)

        act_hi = QAction("打招呼", self)
        act_hi.triggered.connect(lambda: self.say("嗯、嗯。你、你回来啦。"))
        menu.addAction(act_hi)

        act_next = QAction("下一句", self)
        act_next.triggered.connect(self._say_random)
        menu.addAction(act_next)

        menu.addSeparator()

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self.close)
        menu.addAction(act_quit)

        menu.exec(event.globalPos())
