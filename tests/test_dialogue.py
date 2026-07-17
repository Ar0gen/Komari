"""DialogueBank 单测：选台词 / 结巴渲染 / 占位符 / 保真规则。

覆盖 specs/01 §3.1 结巴分级 + §3.2 昵称占位符 + §4.1 离线可用（不 raise）。
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from komari.domain.dialogue import DEFAULT_USER, DialogueBank, _stutter_user
from komari.infrastructure.assets_loader import LinesYaml, load_lines

ROOT = Path(__file__).parent.parent
LINES_PATH = ROOT / "assets" / "lines.yaml"


# ---------- Fixtures ----------


@pytest.fixture
def minimal_lines() -> LinesYaml:
    """人造最小 lines，便于精确控制预期。"""
    return {
        "greet": {
            "L0": ["嗯。", "好。"],
            "L1": ["嗯、嗯，我在。", "你、你回来啦。"],
        },
        "morning": {
            "L1": ["早、早安……{user}。"],
        },
        "harass_burst": {
            "L3": ["……し、死ね。"],
        },
    }


@pytest.fixture
def bank(minimal_lines: LinesYaml) -> DialogueBank:
    return DialogueBank(minimal_lines, rng=random.Random(42))


@pytest.fixture(scope="module")
def real_bank() -> DialogueBank:
    """真实加载 assets/lines.yaml，跑端到端验证。"""
    return DialogueBank(load_lines(LINES_PATH), rng=random.Random(42))


# ---------- A. 基础渲染 ----------


def test_render_returns_a_line_from_group_level(
    bank: DialogueBank, minimal_lines: LinesYaml
) -> None:
    """render 挑出来的必须是原 group.level 里存在的一条。"""
    result = bank.render("greet.L1")
    assert result in minimal_lines["greet"]["L1"]


def test_render_returns_none_for_missing_group(bank: DialogueBank) -> None:
    assert bank.render("nonexistent.L1") is None


def test_render_returns_none_for_missing_level(bank: DialogueBank) -> None:
    assert bank.render("greet.L9") is None


def test_render_bad_key_format_returns_none(bank: DialogueBank) -> None:
    """key 必须是 `group.level` 形式，其他一律返回 None（不 raise）。"""
    assert bank.render("foo") is None
    assert bank.render("a.b.c") is None
    assert bank.render(".") is None
    assert bank.render("") is None


# ---------- B. {user} 占位符渲染（specs/01 §3.2） ----------


def test_render_replaces_user_placeholder_chinese_double(bank: DialogueBank) -> None:
    """中文双字：`温水` → `温、温水`。"""
    result = bank.render("morning.L1", user="温水")
    assert result == "早、早安……温、温水。"


def test_render_replaces_user_placeholder_single_char(bank: DialogueBank) -> None:
    """单字：`你` → `你、你`。"""
    result = bank.render("morning.L1", user="你")
    assert result == "早、早安……你、你。"


def test_render_replaces_user_placeholder_english(bank: DialogueBank) -> None:
    """英文：`Alex` → `A、Alex`。"""
    result = bank.render("morning.L1", user="Alex")
    assert result == "早、早安……A、Alex。"


def test_render_uses_default_user_when_empty(bank: DialogueBank) -> None:
    """空 user → 走 DEFAULT_USER。"""
    result = bank.render("morning.L1", user="")
    assert result == f"早、早安……{DEFAULT_USER[0]}、{DEFAULT_USER}。"


# ---------- C. 结巴等级不越界 ----------


def test_render_l1_never_returns_l2_lines(bank: DialogueBank, minimal_lines: LinesYaml) -> None:
    """请求 L1 时永远不会拿到 L2 / L3 的话。跑 50 次样本。"""
    l1_lines = set(minimal_lines["greet"]["L1"])
    for _ in range(50):
        result = bank.render("greet.L1")
        assert result in l1_lines


def test_l3_only_reachable_via_harass_burst(bank: DialogueBank) -> None:
    """L3 内容只在 harass_burst.L3 能拿到。

    Q7-A 决策：dialogue.py 不做内容黑名单，保真源头在 YAML +
    tests/test_assets_loader.py::test_l3_only_in_harass_burst 已经把关。
    此测本质是"harass_burst.L3 能挑到 L3 内容"的正向断言。
    """
    result = bank.render("harass_burst.L3")
    assert result == "……し、死ね。"


# ---------- D. 随机可复现 ----------


def test_render_reproducible_with_seeded_rng(minimal_lines: LinesYaml) -> None:
    """同 seed 的 Random 挑出的应完全一致。"""
    bank_a = DialogueBank(minimal_lines, rng=random.Random(42))
    bank_b = DialogueBank(minimal_lines, rng=random.Random(42))
    seq_a = [bank_a.render("greet.L1") for _ in range(10)]
    seq_b = [bank_b.render("greet.L1") for _ in range(10)]
    assert seq_a == seq_b


# ---------- E. 契约 ----------


def test_has(bank: DialogueBank) -> None:
    assert bank.has("greet.L1") is True
    assert bank.has("greet.L0") is True
    assert bank.has("nonexistent.L1") is False
    assert bank.has("greet.L9") is False
    assert bank.has("bad-key") is False


def test_groups(bank: DialogueBank) -> None:
    assert set(bank.groups()) == {"greet", "morning", "harass_burst"}


def test_render_uses_real_lines_yaml(real_bank: DialogueBank) -> None:
    """端到端：真实台词库能挑出至少一条 greet.L1，且渲染无异常。"""
    for _ in range(10):
        result = real_bank.render("greet.L1", user="温水")
        assert result is not None
        assert len(result) > 0


# ---------- F. _stutter_user 首字重复的边界 ----------


def test_stutter_user_variants() -> None:
    """§3.2 首字重复规则的直接单测。"""
    assert _stutter_user("温水") == "温、温水"
    assert _stutter_user("你") == "你、你"
    assert _stutter_user("Alex") == "A、Alex"
    assert _stutter_user("小鞠知花") == "小、小鞠知花"
    assert _stutter_user("") == f"{DEFAULT_USER[0]}、{DEFAULT_USER}"
