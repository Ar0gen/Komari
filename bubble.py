"""对话气泡：跟随宠物、几秒后自动淡出。"""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPaintEvent, QPen
from PyQt6.QtWidgets import QLabel, QWidget


class Bubble(QWidget):
    def __init__(self, text: str, anchor: QWidget, duration_ms: int = 4000) -> None:
        super().__init__()
        self._anchor = anchor

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self._label = QLabel(text, self)
        self._label.setFont(QFont("Microsoft YaHei", 11))
        self._label.setStyleSheet("color: #222;")
        self._label.adjustSize()

        pad = 12
        w = self._label.width() + pad * 2
        h = self._label.height() + pad * 2 + 8  # 8 = 小尾巴留白
        self.resize(w, h)
        self._label.move(pad, pad)

        self.reposition()

        QTimer.singleShot(duration_ms, self.close)

    # ---------- 定位到宠物上方 ----------
    def reposition(self) -> None:
        ax = self._anchor.x()
        ay = self._anchor.y()
        aw = self._anchor.width()
        self.move(ax + aw // 2 - self.width() // 2, ay - self.height() + 8)

    # ---------- 画白底圆角 + 描边 ----------
    def paintEvent(self, event: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(1, 1, -1, -9)
        path = QPainterPath()
        path.addRoundedRect(rect.toRectF(), 10, 10)

        painter.setBrush(QColor(255, 255, 255, 235))
        painter.setPen(QPen(QColor(180, 180, 180), 1))
        painter.drawPath(path)

        # 小尾巴（指向宠物）
        cx = self.width() // 2
        by = self.height() - 9
        tail = QPainterPath()
        tail.moveTo(cx - 6, by)
        tail.lineTo(cx + 6, by)
        tail.lineTo(cx, by + 8)
        tail.closeSubpath()
        painter.drawPath(tail)
