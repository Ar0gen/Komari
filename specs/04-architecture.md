# Komari · Architecture Spec

> Owner: 用户 / 起草: Claude
> 状态: **长期原则 + 当前参考架构**
> 与 `02-coding-spec.md` 的边界：本文件回答“系统如何划分职责并演进”，coding-spec 回答“当前 Python 代码怎么写”。
>
> 核心结论：**技术职责分层与业务能力模块化同时存在；当前单体部署，边界允许演进。桌宠是当前载体，持续存在的 Companion Core 是长期产品核心。**

---

## 0 · 约束等级

本文件中的规则分为三级，评审时不得混用：

1. **长期原则**：保护人格连续性、隐私、依赖边界与故障隔离；除非产品定位改变，否则持续有效。
2. **可演进契约**：规定模块之间交换的领域语义；数据结构可以版本化，内部实现可以替换。
3. **版本参考实现**：目录、文件名、Qt 通信、JSONL 和进程数量等当前选择；只约束明确标注的版本。

具体文件名不是产品架构，单进程也不是领域规则。后续版本可以通过新 spec 修改参考实现，但必须说明迁移动机、兼容方式与降级行为。

长期稳定的是：外部协议不污染核心、状态有明确所有者、UI 不直接执行外部副作用、隐私权限不隐式扩大、单项能力可以降级。其余技术选择都应说明适用版本。

---

## 1 · 二维组织方式

### 1.1 分层图

```text
main.py
  └─ Application：装配 + 用例协调
       ├─ UI：桌宠、气泡、对话面板、托盘
       ├─ Domain：角色、情境、关系、行为规则
       └─ Infrastructure：配置、历史、网络、Agent Adapter

UI ─────────────→ Application service / presentation DTO
Application ────→ Domain
Infrastructure ─→ consumer-owned port / Domain value
Domain ─────────→ Python 标准库（Scheduler 的 QObject 为既有例外）
```

- **应用层**：`bootstrap.py` 负责装配；v0.4 起允许用例服务协调 UI、领域对象和基础设施端口，但不写角色规则或 UI 绘制。
- **UI 层**：只负责渲染和用户事件，不读文件、不访问网络、不解析 Agent 协议。
- **领域层**：拥有台词、关系、情境快照、行为优先级等纯规则，不依赖基础设施实现。
- **基础设施层**：实现配置、文件、数据库、网络 Provider 和外部协议 Adapter；可以实现领域 / 应用定义的接口，但不能反向操纵 UI。

`Companion Core` 是产品概念边界，不要求仓库中存在同名目录或独立进程。当前主要由 Domain 的稳定规则与 Application 的陪伴用例共同实现。

### 1.2 业务能力模块

技术职责分层之外，各层内部还要按业务能力组织：

| 能力 | 回答的问题 | 主要职责 |
|---|---|---|
| Identity | 她是谁？ | 人设、表达边界与身份连续性 |
| Relationship | 你们是什么关系？ | 关系阶段与可解释的变化依据 |
| Memory | 她记得什么？ | 对话、事实、经历、修正与遗忘语义 |
| Situation | 现在发生了什么？ | 多来源情境、来源、时效与可信度 |
| Behavior | 她现在想做什么？ | 打扰、优先级、冷却与表现意图 |
| Conversation | 怎样完成一次交流？ | 对话语义以及由 Application 组织的完整用例 |

例如长期可以同时存在 `domain/situation`、`app/reaction`、`infrastructure/sensors` 与 `ui/chat`。**分层控制依赖方向，能力模块控制变化范围；两者不能互相替代。**

Conversation 可以横跨技术层：人设与对话规则属于 Domain，组装请求、取消与重试属于 Application，Provider 属于 Infrastructure，面板属于 UI。不得为了目录整齐强迫一项完整能力落入单层。

### 1.3 长期依赖原则

