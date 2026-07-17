"""领域层：台词选择 + 结巴渲染 + {user} 占位符替换。

不做文件 IO（构造时接受已解析的 LinesYaml），不依赖 Qt。
YAML 里的原始台词已经带结巴（specs/01 §3.1 "人写的自然，不做实时生成"）；
本模块只做"挑一条 + 替换 {user}"。

跟 specs/04-architecture.md §6 对齐：领域层禁止 Qt / IO / 时钟依赖。
随机数是允许的领域层副作用（§3.1），构造时可注入 Random 便于单测复现。
"""

from __future__ import annotations

import logging
import random
from typing import Literal

from komari.infrastructure.assets_loader import LinesYaml

logger = logging.getLogger(__name__)

# 结巴等级（specs/01 §3.1）
LineLevel = Literal["L0", "L1", "L2", "L3"]

# 昵称首字重复默认值（PR-5 config.py 落地前的 fallback）
DEFAULT_USER = "你"


def _stutter_user(user: str) -> str:
    """把昵称转成首字重复的结巴形式（specs/01 §3.2）。

    - 中文双字/三字：`温水` → `温、温水`
    - 中文单字：`你` → `你、你`
    - 英文：`Alex` → `A、Alex`
    - 空字符串：走 DEFAULT_USER
    """
    if not user:
        user = DEFAULT_USER
    return f"{user[0]}、{user}"


class DialogueBank:
    """台词库封装。构造时注入 LinesYaml，运行时只读。"""

    def __init__(
        self,
        lines: LinesYaml,
        *,
        rng: random.Random | None = None,
    ) -> None:
        """
        Args:
            lines: 已经从 YAML 加载好的台词库结构
            rng: 随机数发生器（依赖注入便于单测复现）；None 则用新的 Random 实例
        """
        self._lines = lines
        self._rng = rng if rng is not None else random.Random()

    def render(self, key: str, *, user: str = DEFAULT_USER) -> str | None:
        """从 `<group>.<level>` 分组里随机挑一条并渲染。

        Args:
            key: 形如 `greet.L1`（用点号分隔 group 和 level）
            user: 昵称，替换 `{user}` 占位符并按 §3.2 首字重复

        Returns:
            渲染后的字符串；分组 / 等级不存在或格式错返回 None。
            调用方自行降级（比如换个 group 再问），本方法不 raise，
            对齐 specs/01 §4.1 "离线可用是产品底线"。
        """
        parsed = self._parse_key(key)
        if parsed is None:
            return None
        group, level = parsed

        texts = self._lines.get(group, {}).get(level)
        if not texts:
            logger.warning("台词 key %r 不存在或为空", key)
            return None

        raw = self._rng.choice(texts)
        return self._render_text(raw, user)

    def has(self, key: str) -> bool:
        """`<group>.<level>` 是否有可用台词。"""
        parsed = self._parse_key(key)
        if parsed is None:
            return False
        group, level = parsed
        return bool(self._lines.get(group, {}).get(level))

    def groups(self) -> list[str]:
        """所有分组名（便于 scheduler 决策）。"""
        return list(self._lines.keys())

    # ---------- 内部工具 ----------

    @staticmethod
    def _parse_key(key: str) -> tuple[str, str] | None:
        """把 `group.level` 拆开；格式错返回 None。"""
        if not isinstance(key, str):
            return None
        parts = key.split(".")
        if len(parts) != 2:
            return None
        group, level = parts
        if not group or not level:
            return None
        return group, level

    @staticmethod
    def _render_text(raw: str, user: str) -> str:
        """把 `{user}` 占位符替换成结巴形式。

        不用 str.format —— 台词里有中文标点，format 太脆；用 str.replace 稳。
        """
        if "{user}" not in raw:
            return raw
        return raw.replace("{user}", _stutter_user(user))
