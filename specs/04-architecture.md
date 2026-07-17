# DesktopPet · Architecture Spec

> Owner: 用户 / 起草: Claude
> 状态: **长期规范** —— 分层 / 依赖方向 / 状态归属 / 副作用 / Qt 使用纪律
> 与 `02-coding-spec.md` 的边界：本文件回答"**代码怎么组织**"，coding-spec 回答"**代码怎么写**"
>
> 一句话原则：**桌宠是长驻事件驱动 GUI 程序，最容易烂在"什么都能碰什么"。这份 spec 就是防大泥球的抓手。**

---

## 0 · 底层逻辑

三条铁律：

1. **分层单向** —— 依赖方向严格一致，禁止反向、禁止跨层跳跃
2. **状态归位** —— 每类状态只有一个归属模块，其他模块通过明确接口访问
3. **副作用集中** —— IO / 时钟 / 随机数是"污染源"，必须集中在指定层，不允许散布到纯逻辑里

违背任一条都是架构问题，不是风格问题，PR 直接打回，不走"下一个 commit 再修"这种半成品。

---

## 1 · 分层与依赖方向

### 1.1 分层图

```
┌─────────────────────────────────────────────────┐
│  应用层（Application）                            │
│  ├─ main.py（薄入口）                            │
│  ├─ komari/app/bootstrap.py                     │
│  └─ 只做：起 QApplication、装配主 Widget、退出   │
└─────────────────────────────────────────────────┘
                     │ 只依赖 ↓
┌─────────────────────────────────────────────────┐
│  UI 层（Presentation）                           │
│  ├─ komari/ui/pet.py       状态机 + 交互         │
│  ├─ komari/ui/bubble.py    对话气泡              │
│  ├─ komari/ui/sprite.py    状态立绘              │
│  ├─ komari/ui/tray.py      托盘与窗口协调         │
│  └─ 只做：渲染、事件接收、发 signal              │
└─────────────────────────────────────────────────┘
                     │ 只依赖 ↓
┌─────────────────────────────────────────────────┐
│  领域层（Domain）                                │
│  ├─ komari/domain/scheduler.py   idle / 深夜      │
│  ├─ komari/domain/dialogue.py    台词 + 结巴      │
│  ├─ komari/domain/harassment.py  永久封存代码     │
│  └─ 只做：纯逻辑，无 Qt 依赖，可脱离 GUI 跑单测   │
└─────────────────────────────────────────────────┘
                     │ 只依赖 ↓
┌─────────────────────────────────────────────────┐
│  数据层（Infrastructure）                         │
│  ├─ komari/infrastructure/config.py              │
│  ├─ komari/infrastructure/assets_loader.py       │
│  └─ 只做：IO / 序列化 / schema 校验              │
└─────────────────────────────────────────────────┘
                     │ 只依赖 ↓
             Python 标准库 · 第三方库
```

### 1.2 铁律

- **禁止反向依赖**：`komari.domain.dialogue` **不允许** `import PyQt6.QtWidgets`；`komari.domain.scheduler` **不允许**引用 `Pet` 类
- **禁止跨层跳跃**：`komari.ui.pet` **不允许**直接 `open("assets/lines.yaml")`，必须走数据加载与领域接口
- **禁止循环依赖**：任何两个模块之间不允许互相 import；发现就说明分层错了
- **同层可以横向依赖**：例如 `komari.ui.bubble` 可以被 `komari.ui.pet` import，因为都在 UI 层

### 1.3 依赖注入

跨层调用**只走参数注入**，不走全局单例：

```python
# 正例：komari/ui/pet.py 拿到 DialogueBank 实例作为构造参数
class Pet(QWidget):
    def __init__(self, bank: DialogueBank, scheduler: Scheduler) -> None:
        ...

# 反例：komari/ui/pet.py 里直接 from komari.domain.dialogue import default_bank
```

`komari.app.bootstrap` 负责**装配**（wiring）：把 config → dialogue → scheduler → pet 一层一层构造好后注入；根目录 `main.py` 只负责调用它。这样每一层都能独立测试。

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

