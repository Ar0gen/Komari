"""UI 层：可持久化、重启后生效的用户设置窗口。"""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from komari.infrastructure.config import Config
from komari.ui.nickname_dialog import DEFAULT_NICKNAME, MAX_NICKNAME_LEN


class SettingsWindow(QDialog):
    """编辑公开配置；保存由应用层注入的回调负责。"""

    def __init__(
        self,
        *,
        config: Config,
        save_fn: Callable[[Config], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._save_fn = save_fn

        self.setWindowTitle("小鞠 · 设置")
        self.setModal(False)

        self._nickname_edit = QLineEdit(config.user_nickname, self)
        self._nickname_edit.setMaxLength(MAX_NICKNAME_LEN)
        self._nickname_edit.setObjectName("nicknameEdit")

        self._deep_mode = QCheckBox("启用深度模式", self)
        self._deep_mode.setChecked(config.deep_mode)
        self._deep_mode.setObjectName("deepModeCheckBox")

        self._muted = QCheckBox("静音", self)
        self._muted.setChecked(config.muted)
        self._muted.setObjectName("mutedCheckBox")

        self._allow_lewd_jokes = QCheckBox("允许胸部彩蛋", self)
        self._allow_lewd_jokes.setChecked(config.allow_lewd_jokes)
        self._allow_lewd_jokes.setObjectName("lewdJokesCheckBox")

        form = QFormLayout()
        form.addRow("昵称", self._nickname_edit)
        form.addRow(self._deep_mode)
        form.addRow(self._muted)
        form.addRow(self._allow_lewd_jokes)

        self._status = QLabel("", self)
        self._status.setObjectName("saveStatus")

        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        self._buttons.accepted.connect(self._save)
        self._buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._status)
        layout.addWidget(self._buttons)

    def _save(self) -> None:
        nickname = self._nickname_edit.text().strip() or DEFAULT_NICKNAME
        updated = Config(
            user_nickname=nickname,
            deep_mode=self._deep_mode.isChecked(),
            muted=self._muted.isChecked(),
            allow_lewd_jokes=self._allow_lewd_jokes.isChecked(),
            harassment_enabled=self._config.harassment_enabled,
        )
        self._save_fn(updated)
        self._config = updated
        self._status.setText("已保存，重启后生效")
