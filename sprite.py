"""桌宠立绘加载器：单状态资源独立降级。"""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QMovie, QPixmap
from PyQt6.QtWidgets import QLabel, QWidget

if TYPE_CHECKING:
    from collections.abc import Sequence


class SpriteSource(Enum):
    PNG = "png"
    GIF = "gif"
    EMOJI = "emoji"


class Sprite(QLabel):
    """在固定 320×480 画布上显示当前状态立绘。"""

    def __init__(
        self,
        *,
        sprite_dir: Path,
        emoji_frames: Sequence[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if not emoji_frames:
            raise ValueError("emoji_frames must not be empty")
        self._sprite_dir = sprite_dir
        self._emoji_frames = tuple(emoji_frames)
        self._fallback_index = 0
        self._source = SpriteSource.EMOJI
        self._movie: QMovie | None = None

        self.setFixedSize(320, 480)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFont(QFont("Segoe UI Emoji", 72))
        self.set_state("idle")

    @property
    def source(self) -> SpriteSource:
        return self._source

    def set_state(self, state: str, *, fallback_text: str | None = None) -> None:
        pixmap = QPixmap(str(self._sprite_dir / f"{state}.png"))
        if not pixmap.isNull():
            self._clear_content()
            self.setPixmap(pixmap)
            self._source = SpriteSource.PNG
            return

        movie = QMovie(str(self._sprite_dir / f"{state}.gif"))
        if movie.isValid():
            self._clear_content()
            self._movie = movie
            self.setMovie(movie)
            movie.start()
            self._source = SpriteSource.GIF
            return

        movie.deleteLater()
        self._clear_content()
        self.setText(fallback_text or self._emoji_frames[self._fallback_index])
        self._source = SpriteSource.EMOJI

    def advance_fallback_frame(self) -> None:
        """仅 emoji 降级模式需要切帧。"""
        if self._source != SpriteSource.EMOJI:
            return
        self._fallback_index = (self._fallback_index + 1) % len(self._emoji_frames)
        self.setText(self._emoji_frames[self._fallback_index])

    def _clear_content(self) -> None:
        if self._movie is not None:
            self._movie.stop()
            self._movie = None
        self.clear()