### 2.2 铁律

- **禁止**全局单例（`GLOBAL_CONFIG` / `singleton_bank` 都不允许）
- **禁止**模块级可变变量（`current_user_name = "..."` 顶层这种）
- 模块级**只允许**：常量（`IDLE_TIMEOUT_MS = 1800_000`）、类型别名、logger 实例、导入
- 跨模块传状态用**依赖注入 + Qt signal/slot**，两条路，别的都不许

### 2.3 状态机（`komari/ui/pet.py`）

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

---

## 3 · 副作用隔离

### 3.1 三类副作用与允许位置

| 副作用 | 允许位置 | 禁止位置 |
|---|---|---|
| 文件 IO | 数据层（`config.py` / `assets_loader`） | 领域层 / UI 层 |
| 时钟 / `datetime.now()` | 应用层（装配时）→ 注入到领域层 | 领域层内部**禁止**直接读时钟 |
| 随机数 `random.xxx` | 领域层（`komari.domain.dialogue` 挑台词） | UI 层禁止业务级 random |
| 网络 IO | 暂无（v0.x 无网络需求） | 全部禁止 |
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

### 4.1 通信方式（只有两条）

1. **依赖注入**：构造时传入依赖，是**读**方向（下层给上层用）
2. **Qt signal/slot**：运行时事件，是**通知**方向（下层通知上层）

**禁止**：直接 import 上层类、模块级可变共享、单例、全局事件总线（v0.x 阶段不需要）。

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

## 6 · 目录结构与文件职责

（跟 `02-coding-spec.md` §2 的目录图对齐，本文件补充**职责边界**）

| 文件 | 层 | 允许做 | 禁止做 |
|---|---|---|---|
| `main.py` | 应用 | 调用 `komari.app.bootstrap.main` | 装配细节、业务逻辑、UI 细节 |
| `komari/app/bootstrap.py` | 应用 | 装配、启动、退出 | 业务逻辑、UI 细节 |
| `komari/ui/pet.py` | UI | 状态机、渲染、事件转发、拖拽 | IO、时钟、台词字符串 |
| `komari/ui/bubble.py` | UI | 气泡渲染、跟随定位、自动淡出 | 决定"该说什么"、时钟 |
| `komari/ui/sprite.py` | UI | 状态立绘加载与单状态降级 | 业务状态判定 |
| `komari/ui/tray.py` | UI | 托盘、菜单、窗口显隐 | 配置 IO、应用创建 |
| `komari/domain/dialogue.py` | 领域 | 台词选择、结巴渲染、`{user}` 替换、保真校验 | 文件 IO、Qt 依赖、时钟 |
| `komari/domain/scheduler.py` | 领域 | 计时、场景判定、发 signal | 文件 IO、UI 依赖 |
| `avatar.py`（v0.4+，见 06） | 领域 | Agent 状态映射、Loop 计数、发 signal | 文件 IO、UI 依赖、hook 原始协议解析 |
| `komari/infrastructure/config.py` | 数据 | 读写 config.json、默认值、schema 校验 | 领域逻辑 |
| `komari/infrastructure/assets_loader.py` | 数据 | 加载 lines.yaml / lore.yaml | 领域逻辑、UI 依赖 |
| `agent_state.py`（v0.4+，见 06） | 数据 | tail `data/agent_state.jsonl`、解析 JSON、发原始事件 | 领域逻辑、UI 依赖 |

新增文件必须**先明确所在层 + 职责**，再动代码；`specs/` 里补一句话说明。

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

- [ ] 新增/改动的模块符合 §1.1 分层图，没有反向依赖
- [ ] 状态归属清晰，没有引入全局单例或模块级可变变量
- [ ] 领域层没有 Qt / IO / 时钟依赖（跑一遍 `test_domain_headless.py`）
- [ ] 状态机变更走 `_transition_to()`，没有散布 `self._state = ...`
- [ ] 跨模块通信只用"注入 + signal/slot"，没有反向 import

---

**End of Architecture Spec**