- **禁止领域依赖基础设施**：`komari.domain` 不允许 import `komari.infrastructure`；领域层拿到的是值对象或抽象接口
- **禁止 UI 直连基础设施**：对话面板不直接调用 LLM Client，Pet 不直接 tail Agent 事件文件
- **Qt 边界**：`komari.domain.dialogue` **不允许** `import PyQt6.QtWidgets`；`komari.domain.scheduler` **不允许**引用 `Pet` 类
- **禁止跨层跳跃**：`komari.ui.pet` **不允许**直接 `open("assets/lines.yaml")`，必须走数据加载与领域接口
- **禁止循环依赖**：任何两个模块之间不允许互相 import；发现时应重新检查边界
- **同层可以横向依赖**：例如 `komari.ui.bubble` 可以被 `komari.ui.pet` import，因为都在 UI 层
- **端口由使用者一侧拥有**：Adapter 实现端口；核心不理解实现位于同进程、本地服务还是远程 API
- **厂商协议止于边界**：存储 schema、Hook 名称和传输格式不得扩散成领域语言

这些原则限制耦合，不规定每个类必须位于哪个具体文件。

### 1.4 v0.4 依赖装配

v0.4 的同步依赖优先走参数注入，不走全局单例：

```python
# 正例：komari/ui/pet.py 拿到 DialogueBank 实例作为构造参数
class Pet(QWidget):
    def __init__(self, bank: DialogueBank, scheduler: Scheduler) -> None:
        ...

# 反例：komari/ui/pet.py 里直接 from komari.domain.dialogue import default_bank
```

`komari.app.bootstrap` 负责当前版本的**装配**（wiring）：把 config → dialogue → scheduler → pet 一层一层构造好后注入；根目录 `main.py` 只负责调用它。未来可以替换装配方式，但依赖必须保持显式、可测试、可观察。

---

## 2 · 状态归属

### 2.1 状态分类与归属表

| 状态类型 | 归属 | 访问方式 |
|---|---|---|
| **用户配置**（昵称、深度模式开关、静音） | `config.py` 的 `Config` 对象 | 构造参数注入，只读 |
| **台词库内容** | `komari.domain.dialogue.DialogueBank` | 构造时加载，运行时只读 |
| **触发器计数**（骚扰计数、上次交互时间） | `scheduler.py` 的 `Scheduler` | 内部状态，对外只发 signal |
| **UI 瞬时状态**（拖拽偏移、气泡引用、当前动画帧） | 对应 Widget 类的 `self._xxx` | 私有属性，不外泄 |
| **状态机当前状态**（idle / talking / greeting / deep_night / hidden / harassed） | `komari.ui.pet.Pet._state` | 枚举 + 集中转移方法 |
| **当前情境**（时间 / 用户活动 / 媒体 / 多 Agent / 对话） | Situation 能力 | v0.4 使用 ContextEvent 归并为只读 `SituationSnapshot` |
| **关系阶段** | 领域层 `RelationshipState` | v0.4 固定初始值；未来只能由关系规则更新 |
| **聊天流水** | 基础设施层 History Repository | 应用服务读写；UI 不直接碰文件 |
| **模型请求状态** | 应用层 Conversation Service | 异步任务状态；UI 只订阅结果 |

### 2.2 状态所有权原则

- **禁止**隐式全局单例（`GLOBAL_CONFIG` / `singleton_bank` 都不允许）
- **禁止**无所有者的模块级可变变量（`current_user_name = "..."` 顶层这种）
- v0.4 Python 模块顶层只放常量（`IDLE_TIMEOUT_MS = 1800_000`）、类型别名、logger 实例和导入，不保存运行时可变状态
- v0.4 跨模块状态使用显式依赖或 Qt signal/slot；未来通信方式可以替换，但必须保留明确所有者和生命周期
- 应用级共享对象可以存在，但必须由 composition root 创建、拥有并显式传递，不能成为隐式 service locator

### 2.3 表现状态机（`komari/ui/pet.py`）

宠物的 UI 状态必须是**枚举 + 集中转移**：

```python
class PetState(Enum):
    IDLE = "idle"
    TALKING = "talking"
    GREETING = "greeting"       # 用户主动打招呼
    DEEP_NIGHT = "deep_night"   # 深夜提醒
    HIDDEN = "hidden"           # 反骚扰"跑掉"了
    HARASSED = "harassed"       # 破防中

class Pet(QWidget):
    def _transition_to(self, new_state: PetState) -> None:
        """所有状态切换必须走这里，禁止散布 self._state = ..."""
        ...
```

