# DesktopPet · Roadmap

> Owner: 用户 / 起草: Claude
> 状态: **活文档**，每次版本节点更新
> 关系: 本文件承接 `02-coding-spec.md` 未覆盖的"版本节奏 / 每版做什么"

---

## 0 · 为什么单独一份

`02-coding-spec.md` 是**长期红线**（怎么写代码、怎么测试、怎么提 PR），不随版本变。
本文件是**时效性内容**（每个版本做什么、什么时候引入某个依赖、什么时候上某个平台），**版本升就在这里改**，spec 不动。

---

## 1 · 版本节奏（活）

| 版本 | 状态 | 目标 | 关键交付 |
|---|---|---|---|
| v0.1 | ✅ 完成 | 骨架 + 硬编码台词 | 透明置顶窗 / 拖拽 / 右键菜单 / 气泡 / 定时冒泡（硬编码列表） |
| v0.2 | ✅ 完成 | 台词库化 + 场景触发器 | YAML 台词 / dialogue 模块 / scheduler（idle/深夜）/ config 昵称 / 三个彩蛋；反骚扰代码永久封存 |
| v0.3 | ✅ 完成 | 视觉与桌面集成 | 9 状态立绘 / 系统托盘 / 设置窗口 |
| v0.4+ | 💭 构想 | LLM / 记忆 / 番茄钟 / 跨平台 | 见 §4 未来构想 |

---

## 2 · 各版本详细边界

### v0.1（当前）

**做**：

- `main.py / pet.py / bubble.py` 三件套
- 无边框透明置顶 + 拖拽 + 右键菜单 + 定时说话
- 台词**允许硬编码在代码里**（因为 dialogue 模块还没落地）
- 精灵用 emoji 占位

**不做**：

- YAML 台词库
- 场景触发器
- 反骚扰机制
- 用户配置
- 立绘 / 动画

**允许存在的文件清单**（根目录 + 一级子目录，不含 `.gitignore` 掉的）：

```
main.py / pet.py / bubble.py
specs/*.md
tests/test_project_structure.py   # 结构自校验，破例提前落（不依赖领域模块，独立于领域校验）
requirements.txt / README.md / .gitignore
```

任何其他 `.py`、`assets/`、`data/`、`config.py`、`dialogue.py`、`scheduler.py` 出现即违规。
新增文件前**先改本清单再动代码**（`05-ai-workflow.md §2.2` "spec 先行"）。

### v0.2

**做**：

- `dialogue.py` + `assets/lines.yaml`（按 `01-character-komari.md` §3.5 落地）
- `scheduler.py`：idle / 深夜 / 反骚扰三段式计数
- `config.py` + `data/config.json`：昵称、深度模式开关、静音
- 首次启动昵称输入弹窗
- 引入 PyYAML、pynput 依赖
- 三个彩蛋（文艺部推荐书 / 腐女藏书 / 饮水台）

**从 v0.1 迁移**：

- `pet.py` 里的硬编码 `LINES` 列表 → 迁到 `assets/lines.yaml`
- `pet.py` 里的 idle 定时器 → 迁到 `scheduler.py`

**允许存在的文件清单**（在 v0.1 清单基础上新增）：

```
dialogue.py / scheduler.py / config.py
assets/lines.yaml / assets/lore.yaml
data/                                        # 运行时状态目录，gitignore
tests/test_dialogue.py / tests/test_scheduler.py / tests/test_config.py
tests/test_domain_headless.py                # 04-architecture.md §5 硬校验
tests/conftest.py
pyproject.toml                               # ruff/mypy/pytest 配置
requirements-dev.txt                         # 测试/lint 依赖
```

### v0.3

**做**：

- 状态立绘：`QPixmap` 加载 9 张静态 PNG，GIF / emoji 作为兼容降级；资源状态、画布与 QA 契约见 `07-sprite-assets.md`
- 系统托盘图标 + 设置窗口

**不做**：

- 自动更新
- 打包、安装器、单文件发布与分发（整体移出 v0.3，后续版本待定）
- 跨平台（仍 Windows only）

**允许存在的文件清单**（在 v0.2 清单基础上新增）：

```
assets/sprites/                              # 立绘 / 帧序列资源
sprite.py                                    # 立绘加载与降级接口（UI 层）
tests/test_sprite.py                         # 立绘资源优先级与降级契约测试
tray.py                                      # 系统托盘（UI 层）
settings_window.py                           # 设置窗口（UI 层）
tests/test_tray.py                           # 托盘与设置窗口行为测试
```

#### PR-10 · 系统托盘与设置窗口

**托盘行为**：

- 托盘图标使用现有 `assets/sprites/idle.png`，不新增美术资源
- 菜单固定为“显示/隐藏小鞠”“设置”“退出”
- 单击托盘图标切换桌宠显示状态；菜单项文字跟随当前可见性更新
- “设置”重复触发时复用并激活同一个窗口，不创建多份表单
- “退出”调用应用层注入的退出回调；不在 `tray.py` 直接创建或销毁 `QApplication`
- `QSystemTrayIcon.isSystemTrayAvailable()` 为假时记录 warning 并跳过托盘，桌宠继续运行
- 托盘模式设置 `quitOnLastWindowClosed=False`，隐藏桌宠后关闭设置窗口不得意外结束进程
- 桌宠右键“退出”改为发出 `Pet.quit_selected` signal，由 `main.py` 连接 `app.quit()`；用户可见行为保持不变

