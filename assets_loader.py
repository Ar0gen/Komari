"""数据层：YAML 台词库 / 角色事实库加载器。

只做 IO 与解析；台词选择、结巴渲染、场景触发都在领域层
（dialogue.py / scheduler.py 尚未落地）。

跟 specs/04-architecture.md §6 对齐：数据层禁止碰领域逻辑与 UI 依赖。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

# group.level -> [text, ...]
LinesYaml = dict[str, dict[str, list[str]]]
LoreYaml = dict[str, Any]


def load_lines(path: Path) -> LinesYaml:
    """加载 assets/lines.yaml。

    缺文件 / 解析失败时降级到内置最小集 + log warning，
    保 specs/01 §4.1 "离线可用是产品底线"。
    """
    if not path.exists():
        logger.warning("台词库 %s 缺失，退回内置最小集", path)
        return _fallback_lines()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        logger.warning("台词库 %s 解析失败：%s；退回内置最小集", path, exc)
        return _fallback_lines()
    if not isinstance(raw, dict):
        logger.warning("台词库 %s 顶层不是 dict；退回内置最小集", path)
        return _fallback_lines()
    return _normalize_lines(raw, path)


def load_lore(path: Path) -> LoreYaml:
    """加载 assets/lore.yaml。

    缺文件 / 解析失败时降级到内置最小集 + log warning。
    """
    if not path.exists():
        logger.warning("lore 库 %s 缺失，退回内置最小集", path)
        return _fallback_lore()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        logger.warning("lore 库 %s 解析失败：%s；退回内置最小集", path, exc)
        return _fallback_lore()
    if not isinstance(raw, dict):
        logger.warning("lore 库 %s 顶层不是 dict；退回内置最小集", path)
        return _fallback_lore()
    return raw


def _normalize_lines(raw: dict[str, Any], path: Path) -> LinesYaml:
    """把加载出来的原始 dict 结构校准成 LinesYaml 契约。

    结构不合的分组直接丢弃 + log warning（保持数据层"不闪退"的原则；
    真正的严格保真校验由 tests/test_assets_loader.py 兜底）。
    """
    normalized: LinesYaml = {}
    for group, levels in raw.items():
        if not isinstance(group, str) or not isinstance(levels, dict):
            logger.warning("台词库 %s 分组 %r 结构异常，跳过", path, group)
            continue
        level_map: dict[str, list[str]] = {}
        for level, texts in levels.items():
            if not isinstance(level, str) or not isinstance(texts, list):
                logger.warning("台词库 %s.%s 结构异常，跳过", group, level)
                continue
            level_map[level] = [t for t in texts if isinstance(t, str)]
        if level_map:
            normalized[group] = level_map
    return normalized


def _fallback_lines() -> LinesYaml:
    """内置最小集：够她开口不闪退，具体台词跟 specs/01 §3.5 保真。"""
    return {
        "greet": {
            "L0": ["嗯。"],
            "L1": ["嗯、嗯，我在。", "你、你回来啦。"],
        },
        "idle_long": {
            "L1": ["那、那个……你没事吧？"],
        },
    }


def _fallback_lore() -> LoreYaml:
    """内置最小 lore：只保关键身份字段，避免 UI 出现 KeyError。"""
    return {
        "character": {
            "name_zh": "小鞠 知花",
            "height_cm": 148,
            "club": "文艺部",
        }
    }