- **禁止**用 bool 标志组合（`is_talking + is_hidden + is_harassed`）—— 一定会漏组合
- **禁止**在别的方法里直接赋值 `self._state = ...`，只能通过 `_transition_to()`
- `TALKING / GREETING / DEEP_NIGHT` 是 4 秒瞬时状态，与默认气泡时长一致；到时统一经 `_transition_to(IDLE)` 恢复
- 瞬时状态期间出现新台词时重启 4 秒计时；计时结束不得冲掉后续进入的 `HIDDEN / HARASSED`

### 2.4 v0.4 多维状态约束

`PetState` 从 v0.4 起只代表最终视觉表现，不承担“用户在玩游戏”“Codex 在跑测试”“当前是深夜”等事实。事实进入 `SituationSnapshot`，行为协调器依据优先级与冷却输出 `ReactionIntent`，UI 再选择对应视觉状态。

- 禁止为每种情境组合增加 `PetState`（如 `GAMING_WHILE_TESTING_AT_NIGHT`）
- 禁止用一个 Agent 状态覆盖媒体、时间或对话状态
- 当前情境必须支持并存、来源隔离、TTL 过期和会话结束
- `ConversationHistory` 与 `RelationshipState` 不属于 UI 状态

---

## 3 · 副作用隔离

### 3.1 三类副作用与允许位置

| 副作用 | 允许位置 | 禁止位置 |
|---|---|---|
| 文件 IO | 数据层（`config.py` / `assets_loader`） | 领域层 / UI 层 |
| 时钟 / `datetime.now()` | 应用层（装配时）→ 注入到领域层 | 领域层内部**禁止**直接读时钟 |
| 随机数 `random.xxx` | 领域层（`komari.domain.dialogue` 挑台词） | UI 层禁止业务级 random |
| 网络 IO | 基础设施 Provider；由应用服务异步协调 | 领域层 / UI 线程 |
| 全局 print | `main.py` 早期启动的临时输出 | 其他一律 `logging` |

### 3.2 时钟依赖注入

`scheduler.py` 判断 "深夜" / "长时间无操作" 时**禁止**直接调 `datetime.now()`：

```python
# 正例
class Scheduler:
    def __init__(self, now_fn: Callable[[], datetime]) -> None:
        self._now = now_fn

    def is_deep_night(self) -> bool:
        return self._now().hour >= 23

# 反例：直接读时钟，单测没法用假时钟
class Scheduler:
    def is_deep_night(self) -> bool:
        return datetime.now().hour >= 23
```

**为什么**：这样 `test_scheduler.py` 可以传一个 `lambda: datetime(2026,1,1,23,30)` 进去，秒测。

### 3.3 IO 加载点

- YAML / lore / config 文件**只在初始化时加载一次**，之后是内存对象
- `komari.domain.dialogue` 拿到的是**已经解析好的 dict**，不是文件路径
- 运行时**禁止**热重载（v0.x 不做，v?.? 谈）

---

## 4 · 跨模块通信

### 4.1 v0.4 通信方式

1. **依赖注入**：构造时传入依赖，是**读**方向（下层给上层用）
2. **Qt signal/slot**：运行时事件，是**通知**方向（下层通知上层）

v0.4 **禁止**：直接 import 上层类、模块级可变共享、隐式单例和全局事件总线。本条用于控制当前复杂度，不是对未来通信技术的永久禁令。

未来可以使用队列、本地 socket 或 RPC。无论传输方式如何，都必须满足：状态所有者和生命周期明确、可测试可观察、支持超时或取消、不阻塞 UI、故障范围可控，并且不扩大敏感数据范围。

### 4.2 signal 命名约定

- signal 名：`过去时动词` → `pet_moved`、`bubble_closed`、`harassment_detected`、`idle_expired`
- slot 名：`on_<信号源>_<事件>` → `on_scheduler_idle_expired`
- 领域层的 signal 定义在领域类里，UI 层订阅；不允许反向

```python
# scheduler.py
class Scheduler(QObject):
    idle_expired = pyqtSignal()          # 无操作超时
    deep_night_entered = pyqtSignal()    # 进入深夜时段
    harassment_detected = pyqtSignal(int)  # 参数是级别 1/2/3

# pet.py
scheduler.idle_expired.connect(self.on_scheduler_idle_expired)
```

### 4.3 Qt 使用纪律