**设置行为**：

- 表单只展示 `user_nickname / deep_mode / muted / allow_lewd_jokes`
- 永久封存的 `harassment_enabled` 不出现在界面；保存时保留载入值，不借 PR-10 改写兼容字段
- 保存时构造新的 frozen `Config` 并交给应用层回调写入 `data/config.json`
- 保存成功后提示“已保存，重启后生效”；PR-10 不做运行时热更新
- 取消或直接关闭窗口不得触发保存；空昵称保存为 `Config` 默认昵称“你”

**职责边界**：

- `settings_window.py` 只管理表单与新 `Config` 的构造，不直接读写文件
- `tray.py` 只管理托盘、菜单和窗口显隐，通过构造参数接收宠物窗口、设置窗口与退出回调
- `main.py` 负责托盘可用性探测、对象装配、`save_config` 回调和 Qt 对象保活
- PR-10 不包含运行时配置热更新、Agent hook 或新的状态立绘

#### v0.3 收工状态

- PR-9 状态立绘与运行时切换已完成
- PR-10 系统托盘与设置窗口已完成
- 原计划 PR-11 整体取消；v0.3 不引入 PyInstaller，不产生安装包或单文件发布物
- 打包与分发若重新启动，必须先确定目标版本并另行修改 spec，不默认归入 v0.4

#### v0.3 收工后结构整理

本次只调整 Python 源码位置与 import，不增加版本功能，不占用已取消的 PR-11 编号。

```text
main.py
komari/
├── __init__.py
├── app/
│   ├── __init__.py
│   └── bootstrap.py
├── ui/
│   ├── __init__.py
│   ├── pet.py
│   ├── bubble.py
│   ├── sprite.py
│   ├── tray.py
│   ├── settings_window.py
│   └── nickname_dialog.py
├── domain/
│   ├── __init__.py
│   ├── dialogue.py
│   ├── scheduler.py
│   └── harassment.py
└── infrastructure/
    ├── __init__.py
    ├── config.py
    └── assets_loader.py
```

- 根目录不再保留上述模块的兼容转发文件；所有调用方同步改为 `komari.*` import
- `assets/`、`data/`、`specs/`、`tests/` 保持原位置
- `python main.py` 启动方式保持不变
- 129 项既有测试必须在迁移后继续通过；结构测试负责禁止旧的根目录模块回流

---

## 3 · 平台支持路线

| 版本 | Windows 10/11 | macOS | Linux |
|---|---|---|---|
| v0.1 – v0.3 | ✅ 官方支持 | ⚠️ 跑得起来算赚到，不保证 | ⚠️ 同上 |
| v0.4+ | ✅ | 🎯 目标支持 | 🎯 目标支持 |

平台差异化代码要求见 `02-coding-spec.md` §10。

---

## 4 · 未来构想（v0.4+，非承诺）

- **🌟 Agent 化身模式（北极星）**：她替 Claude Code 告诉你 agent 在忙什么 —— 详见 `06-agent-avatar-mode.md`。**最终形态：双通道 · 陪写版**（她读状态、不劫持终端、不替 Claude 说话，Observer 而非 Controller）。这是产品的长期方向，截至 v0.3 完成**前置能力铺垫**（`dialogue.py` / `scheduler.py` / `PetState` 状态机 / 立绘），v0.4 才谈落地
- **LLM 台词**：本地台词兜底 + API（Claude / GPT / 本地小模型）扩写场景反应（跟化身模式解耦，可先后）
- **记忆系统**：她记得你上次说过什么、今天写了多久
- **打包与分发（版本待定）**：安装器、单文件发布、自动更新与持久配置目录统一另行设计；不属于 v0.3，也不自动归入 v0.4
- **番茄钟 / 摸鱼计时**：融入陪伴叙事，不做纯工具
- **多角色框架**：把"小鞠"抽象成一份 character pack，允许社区新增（**不改她本身的保真**）
- **可选语音**：非寺泽百花不可复刻，用可授权的合成或用户自备

**注意**：以上任何一条落地前，必须先起对应的 spec 文件（比如 `08-llm-integration.md`），走保真 + 隐私 + 边界三评审，再动代码。

---

## 5 · 版本升级 checklist

每次发新版前逐条打勾：

- [ ] 更新本文件 §1、§2 状态
- [ ] `02-coding-spec.md` 是否有需要**规则层面**的变化？（大概率没有，如有必须评审）
- [ ] `01-character-komari.md` 是否有场景 / 台词分组新增？
- [ ] `README.md` 玩法说明同步
- [ ] `requirements.txt` 反映新引入依赖
- [ ] 手动跑通完整 QA 场景清单

---

**End of Roadmap**
