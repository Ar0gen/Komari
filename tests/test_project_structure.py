"""结构自校验：仓库当前允许存在哪些文件，跟 03-roadmap.md 对齐。

改本文件的白名单时，**必须**同时改 `specs/03-roadmap.md §2` 对应版本的
"允许存在的文件清单"，两处字面保持一致。
"""

from __future__ import annotations

from pathlib import Path

# v0.1 允许清单（跟 03-roadmap.md §2 v0.1 节保持一致）
V0_1_ALLOWED_ROOT_PY: set[str] = {
    "main.py",
    "pet.py",
    "bubble.py",
    "assets_loader.py",
    "dialogue.py",
    "scheduler.py",
    "harassment.py",
    "config.py",
    "nickname_dialog.py",
    "sprite.py",
    "tray.py",
    "settings_window.py",
}
V0_1_ALLOWED_TEST_FILES: set[str] = {
    "test_project_structure.py",
    "test_assets_loader.py",
    "test_dialogue.py",
    "test_domain_headless.py",
    "test_scheduler.py",
    "test_harassment.py",
    "test_config.py",
    "test_pet_smoke.py",
    "test_main_wiring.py",
    "test_sprite.py",
    "test_tray.py",
}
V0_1_ALLOWED_TOP_LEVEL: set[str] = {
    # 三件套
    "main.py",
    "pet.py",
    "bubble.py",
    # 目录
    "specs",
    "tests",
    # 元文件
    "requirements.txt",
    "README.md",
    ".gitignore",
    # PR-1 破例前置（v0.2 工具链，允许在 v0.1 白名单下提前落，
    # 因为 pytest/ruff/mypy 配置早于 v0.2 领域代码存在是合理的）：
    "pyproject.toml",
    "requirements-dev.txt",
    # PR-2 破例前置（v0.2 数据层第一块，允许在 v0.1 白名单下提前落）：
    "assets_loader.py",
    "assets",
    # PR-3 破例前置（v0.2 领域层第一块）：
    "dialogue.py",
    # PR-4 破例前置（v0.2 领域层触发器）：
    "scheduler.py",
    # PR-5 破例前置（v0.2 领域层反骚扰）：
    "harassment.py",
    # PR-6 破例前置（v0.2 数据层用户配置）：
    "config.py",
    # PR-7 集成收官（v0.2 UI 层昵称弹窗，跟 pet.py / bubble.py 平级）：
    "nickname_dialog.py",
    # PR-9（v0.3 状态立绘加载与独立降级接口）：
    "sprite.py",
    # PR-10（v0.3 系统托盘与设置窗口）：
    "tray.py",
    "settings_window.py",
}

ROOT: Path = Path(__file__).parent.parent

# 这些目录由 .gitignore 或工具生成，可能存在也可能不存在，测试一律忽略
IGNORED_TOP_LEVEL: set[str] = {
    "env",
    "venv",
    ".venv",
    "data",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "build",
    "dist",
    ".vscode",
    ".idea",
    ".git",
    # 工具生成，跟业务无关
    ".claude",
    ".claude.json",
    "MEMORY.md",
}


def test_no_rogue_root_py() -> None:
    """根目录的 .py 文件必须全部在 v0.1 允许清单里。"""
    actual = {p.name for p in ROOT.glob("*.py")}
    extra = actual - V0_1_ALLOWED_ROOT_PY
    assert not extra, (
        f"根目录出现未登记的 .py：{sorted(extra)}；先改 specs/03-roadmap.md §v0.1 允许清单再落代码"
    )


def test_no_rogue_top_level() -> None:
    """根目录一级条目必须在允许清单里（忽略 gitignore/工具生成目录）。"""
    actual = {p.name for p in ROOT.iterdir() if p.name not in IGNORED_TOP_LEVEL}
    extra = actual - V0_1_ALLOWED_TOP_LEVEL
    assert not extra, (
        f"根目录出现未登记条目：{sorted(extra)}；先改 specs/03-roadmap.md §v0.1 允许清单再落"
    )


def test_tests_dir_v0_1_scope() -> None:
    """v0.1 阶段 tests/ 只允许结构自校验相关文件（其他测试等 v0.2 领域模块落地）。"""
    tests_dir = ROOT / "tests"
    if not tests_dir.exists():
        return
    actual = {p.name for p in tests_dir.iterdir() if p.name != "__pycache__"}
    extra = actual - V0_1_ALLOWED_TEST_FILES
    assert not extra, (
        f"tests/ 出现未登记文件：{sorted(extra)}；v0.1 阶段只允许 test_project_structure.py"
    )


def test_no_assets_dir_in_v0_1() -> None:
    """v0.1 明确禁止 v0.2 后续 PR 才该出现的文件。

    注：assets/ 从 PR-2 起允许（数据层第一块提前落），
    dialogue.py 从 PR-3 起允许（领域层第一块），
    scheduler.py 从 PR-4 起允许（领域层触发器），
    harassment.py 从 PR-5 起允许（领域层反骚扰），
    config.py 从 PR-6 起允许（数据层用户配置）。
    到此 v0.2 允许清单里的模块全部登记完毕；集成层（main.py wiring / 昵称弹窗
    / pet.py 迁移）仍待 PR-7+，但那些不涉及新增 root .py 文件。
    """
    # v0.2 计划中未登记的 root .py 文件在此列表；目前所有已批准模块都已允许。
    forbidden: dict[str, str] = {}
    hits = [f"{name}（{reason}）" for name, reason in forbidden.items() if (ROOT / name).exists()]
    assert not hits, f"v0.1 阶段禁止出现：{hits}"
