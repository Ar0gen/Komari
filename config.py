"""数据层：用户配置读写。

跟 specs/04-architecture.md §6 对齐：数据层禁止碰领域逻辑与 UI 依赖。
跟 specs/04 §2.1 对齐：Config 是"用户配置"状态归属，构造参数注入 + 只读。
跟 specs/02 §8.1 对齐：缺文件 / 解析失败 / 字段类型错都优雅降级到默认值 + log。

字段默认值锚点：
  · user_nickname="你"        → specs/01 §3.2
  · deep_mode=False           → specs/01 §3.4（隐藏开关，默认关）
  · muted=False               → specs/04 §2.1 状态归属表
  · allow_lewd_jokes=False    → specs/01 §3.6（胸部梗默认关闭）
  · harassment_enabled=False  → specs/01 §3.3（v0.2 默认封存，poke 语义待打磨）
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Config:
    """用户配置值对象。frozen=True 强制运行时不可变（04 §2.1 "只读"）。

    加字段时：直接在这里加，`load_config` 的字段级降级会自动兜住老 config.json
    里没这个字段的情形（forward compat）。
    """

    user_nickname: str = "你"
    deep_mode: bool = False
    muted: bool = False
    allow_lewd_jokes: bool = False
    harassment_enabled: bool = False  # v0.2 默认关；见 specs/01 §3.3 "v0.2 实现状态"


def load_config(path: Path) -> Config:
    """加载 config.json；失败一律降级到默认值 + log warning。

    降级颗粒度：
      · 缺文件 / 顶层非 dict / JSON 解析失败 → 整个走 Config()
      · 单字段类型错 / 未知字段 → 该字段走默认，别的字段仍然取用户值
      · 多余字段（forward/backward compat）→ 静默忽略
    """
    if not path.exists():
        logger.warning("config %s 缺失，退回默认配置", path)
        return Config()

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.warning("config %s 解析失败：%s；退回默认配置", path, exc)
        return Config()

    if not isinstance(raw, dict):
        logger.warning("config %s 顶层不是 dict；退回默认配置", path)
        return Config()

    return _from_raw(raw, path)


def save_config(path: Path, config: Config) -> None:
    """把 Config 序列化写回 config.json。ensure_ascii=False 让中文昵称可读。

    调用方负责保证 path.parent 存在（data/ 目录由 main.py 装配阶段建，
    不在数据层做 mkdir，避免副作用扩散）。
    """
    payload = {f.name: getattr(config, f.name) for f in fields(config)}
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _from_raw(raw: dict[str, Any], path: Path) -> Config:
    """把 raw dict 逐字段翻译成 Config；类型错的字段走默认。

    这里刻意不 unpack Config(**raw)：那样任何未知字段都会 raise，
    我们要 forward compat（多余字段忽略）+ 字段级降级（类型错不全崩）。
    """
    defaults = Config()
    kwargs: dict[str, Any] = {}
    for f in fields(defaults):
        default = getattr(defaults, f.name)
        if f.name not in raw:
            # 老 config.json 里没这个新字段：静默用默认
            kwargs[f.name] = default
            continue
        value = raw[f.name]
        expected_type = type(default)
        # 特别小心 bool：bool 是 int 的子类，用 isinstance(x, int) 会误伤 True/False
        if not isinstance(value, expected_type) or (
            expected_type is int and isinstance(value, bool)
        ):
            logger.warning(
                "config %s 字段 %r 类型不对（拿到 %s，预期 %s），走默认值",
                path,
                f.name,
                type(value).__name__,
                expected_type.__name__,
            )
            kwargs[f.name] = default
        else:
            kwargs[f.name] = value

    # 提示未知字段（不 raise，只 log —— forward compat 关键）
    unknown = set(raw) - {f.name for f in fields(defaults)}
    if unknown:
        logger.info("config %s 忽略未知字段：%s", path, sorted(unknown))

    return Config(**kwargs)
