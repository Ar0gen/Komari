"""Config 单测：默认值 / 只读性 / IO 降级 / 字段级鲁棒 / 往返一致性。

对齐 specs/01 §3.2 §3.4 §3.6 默认值 + specs/02 §8.1 优雅降级 +
specs/04 §2.1 只读契约。
"""

from __future__ import annotations

import dataclasses
import json
import logging
from pathlib import Path

import pytest

from komari.infrastructure.config import Config, load_config, save_config

ROOT = Path(__file__).parent.parent


# ---------- A. 默认值（防 spec 漂移） ----------


def test_default_user_nickname_is_you() -> None:
    """specs/01 §3.2 默认昵称是"你"。"""
    assert Config().user_nickname == "你"


def test_default_deep_mode_is_false() -> None:
    """specs/01 §3.4 深度模式默认关。"""
    assert Config().deep_mode is False


def test_default_muted_is_false() -> None:
    """specs/04 §2.1 静音默认关。"""
    assert Config().muted is False


def test_default_allow_lewd_jokes_is_false() -> None:
    """specs/01 §3.6 胸部梗默认关。"""
    assert Config().allow_lewd_jokes is False


# ---------- B. 只读契约（04 §2.1） ----------


def test_config_is_frozen() -> None:
    """frozen dataclass：运行时改字段应 raise FrozenInstanceError。"""
    cfg = Config()
    with pytest.raises(dataclasses.FrozenInstanceError):
        cfg.muted = True  # type: ignore[misc]


# ---------- C. load_config 降级路径 ----------


def test_load_missing_file_returns_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """缺文件 → 默认 Config + log warning。"""
    caplog.set_level(logging.WARNING, logger="komari.infrastructure.config")
    cfg = load_config(tmp_path / "no-such.json")
    assert cfg == Config()
    assert any("缺失" in rec.message for rec in caplog.records)


def test_load_bad_json_returns_default(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """JSON 解析失败 → 默认 Config + log warning。"""
    caplog.set_level(logging.WARNING, logger="komari.infrastructure.config")
    p = tmp_path / "config.json"
    p.write_text("{ not json", encoding="utf-8")
    cfg = load_config(p)
    assert cfg == Config()
    assert any("解析失败" in rec.message for rec in caplog.records)


def test_load_non_dict_root_returns_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """顶层不是 dict（比如是 list）→ 默认 Config + log warning。"""
    caplog.set_level(logging.WARNING, logger="komari.infrastructure.config")
    p = tmp_path / "config.json"
    p.write_text('["not", "a", "dict"]', encoding="utf-8")
    cfg = load_config(p)
    assert cfg == Config()
    assert any("顶层不是 dict" in rec.message for rec in caplog.records)


# ---------- D. 字段级鲁棒（部分降级） ----------


def test_load_field_wrong_type_falls_back_to_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """单字段类型错 → 该字段走默认，其他字段仍然取用户值。"""
    caplog.set_level(logging.WARNING, logger="komari.infrastructure.config")
    p = tmp_path / "config.json"
    p.write_text(
        json.dumps(
            {
                "user_nickname": "温水",
                "muted": "yes",  # 字符串，非 bool
                "deep_mode": True,
                "allow_lewd_jokes": False,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert cfg.user_nickname == "温水"  # 好的字段保留
    assert cfg.muted is False  # 坏的字段走默认
    assert cfg.deep_mode is True
    assert any("muted" in rec.message and "类型" in rec.message for rec in caplog.records)


def test_load_missing_field_falls_back_to_default(tmp_path: Path) -> None:
    """老 config.json 里没某字段（比如后加了 allow_lewd_jokes）→ 该字段走默认。"""
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"user_nickname": "Alex"}), encoding="utf-8")
    cfg = load_config(p)
    assert cfg.user_nickname == "Alex"
    assert cfg.deep_mode is False
    assert cfg.muted is False
    assert cfg.allow_lewd_jokes is False


def test_load_unknown_field_is_ignored(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """未知字段（比如 forward compat 里 v0.3 加了 talk_interval）→ 静默忽略 + log info。"""
    caplog.set_level(logging.INFO, logger="komari.infrastructure.config")
    p = tmp_path / "config.json"
    p.write_text(
        json.dumps({"user_nickname": "你", "debug_flag": True, "future_field": 42}),
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert cfg == Config()  # 三个未知字段全被忽略，其他走默认
    assert any(
        "忽略未知字段" in rec.message and "debug_flag" in rec.message for rec in caplog.records
    )


# ---------- E. save + load 往返一致性 ----------


def test_save_then_load_roundtrip(tmp_path: Path) -> None:
    """save 出去再 load 回来应该等值。"""
    original = Config(user_nickname="温水", deep_mode=True, muted=False, allow_lewd_jokes=True)
    p = tmp_path / "config.json"
    save_config(p, original)
    loaded = load_config(p)
    assert loaded == original


def test_save_preserves_chinese_nickname(tmp_path: Path) -> None:
    """ensure_ascii=False 让中文昵称在文件里可读。"""
    p = tmp_path / "config.json"
    save_config(p, Config(user_nickname="小鞠"))
    text = p.read_text(encoding="utf-8")
    assert "小鞠" in text  # 不能出现 小黉


def test_save_is_valid_json(tmp_path: Path) -> None:
    """save 出去的文件应该是合法 JSON 且顶层是 dict。"""
    p = tmp_path / "config.json"
    save_config(p, Config(user_nickname="Alex", muted=True))
    parsed = json.loads(p.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    assert parsed["user_nickname"] == "Alex"
    assert parsed["muted"] is True


# ---------- F. 边界：bool vs int 陷阱 ----------


def test_load_int_in_bool_field_is_rejected(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """bool 字段拿到 int（比如 1/0）应视为类型错，不能被 isinstance(x, int) 骗过去。

    这条防 Python 里 bool 是 int 子类的坑：`isinstance(True, int) == True`。
    """
    caplog.set_level(logging.WARNING, logger="komari.infrastructure.config")
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"muted": 1}), encoding="utf-8")
    cfg = load_config(p)
    # 我们的类型契约是 bool；int 1 该走默认 False，不该被"当作 True"
    assert cfg.muted is False
