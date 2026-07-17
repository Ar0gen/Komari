# DesktopPet · Coding Spec

> Owner: 用户 / 起草: Claude
> 状态: **施工基线，所有 PR 必须过这份规范**
> 适用范围: `D:/Code/Python/DesktopPet/` 整个项目
>
> 本文件只写**长期不变的工程红线**（代码怎么写）。
> 架构约束（分层、依赖方向、状态归属、副作用）见 `04-architecture.md`。
> 版本节奏、每版做什么、不做什么，见 `03-roadmap.md`。

---

## 0 · 底层逻辑

一句话：**代码是给下一个人（包括三个月后的自己）看的，不是给编译器看的**。

三条铁律：

1. **保真优先** —— 台词、场景、名字，一切与角色相关的字面内容以 `specs/01-character-komari.md` 为准，不允许 OOC 脑补
2. **单一职责** —— 一个模块只做一件事；分层解耦的具体约束见 `04-architecture.md`
3. **可回滚** —— 每个 commit 单独能跑；不允许"我下一个 commit 就修"这种半成品

---

## 1 · 技术栈锁定

| 能力 | 唯一选型 | 版本约束 | 备注 |
|---|---|---|---|
| 语言 | Python | `>=3.11,<3.12` | conda env `Komari` 承载 |
| GUI | PyQt6 | `>=6.6,<7` | 全项目唯一 GUI 框架 |
| 结构化数据 | PyYAML | `>=6.0` | 台词、lore、可读配置 |
| 键鼠 idle 检测 | pynput | `>=1.7` | Windows 优先 |
| 打包分发（未来候选） | pyinstaller | `>=6.0` | v0.3 不引入；未来版本重新评审后才可落地 |
| 测试 | pytest | `>=8.0` | 保真校验必须要有 |
| 静态检查 | ruff | `>=0.5` | 代替 flake8 + isort |
| 格式化 | ruff format | 同上 | 代替 black，一个工具搞定 |
| 类型检查 | mypy | `>=1.10` | strict 模式，允许逐步开启 |

**引入时机**由 `03-roadmap.md` 决定；只要引入，就必须符合上表版本约束。

**禁止引入的东西**：

- ❌ tkinter / pygame / kivy（GUI 就用 PyQt6，不混用）
- ❌ requests / httpx（如需网络，走 stdlib `urllib` 先起，评审后再定 client）
- ❌ 任何 ML / LLM SDK 未经 spec 评审通过
- ❌ Poetry / uv（conda 已够，不多套一层）

---

## 2 · 目录结构（施工基线）

> 以下是**目标结构（v0.3 全量态）**，包含 v0.2+ 才引入的文件。
> **当前版本允许存在哪些文件**，见 `03-roadmap.md §2` 各版本的"允许文件清单"。
> 未在允许清单里的新文件 = 结构违规，走 `04 §6` + `05 §3` 流程。

```
DesktopPet/
├── main.py                         薄入口，只调用 komari.app.bootstrap.main()
├── komari/
│   ├── app/
│   │   └── bootstrap.py            QApplication 启动与依赖装配
│   ├── ui/
│   │   ├── pet.py                  宠物 Widget + 状态机
│   │   ├── bubble.py               对话气泡
│   │   ├── sprite.py               状态立绘
│   │   ├── tray.py                 系统托盘
│   │   ├── settings_window.py      设置窗口
│   │   └── nickname_dialog.py      首次昵称窗口
│   ├── domain/
│   │   ├── dialogue.py             台词选择与渲染
│   │   ├── scheduler.py            idle / 深夜触发
│   │   └── harassment.py           永久封存的反骚扰领域代码
│   └── infrastructure/
│       ├── config.py               配置读写
│       └── assets_loader.py        YAML / lore 加载
├── assets/                         静态资源
├── data/                           运行时状态（gitignore）
├── tests/                          pytest 用例（暂保持扁平）
├── specs/                          产品规格
├── pyproject.toml                  ruff / mypy / pytest 配置
├── requirements.txt                运行依赖
└── requirements-dev.txt            开发依赖
```

**约束**：

- 每个 `.py` 文件不超过 **300 行**（超了必须拆）
- 每个函数不超过 **100 行**（超了必须拆）
- 每个类不超过 **400 行**（超了必须拆）
- 根目录 `main.py` 只允许导入并调用 `komari.app.bootstrap.main`
- Python 包内跨层 import 必须使用 `komari.<layer>.<module>` 绝对导入，禁止依赖当前工作目录

---

## 3 · 代码风格

### 3.1 命名（低颗粒度对齐）

