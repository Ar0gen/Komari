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
| v0.3 | 🚧 施工中 | 视觉与打包 | QMovie 立绘 / 系统托盘 / pyinstaller 单文件 |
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

- 立绘 / 帧动画：`QMovie` 优先加载 GIF，PNG / emoji 逐级降级；资源状态、帧数与 QA 契约见 `07-sprite-assets.md`
- 系统托盘图标 + 设置窗口
- pyinstaller `--noconsole --onefile` 打包
- 引入 pyinstaller 依赖

**不做**：

- 自动更新
- 跨平台（仍 Windows only）

**允许存在的文件清单**（在 v0.2 清单基础上新增）：

```
assets/sprites/                              # 立绘 / 帧序列资源
sprite.py                                    # 立绘加载与降级接口（UI 层）
tests/test_sprite.py                         # 立绘资源优先级与降级契约测试
tray.py                                      # 系统托盘（UI 层）
settings_window.py                           # 设置窗口（UI 层）
build.spec 或 pyinstaller 配置                # 打包脚本
```

---

## 3 · 平台支持路线

| 版本 | Windows 10/11 | macOS | Linux |
|---|---|---|---|
| v0.1 – v0.3 | ✅ 官方支持 | ⚠️ 跑得起来算赚到，不保证 | ⚠️ 同上 |
| v0.4+ | ✅ | 🎯 目标支持 | 🎯 目标支持 |

平台差异化代码要求见 `02-coding-spec.md` §10。

---

## 4 · 未来构想（v0.4+，非承诺）

- **🌟 Agent 化身模式（北极星）**：她替 Claude Code 告诉你 agent 在忙什么 —— 详见 `06-agent-avatar-mode.md`。**最终形态：双通道 · 陪写版**（她读状态、不劫持终端、不替 Claude 说话，Observer 而非 Controller）。这是产品的长期方向，v0.3 之前是**前置能力铺垫**（`dialogue.py` / `scheduler.py` / `PetState` 状态机 / 立绘），v0.4 才谈落地
- **LLM 台词**：本地台词兜底 + API（Claude / GPT / 本地小模型）扩写场景反应（跟化身模式解耦，可先后）
- **记忆系统**：她记得你上次说过什么、今天写了多久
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