- **禁止**在事件循环里做阻塞调用（`time.sleep` / 同步 IO / 大文件读）—— 用 `QTimer.singleShot` 或 `QThread`
- 定时器**必须 parent 到 Widget**（不然 GC 掉就静默失效）
- QWidget 的 `paintEvent` 里**禁止**做业务判断，纯渲染
- 不允许在 `__init__` 里 `show()`，show 由应用层控制

---

## 5 · 领域层的"可脱离 GUI"要求

`komari.domain.dialogue` / `komari.domain.scheduler` 必须能在**没有 QApplication** 的情况下被 import 和调用。

**验收方法**（一个测试就能钉死）：

```python
# tests/test_domain_headless.py
def test_dialogue_bank_headless() -> None:
    """领域层不允许悄悄依赖 PyQt。"""
    import dialogue
    bank = dialogue.DialogueBank(lines={"greet": {"L0": ["嗯。"]}})
    assert bank.render("greet.L0") == "嗯。"
    # 没有 QApplication.instance() 也能跑通
```

如果这个测试挂了，说明领域层被 GUI 污染，必须修回来才能合入。

**唯一例外**：`Scheduler` 需要继承 `QObject` 才能发 signal —— 这条允许，因为 `QObject` 不需要 QApplication 实例就能构造。**不允许** `Scheduler` 依赖 `QWidget` 及其子类。

---

## 6 · v0.4 目录结构与职责参考

本节跟 `02-coding-spec.md` §2 的当前目录图对齐，只约束 v0.4 实施。表中的拟定文件名是规划参考，不是长期产品契约；实施计划可以在职责与依赖边界不变的前提下调整拆分。

| 文件 | 层 | 允许做 | 禁止做 |
|---|---|---|---|
| `main.py` | 应用 | 调用 `komari.app.bootstrap.main` | 装配细节、业务逻辑、UI 细节 |
| `komari/app/bootstrap.py` | 应用 | 装配、启动、退出 | 业务逻辑、UI 细节 |
| `komari/app/companion_service.py`（v0.4 拟定） | 应用 | 协调 ContextEvent、领域快照与 ReactionIntent | 解析厂商协议、UI 绘制 |
| `komari/app/conversation_service.py`（v0.4 拟定） | 应用 | 组装对话上下文、协调 Provider 与 History Repository | 持有 Provider 细节、人设规则 |
| `komari/ui/pet.py` | UI | 状态机、渲染、事件转发、拖拽 | IO、时钟、台词字符串 |
| `komari/ui/bubble.py` | UI | 气泡渲染、跟随定位、自动淡出 | 决定"该说什么"、时钟 |
| `komari/ui/chat_panel.py`（v0.4 拟定） | UI | 输入、最近消息呈现、取消 / 重试 | 直接网络请求、历史文件 IO |
| `komari/ui/sprite.py` | UI | 状态立绘加载与单状态降级 | 业务状态判定 |
| `komari/ui/tray.py` | UI | 托盘、菜单、窗口显隐 | 配置 IO、应用创建 |
| `komari/domain/dialogue.py` | 领域 | 台词选择、结巴渲染、`{user}` 替换、保真校验 | 文件 IO、Qt 依赖、时钟 |
| `komari/domain/scheduler.py` | 领域 | 计时、场景判定、发 signal | 文件 IO、UI 依赖 |
| `komari/domain/context.py`（v0.4 拟定） | 领域 | ContextEvent、SituationSnapshot、过期与归并规则 | IO、厂商 Hook 名、UI 依赖 |
| `komari/domain/companion.py`（v0.4 拟定） | 领域 | 情境 + 关系 → ReactionIntent | 文件 IO、网络、UI 依赖 |
| `komari/domain/relationship.py`（v0.4 拟定） | 领域 | RelationshipState；本版固定初始阶段 | 机械计数升级、隐私授权 |
| `komari/infrastructure/config.py` | 数据 | 读写 config.json、默认值、schema 校验 | 领域逻辑 |
| `komari/infrastructure/assets_loader.py` | 数据 | 加载 lines.yaml / lore.yaml | 领域逻辑、UI 依赖 |
| `komari/infrastructure/agent_events.py`（v0.4 拟定） | 数据 | 读取 / 轮转安全事件收件箱 | 角色行为、UI 依赖 |
| `komari/infrastructure/agent_adapters/`（v0.4 拟定） | 数据 | Codex / Claude 原始安全事件 → ContextEvent | 保存禁止字段、角色台词 |
| `komari/infrastructure/llm/`（v0.4 拟定） | 数据 | OpenAI-compatible Provider | 人设与关系决策 |
| `komari/infrastructure/chat_history.py`（v0.4 拟定） | 数据 | 本地聊天流水保存、恢复、损坏隔离 | 长期记忆提炼 |