| 类型 | 规则 | 例子 |
|---|---|---|
| 模块 | 小写下划线 | `dialogue.py` |
| 类 | 大驼峰 | `Pet`, `Bubble`, `DialogueBank` |
| 函数 / 方法 | 小写下划线，动词开头 | `load_lines()`, `say_random()` |
| 常量 | 全大写下划线 | `IDLE_TIMEOUT_MS = 1800_000` |
| 私有属性 | 单下划线开头 | `self._drag_offset` |
| 类型别名 | 大驼峰 | `LineLevel = Literal["L0", "L1", "L2", "L3"]` |

**禁用**：拼音变量名、`data1` `tmp2` 这种、单字母（循环变量 `i` `j` 除外）。

### 3.2 类型注解

- **所有函数签名必须有类型注解**，返回值也要写（`-> None` 也要写）
- 用 Python 3.10+ 语法：`list[str]` 而不是 `List[str]`，`str | None` 而不是 `Optional[str]`
- 复杂类型抽 `TypeAlias`，别在签名里堆

```python
# 正例
def load_lines(path: Path) -> dict[str, dict[str, list[str]]]:
    ...

# 反例
def load_lines(path):
    ...
```

### 3.3 文档字符串

- **模块级**：一行简介，说清楚这个文件干什么
- **公开函数/类**：一行简介 + 参数返回值（复杂时才写完整 Google 风格）
- **私有函数**：如果名字够表达意图就不写；不够就补一行

```python
"""对话气泡：跟随宠物、几秒后自动淡出。"""  # 模块级


class Bubble(QWidget):
    """气泡窗口。锚定到 pet，显示一段短文本，超时自动关闭。"""

    def reposition(self) -> None:
        """把气泡对齐到宿主 anchor 的正上方。"""
        ...
```

### 3.4 导入顺序

用 `ruff` 自动排，人肉记住这个顺序：

1. `from __future__ import ...`
2. 标准库
3. 第三方库（PyQt6, yaml, pynput …）
4. 本项目相对导入

```python
from __future__ import annotations

import random
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QLabel, QWidget

from bubble import Bubble
from dialogue import DialogueBank
```

### 3.5 注释

- **写"为什么"，不写"是什么"** —— 代码本身已经说了"是什么"
- 中文注释可以，但技术术语保留英文（`ruff`、`QTimer`、`state machine`）
- 对齐已建立的项目风格：`pet.py` 里的 `# ---------- 拖拽 ----------` 分区标记继续用

---

## 4 · 保真规则（这是这个项目最特殊的一条）

**核心**：任何"她说的话 / 她的动作 / 她的名字"必须过 `specs/01-character-komari.md` 事实核对。

具体做法：

1. **禁止在 Python 代码里硬编码台词** —— 全部走 `assets/lines.yaml`
2. **禁止在代码里内联"角色事实"** —— 例如"148cm"、"文艺部"这类，需要用到时从 `assets/lore.yaml` 读，不写死
3. **台词 PR 三问自查**：
   - 这句话在原作里她会说吗？（结巴保真？语气保真？）
   - 有没有 OOC 直球？（女友设定下允许害羞亲密，禁止油腻撒娇）
   - `{user}` 替换后的结巴规则对不对？
4. **触发器场景必须映射到 spec §3.5 场景表**，新增场景必须先改 spec 再改代码

---

## 5 · 测试策略

### 5.1 覆盖优先级

| 层 | 覆盖率目标 | 策略 |
|---|---|---|
| `dialogue.py`（保真校验） | **100%** | 每条台词都要过：字数上限、占位符规则、L3 只允许在特定分组 |
| `scheduler.py`（触发器） | ≥ 80% | 用假时钟测 idle / 深夜 / 反骚扰计数 |
| `config.py` | ≥ 80% | 读写 + 默认值 + schema 校验 |
| `tests/test_project_structure.py`（结构自校验） | **100%** | 白名单方式，任何未登记文件出现即失败；跟 `03-roadmap.md` 允许清单双向同步 |
| `pet.py` `bubble.py` | 冒烟即可 | GUI 单测成本高，靠手动 QA + 场景清单 |

### 5.2 台词库单测样例（必写）

```python
# tests/test_dialogue.py
def test_all_lines_within_char_limit(lines: LinesYaml) -> None:
    """spec §7 规定单条台词 ≤ 30 字。"""
    for group, levels in lines.items():
        for level, texts in levels.items():
            for text in texts:
                assert len(text) <= 30, f"{group}.{level}: {text!r} 超长"


def test_l3_only_in_harass_burst(lines: LinesYaml) -> None:
    """spec §3.3：L3 只允许出现在 harass_burst 分组。"""
    for group, levels in lines.items():
        if "L3" in levels:
            assert group == "harass_burst", f"L3 泄漏到了 {group}"


def test_user_placeholder_stutter(bank: DialogueBank) -> None:
    """spec §3.2：{user} 替换时首字必须重复。"""
    rendered = bank.render("greet.L1", user="温水")
    assert "温、温水" in rendered or "温水" not in rendered
```

