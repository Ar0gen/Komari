"""台词库 / lore 库加载器测试。

覆盖：
- specs/01 §5 台词库保真校验四条硬规则
- specs/01 §4.1 离线可用（缺文件降级）
"""

from __future__ import annotations

from pathlib import Path

import pytest

from komari.infrastructure.assets_loader import (
    LinesYaml,
    LoreYaml,
    _fallback_lines,
    _fallback_lore,
    load_lines,
    load_lore,
)

ROOT = Path(__file__).parent.parent
LINES_PATH = ROOT / "assets" / "lines.yaml"
LORE_PATH = ROOT / "assets" / "lore.yaml"

# specs/01 §5.3 禁用词表（女友向直球词汇）
BANNED_WORDS: tuple[str, ...] = ("亲爱的", "主人", "老公", "宝贝")

# specs/01 §5.4：L3 只允许出现在这个分组
L3_ALLOWED_GROUP: str = "harass_burst"

# specs/01 §5.2：单条台词字数上限
CHAR_LIMIT: int = 30


@pytest.fixture(scope="module")
def lines() -> LinesYaml:
    """真实加载 assets/lines.yaml。"""
    assert LINES_PATH.exists(), f"台词库缺失：{LINES_PATH}"
    return load_lines(LINES_PATH)


@pytest.fixture(scope="module")
def lore() -> LoreYaml:
    assert LORE_PATH.exists(), f"lore 库缺失：{LORE_PATH}"
    return load_lore(LORE_PATH)


# ---------- specs/01 §5 保真校验四条 ----------


def test_all_lines_within_char_limit(lines: LinesYaml) -> None:
    """§5.2：单条台词 ≤ 30 字（气泡显示 + 保真她说话短）。"""
    over: list[str] = []
    for group, levels in lines.items():
        for level, texts in levels.items():
            for text in texts:
                if len(text) > CHAR_LIMIT:
                    over.append(f"{group}.{level}: {text!r} ({len(text)} 字)")
    assert not over, f"以下台词超过 {CHAR_LIMIT} 字：\n" + "\n".join(over)


def test_l3_only_in_harass_burst(lines: LinesYaml) -> None:
    """§5.4：L3 台词整个产品只允许在 harass_burst 分组出现。"""
    leaks: list[str] = [
        group for group, levels in lines.items() if "L3" in levels and group != L3_ALLOWED_GROUP
    ]
    assert not leaks, f"L3 泄漏到非法分组：{leaks}"


def test_no_banned_words(lines: LinesYaml) -> None:
    """§5.3：禁用词表（亲爱的 / 主人 / 老公 / 宝贝）不允许出现。"""
    hits: list[str] = []
    for group, levels in lines.items():
        for level, texts in levels.items():
            for text in texts:
                for word in BANNED_WORDS:
                    if word in text:
                        hits.append(f"{group}.{level}: {text!r} 含 {word!r}")
    assert not hits, "禁用词命中：\n" + "\n".join(hits)


def test_user_placeholder_shape(lines: LinesYaml) -> None:
    """§5.1：{user} 占位符只出现在成对结构里（渲染层负责首字重复，本测只查结构）。

    含 {user} 的台词必须能被 str.format(user=...) 安全渲染 —— 也就是说：
    出现的 {...} 里除了 {user} 不能有其他占位符（避免 KeyError）。
    """
    invalid: list[str] = []
    for group, levels in lines.items():
        for level, texts in levels.items():
            for text in texts:
                if "{" not in text:
                    continue
                try:
                    text.format(user="测试")
                except (KeyError, IndexError, ValueError) as exc:
                    invalid.append(f"{group}.{level}: {text!r} 渲染失败：{exc}")
    assert not invalid, "占位符结构异常：\n" + "\n".join(invalid)


# ---------- specs/01 §4.1 离线可用 ----------


def test_load_lines_missing_file_fallback(tmp_path: Path) -> None:
    """缺文件时返回内置最小集，不 crash。"""
    result = load_lines(tmp_path / "nonexistent.yaml")
    assert result == _fallback_lines()
    assert "greet" in result, "fallback 至少要有 greet 分组"


def test_load_lines_bad_yaml_fallback(tmp_path: Path) -> None:
    """YAML 解析失败时降级。"""
    bad = tmp_path / "bad.yaml"
    bad.write_text("::not: valid: yaml: [", encoding="utf-8")
    result = load_lines(bad)
    assert result == _fallback_lines()


def test_load_lines_wrong_root_type_fallback(tmp_path: Path) -> None:
    """YAML 顶层不是 dict（比如 list）时降级。"""
    bad = tmp_path / "wrong_root.yaml"
    bad.write_text("- 一条字符串\n- 另一条\n", encoding="utf-8")
    result = load_lines(bad)
    assert result == _fallback_lines()


def test_load_lore_missing_file_fallback(tmp_path: Path) -> None:
    """lore 缺文件降级。"""
    result = load_lore(tmp_path / "nonexistent.yaml")
    assert result == _fallback_lore()
    assert "character" in result


# ---------- lore 骨架完整性 ----------


def test_lore_has_key_identity_fields(lore: LoreYaml) -> None:
    """lore 骨架至少包含身份字段（specs/01 §2.1 表格核心）。"""
    character = lore.get("character")
    assert isinstance(character, dict), "lore.character 必须是 dict"
    required = ("name_zh", "height_cm", "school", "club")
    missing = [k for k in required if k not in character]
    assert not missing, f"lore.character 缺字段：{missing}"


# ---------- 实际 lines.yaml 的最小丰度校验（防止空文件混过去） ----------


def test_lines_yaml_covers_v0_2_scope(lines: LinesYaml) -> None:
    """v0.2 场景表最低必要 group 都在（specs/01 §3.5 + roadmap v0.2）。"""
    required = (
        "first_launch",
        "morning",
        "greet",
        "goodnight",
        "flirt_shy",
        "jealous",
        "praised_shy",
        "idle_long",
        "deep_night",
        "harass_warn",
        "harass_burst",
    )
    missing = [g for g in required if g not in lines]
    assert not missing, f"v0.2 台词库缺 group：{missing}"