新增文件必须**先明确所在层、所属能力和职责**，再动代码；`specs/` 里补一句话说明。

**新文件出现在仓库之前**：先改 `03-roadmap.md` 对应版本的"允许文件清单"，
再改代码。这一步属于 `05-ai-workflow.md §2.2` "spec 先行"的强制场景。
`tests/test_project_structure.py` 会用白名单方式硬拦未登记的新文件。

---

## 7 · 反面案例（这样写会被打回）

### 7.1 UI 层碰台词字符串

```python
# ❌ 反例：pet.py
class Pet(QWidget):
    def _say_random(self) -> None:
        lines = ["嗯、嗯。", "你、你回来啦。"]  # 硬编码，走 assets/lines.yaml
        self.say(random.choice(lines))
```

### 7.2 领域层碰 Qt

```python
# ❌ 反例：dialogue.py
from PyQt6.QtWidgets import QMessageBox  # 领域层不允许

class DialogueBank:
    def load(self, path: Path) -> None:
        try:
            ...
        except FileNotFoundError:
            QMessageBox.warning(None, "错误", "台词库缺失")  # UI 决策不该在这
```

### 7.3 领域层碰时钟

```python
# ❌ 反例：scheduler.py
from datetime import datetime

class Scheduler:
    def check(self) -> None:
        if datetime.now().hour >= 23:  # 直接读时钟，单测没法用
            ...
```

### 7.4 全局单例

```python
# ❌ 反例：dialogue.py 顶层
default_bank = DialogueBank.load("assets/lines.yaml")  # 模块级可变全局，禁

# ✅ 正例：main.py 装配时构造，注入到 Pet
bank = DialogueBank.load(Path("assets/lines.yaml"))
pet = Pet(bank=bank, scheduler=scheduler)
```

### 7.5 状态用 bool 组合

```python
# ❌ 反例：pet.py
self.is_talking = False
self.is_hidden = False
self.is_harassed = False
# 组合爆炸：talking+harassed？hidden+harassed？

# ✅ 正例
self._state = PetState.IDLE
self._transition_to(PetState.HARASSED)  # 一处集中管理
```

---

## 8 · Definition of Done（架构维度补充）

在 `02-coding-spec.md` §11 的 checklist 之上，本文件补：

- [ ] 新增/改动的模块说明了技术层、业务能力和状态所有者，没有反向依赖
- [ ] 状态归属清晰，没有引入全局单例或模块级可变变量
- [ ] 领域层没有 Qt / IO / 时钟依赖（跑一遍 `test_domain_headless.py`）
- [ ] 状态机变更走 `_transition_to()`，没有散布 `self._state = ...`
- [ ] v0.4 跨模块通信使用显式依赖或 signal/slot，没有反向 import
- [ ] 新接口固定的是领域语义，而不是当前 JSONL、Hook、Qt 或进程拓扑
- [ ] 规则已标明属于长期原则、可演进契约还是版本参考实现
- [ ] 外部能力失败时的影响范围和降级方式明确

---

## 9 · 部署演进

### 9.1 当前模块化单体

v0.4 优先在一个 Python 桌面进程中实现 UI、Application、Domain 与大部分 Infrastructure，不为尚未出现的规模提前建设分布式系统。Codex / Claude Hook 可以作为短生命周期写入器存在，但不是 Companion Core 的组成部分。

### 9.2 拆分条件

能力出现以下情况时，可以通过后续 spec 拆为独立进程或服务：

- 长期占用明显的 CPU、GPU 或内存；
- 崩溃风险不应拖垮桌宠；
- 需要独立的操作系统权限或隐私沙箱；
- 生命周期与桌宠 UI 不一致；
- 需要被桌宠、语音、移动端等多个载体共享。

架构不预先规定服务数量，也不鼓励按每个来源机械拆进程。部署方式改变时应优先替换 Adapter；若领域语义也必须变化，则使用版本化契约迁移。

---

**End of Architecture Spec**