### 5.3 运行

```bash
conda activate Komari
pytest -v
ruff check .
ruff format --check .
mypy .
```

**PR 合入前四个都必须绿**，任一红就打回。

---

## 6 · Git 规范

### 6.1 分支

- `main` —— 稳定分支，只接 PR 合入
- `feat/<slug>` —— 新功能，例如 `feat/dialogue-bank`
- `fix/<slug>` —— 修 bug
- `chore/<slug>` —— 依赖 / 配置 / 文档

### 6.2 commit 信息（Conventional Commits）

```
<type>(<scope>): <subject>

<可选正文，说清楚为什么，不是是什么>
```

`type` ∈ `feat | fix | refactor | test | docs | chore | style`

例子：

```
feat(dialogue): 加载 YAML 台词库并支持 {user} 占位符

按 spec §7 实现分组 + 分级读取；结巴规则在渲染层做，
YAML 只存原始文本，方便后续换语言 / 换角色。

Closes #12
```

**反例**：`update`、`fix bug`、`123`、`.` —— 直接打回。

### 6.3 .gitignore（必须包含）

```
env/
data/
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
build/
dist/
*.spec
.vscode/
.idea/
```

---

## 7 · 依赖管理

- `requirements.txt` 只写**运行时依赖**，版本用 `>=` 松约束
- `requirements-dev.txt` 写测试/lint 依赖（pytest, ruff, mypy）
- 引入新依赖必须在 PR 描述里说：**为什么必须要**、**有没有轻量替代**、**是否有维护活跃度**
- **不允许 pip freeze 全量导出**，那会锁死 transitive dep

---

## 8 · 错误处理与日志

### 8.1 异常

- **不允许裸 `except:` 或 `except Exception:`** —— 必须指定异常类型
- 用户可能触发的边界（YAML 缺文件、config 读不到）必须**优雅降级**：给默认值 + 一条 log warning，不要闪退
- 内部编程错误（比如台词 key 拼错）**直接 raise**，好定位

### 8.2 日志

用标准库 `logging`，不用 `print`（除了 `main.py` 早期启动的临时输出）。

```python
import logging

logger = logging.getLogger(__name__)


def load_lines(path: Path) -> LinesYaml:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("台词库 %s 缺失，退回内置最小集", path)
        return _fallback_lines()
```

配置：`INFO` 级别默认写到 `data/pet.log`，`DEBUG` 只在开发时开。

---

## 9 · 性能与资源

桌宠是**长驻后台程序**，比一次性脚本更需要节制：

- **CPU 空闲时占用 < 1%** —— idle 定时器不允许小于 500ms
- **内存驻留 < 100 MB** —— 图片资源必须懒加载 + 缓存上限
- **无用户交互 30 分钟后**，动画帧率自动降到 1fps（省电池）
- 定时器**必须 parent 到 Widget**（不然 GC 掉就静默失效）
- 事件循环里**禁止阻塞调用**（`time.sleep`、`requests.get` 之类）—— 用 `QTimer.singleShot` 或 `QThread`

---

## 10 · 平台适配

- 当前支持平台由 `03-roadmap.md` 声明；本文件只规定**跨平台代码卫生**
- 路径全部用 `pathlib.Path`，禁止字符串拼接 `\` 或 `/`
- 文件 IO 显式写 `encoding="utf-8"`，别信默认（Windows 默认 GBK 会炸）
- 平台差异化代码必须集中在**一个模块内**（例如 `platform_shim.py`），业务代码不允许散布 `if sys.platform == "win32"`
- 引入平台特有 API（如 Win32 idle 检测）时，必须为不支持平台提供 fallback 或明确 `NotImplementedError`

---

## 11 · Definition of Done（每个 PR 自问）

一个 PR 能合并的前提：

- [ ] 功能对齐了 `specs/` 里的对应章节，没超出当前版本边界（见 `03-roadmap.md`）
- [ ] 新增/改动的代码有对应 pytest 用例
- [ ] `pytest / ruff / mypy` 四件套全绿
- [ ] `README.md` 或 spec 有相应更新（如果引入了新概念）
- [ ] commit 信息符合 §6.2
- [ ] 手动跑一次 `python main.py`，桌宠能起来、能拖、能退

---

## 12 · 长期红线（跟版本无关，永远不做）

- ❌ 不搞"AI 生成整段代码不 review 就合"
- ❌ 不做数据上报 / 埋点 / 遥测
- ❌ 不把用户配置（含昵称、聊天记录、按键日志）传出本机
- ❌ 不引入商业化 / 内购 / 抽卡

**"某个版本暂不做"** 属于路线图范畴，见 `03-roadmap.md`。

---

**End of Coding Spec**
