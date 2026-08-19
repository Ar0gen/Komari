"""结构自校验：仓库当前允许存在哪些文件，跟 03-roadmap.md 对齐。

改本文件的白名单时，**必须**同时改 `specs/03-roadmap.md §2` 对应版本的
"允许存在的文件清单"，两处字面保持一致。
"""

from __future__ import annotations

from pathlib import Path

# v0.3 收工后最终源码布局（跟 03-roadmap.md §2 保持一致）
V0_1_ALLOWED_ROOT_PY: set[str] = {
    "main.py",
}
EXPECTED_PACKAGE_PY: set[str] = {
    "komari/__init__.py",
    "komari/app/__init__.py",
    "komari/app/bootstrap.py",
    "komari/ui/__init__.py",
    "komari/ui/pet.py",
    "komari/ui/bubble.py",
    "komari/ui/sprite.py",
    "komari/ui/tray.py",
    "komari/ui/settings_window.py",
    "komari/ui/nickname_dialog.py",
    "komari/domain/__init__.py",
    "komari/domain/dialogue.py",
    "komari/domain/scheduler.py",
    "komari/domain/harassment.py",
    "komari/infrastructure/__init__.py",
    "komari/infrastructure/config.py",
    "komari/infrastructure/assets_loader.py",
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
    # 薄入口
    "main.py",
    # 目录
    "specs",
    "tests",
    "komari",
    # 项目元文件
    "AGENTS.md",
    "README.md",
    "requirements.txt",
    ".gitignore",
    # PR-1 破例前置（v0.2 工具链，允许在 v0.1 白名单下提前落，
    # 因为 pytest/ruff/mypy 配置早于 v0.2 领域代码存在是合理的）：
    "pyproject.toml",
    "requirements-dev.txt",
    "assets",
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
    """根目录只保留薄 main.py，业务模块必须进入 komari 包。"""
    actual = {p.name for p in ROOT.glob("*.py")}
    extra = actual - V0_1_ALLOWED_ROOT_PY
    assert not extra, f"根目录出现未登记的 .py：{sorted(extra)}；业务模块必须进入 komari 分层包"


def test_layered_package_files_match_spec() -> None:
    """komari 包文件必须与 03-roadmap.md 的分层目录完全一致。"""
    package_root = ROOT / "komari"
    actual = (
        {
            path.relative_to(ROOT).as_posix()
            for path in package_root.rglob("*.py")
            if "__pycache__" not in path.parts
        }
        if package_root.exists()
        else set()
    )
    assert actual == EXPECTED_PACKAGE_PY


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
