"""UI 层：首次启动的昵称输入弹窗。

跟 specs/04-architecture.md §6 UI 层职责一致；跟 pet.py / bubble.py 平级。
弹窗自己不做落盘，落盘由 main.py 装配阶段调 save_config 完成
（数据层 / UI 层分离，04 §3.1 副作用集中）。

跟 specs/01-character-komari.md §3.2 对齐：默认昵称是"你"。
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

DEFAULT_NICKNAME = "你"  # specs/01 §3.2
MAX_NICKNAME_LEN = 20  # 保守上限，防用户填一整篇小作文


class NicknameDialog(QDialog):
    """首次启动时问一句"你叫我什么好"。

    - OK / 回车 → 返回用户输入（trim 后为空则回默认）
    - Cancel / ESC → 返回默认值"你"
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("小鞠 · 首次启动")
        self.setModal(True)

        prompt = QLabel(
            "你希望小鞠怎么称呼你？（留空的话她会喊你「你」）",
            self,
        )
        prompt.setWordWrap(True)

        self._edit = QLineEdit(self)
        self._edit.setPlaceholderText(DEFAULT_NICKNAME)
        self._edit.setMaxLength(MAX_NICKNAME_LEN)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(prompt)
        layout.addWidget(self._edit)
        layout.addWidget(buttons)

    def nickname(self) -> str:
        """当前输入的昵称；trim 后为空返回默认。"""
        raw = self._edit.text().strip()
        return raw if raw else DEFAULT_NICKNAME

    def keyPressEvent(self, event: QKeyEvent | None) -> None:  # noqa: N802 (Qt override)
        # ESC → 取消（走默认），QLineEdit 默认已经处理 Enter=accept
        if event is not None and event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)


def ask_nickname(parent: QWidget | None = None) -> str:
    """便捷函数：弹一次窗，返回用户选择的昵称（cancel/close → DEFAULT_NICKNAME）。"""
    dlg = NicknameDialog(parent)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return dlg.nickname()
    return DEFAULT_NICKNAME
