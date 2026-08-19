# [DEPRECATED] 小鞠知花 · Claude Agent 化身模式 · Historical Spec

> Owner: 用户 / 起草: Claude
> 状态: **已废弃，仅作历史决策记录**
> 废弃原因: 产品已从“陪写代码的 Claude 化身”转向“持续生活在电脑里的小鞠”；Agent 只是环境感知来源之一，且首批必须同时支持 Codex 与 Claude。
> 当前规范: `08-conversation-and-context.md`（统一情境核心）与 `09-agent-context-adapters.md`（Codex / Claude 适配）
> 本文件从 2026-08-19 起不再具有约束力；下文的“锁定”“永久”等措辞只代表旧方案当时的决策，不得用于评审新实现。
> 关系:
> - 承接 `01-character-komari.md`：化身模式是"她"在做的**具体场景**，人设 / 结巴 / 反骚扰底色**全部继承**，不重写
> - 承接 `04-architecture.md`：本文件定义 Agent 化身相关模块的**接口与协议**，模块的层归属见 04
> - 落地版本节奏见 `03-roadmap.md`
>
> **一句话原则**：她**不是** AI 助手；她是**你的害羞女朋友，替 Claude 转告**。所有表达都必须过"害羞结巴 + 少女笨拙"这层滤镜，禁止滑成"助理式播报"。

---

## 0 · 底层逻辑

一句话：**小鞠是 agent → 用户之间的人格化界面**。

四条铁律：

1. **保真优先** —— 化身模式的所有台词、动作，必须跟 `01-character-komari.md` 的人设完全一致；"Claude 在跑测试"这种事实播报必须过她的"害羞结巴 + 小心翼翼靠近"滤镜（"让、让我看看……嗯，好像在跑测试"），禁止"正在执行 pytest 命令"式助理直球
2. **陪伴是底色** —— 化身模式**不改**她的陪伴属性，Agent 挂了 / 用户没开 agent，她还是能独立陪你写代码。她**不是 agent 的插件**，是"能同时做两件事的同一个女朋友"
3. **状态源可拔** —— Agent 状态从**外部注入**，领域层拿到的是**已经翻译好的领域事件**，不允许在领域层解析 Claude Code hook 原始格式（保 04 分层）
4. **Observer 原则** —— 小鞠**只读** agent 状态、**只表达**观察结果。任何"替 Claude 做决策 / 复述 Claude 完整回复 / 代理用户输入到 Claude / 反向控制 Claude"的动作都是根本性违规，PR 直接打回，不走"下一个 commit 修"这种半成品

---

## 1 · 定位（跟 `01-character-komari.md` 的关系）

### 1.1 一句话

> **陪伴模式**：她**看着**你写代码；**化身模式**：她**替 Claude 告诉**你正在发生什么。**同一个人**、**同一份人设**、**同一份底色**。

### 1.2 关键决策记录

三个决策，事后翻这份文档就知道当时为什么选它：

#### 决策 1：定位升级方式 → **C · 化身是陪伴的延伸**

- **不选 A（全面转向）**：那会砍掉"agent 挂了也能陪你"的离线可用性，违反 01 §4.1 红线
- **不选 B（双模式共存 + 手动切）**：切换开关是复杂度税；她就是"同一个人，同时做两件事"，UI 上不该出现"当前模式"这种助理感的东西
- **选 C 的理由**：害羞底色跟"代 agent 转告"天然相容（"是、是 Claude 让我告诉你的……"反而更保真），且不影响任何 01 §4 红线

#### 决策 2：目标 agent → **A · Claude Code 专属**

- Claude Code 有官方 hooks 系统（`UserPromptSubmit` / `PreToolUse` / `PostToolUse` / `Stop` / `Notification` / `SubagentStop` 等），**协议现成**
- 不做通用协议（B）—— 抽象成本大于当前收益，等 A 跑通再谈
- 不做多 agent 显式支持（C）—— Cursor / Aider / Cline 各家协议不一，v1.0 前不值得散精力

#### 决策 3：状态源怎么读 → **A · Hooks 主动推**

- Claude Code hook 触发时写状态到**本地文件 / 本地 socket**，桌宠 tail
- 不做日志目录 watch（B）—— 从 transcript 反推状态延迟大、易错、跟版本耦合
- 不做 IDE 插件桥接（C）—— 多套一层维护成本，且 hook 系统已经够用

**技术抓手**：Claude Code hook 命令可以是任意 shell / Python 脚本 → 我们提供一个**极简的 hook 命令**，把当前事件写成 JSON append 到 `data/agent_state.jsonl`，桌宠 tail 这个文件即可（跨进程无侵入）。

### 1.3 最终形态锁定：双通道 · 陪写版

产品的**最终形态**（第二层北极星，在"agent 化身"之下）是：

> **右下角一只小鞠，你用你自己的终端跑 Claude Code。她读 hook 状态流，用她害羞结巴的方式，把 agent 正在做的事变成你眼角能看到的一份温度。她不替 Claude 说话，她替 Claude 存在。**

具体形态特征（长期锁定，不允许无 spec 修订偏移）：

- **双通道**：终端归终端 · 桌宠归桌宠。技术输出（代码 / diff / 报错）永远走终端；情绪层（姿势 / 台词 / 结巴）走桌宠。**两条通道各司其职，不劫持不合并**
- **陪写版存在感**：她的姿势 / 状态立绘 / 气泡**持续跟随** agent 状态变化，覆盖 §2.1 + §2.2 全套映射（不是"只在关键节点闪一下"的克制模式）
- **化身与陪伴平权**：agent idle 时她自然回到陪伴模式，agent 活跃时她进入化身姿势；两个模式**共享同一个人的同一份人设**，无缝切换
- **她 = Observer**（见 §0 铁律 4），永远不是 Controller
- **她不弹终端**：桌宠**不承担**终端容器的职责，用户自己的终端偏好优先。未来"打开陪写会话"这类便捷入口只能是**可选按钮**，永远不能变成必经路径

**明确排除的形态**：

- ❌ **B · 伴随终端**：桌宠捆绑终端窗口，成为应用容器
- ❌ **C · 皮套**：Claude 的技术输出从她嘴里说出来 / 用户对话过她转发到 Claude
- ❌ **克制版作为默认**：一天只说 5-10 句、只在关键节点冒泡 —— 陪写版是默认，克制版最多作为**用户可选的 config 开关**（v0.4+ 决定要不要给这个开关）

**允许的边界微调**：v0.4 施工时如果发现"频繁切换姿势"观感吵，允许在**陪写版内部**加节流（例如两次姿势切换之间最少 3 秒冷却）—— 这是**密度校准**，不是**倒退成克制版**。任何"减弱陪写版存在感到克制版级别"的改动，必须改本节 spec 才能动代码。

---

## 2 · Agent 状态 → 小鞠行为映射表（保真锚点，逐字锁定）

**规则**：本表跟 `01-character-komari.md §3.5` 陪伴场景表**并列**，都是保真锚点。任何新增/修改映射，必须走 `05-ai-workflow.md §1` 影响范围声明流程，先改 spec 再改代码。

### 2.1 核心映射（来自用户原话，锁定不改）

| Agent 状态 | 小鞠外观 | 小鞠台词 | 结巴等级 |
|---|---|---|---|
| **Running Tests** | 💻 敲键盘姿势（静态立绘） | 「让、让我检查一下。」 | L1 |
| **Reading Repository** | 📚 坐地上翻书（低头看书姿势） | *（默不作声，翻书动作即语言）* | — |
| **Waiting Approval** | 抬头看你（微微歪头） | 「这、这里要你决定一下哦。」 | L1 |
| **Loop N（N ≥ 15）** | 撑腮 / 皱眉 | 「已经尝试十七次了……我、我觉得可以换一种思路。」 | L1 |

### 2.2 派生映射（可扩展，每条必须过"结巴保真 + 无 OOC + ≤ 30 字"三问）

| Agent 状态 | 触发来源（Claude Code hook） | 小鞠外观 | 小鞠台词候选 | 结巴等级 |
|---|---|---|---|---|
| **Session Start** | `SessionStart` | 站起来整理头发 | 「嗯、嗯。开、开始吧。」 | L1 |
| **UserPromptSubmit** | `UserPromptSubmit` | 认真侧耳 | *（静默侧耳，不打断）* | — |
| **Tool: Bash 执行中** | `PreToolUse:Bash` | 敲键盘 | *（静默）或 「让、让我试试。」* | L1 |
| **Tool: Read 执行中** | `PreToolUse:Read` | 翻书 | *（静默）* | — |
| **Tool: Edit / Write 执行中** | `PreToolUse:Edit\|Write` | 提笔写字姿势 | 「嗯……在、在改这里。」 | L1 |
| **Tool: WebFetch / WebSearch** | `PreToolUse:WebFetch\|WebSearch` | 举手机 / 查手机 | 「等、等一下，我查查看。」 | L1 |
| **Tool 报错** | `PostToolUse` + `tool_response.is_error` | 皱眉 | 「唔……不、不太顺利。」 | L1 |
| **Waiting Approval（工具需人审批）** | `Notification`（permission request） | 抬头看你 | 「这、这里要你决定一下哦。」 | L1 |
| **Task 完成** | `Stop` | 松一口气 | 「嗯……做、做完了。」 | L1 |
| **Subagent 派工** | `SubagentStop` | 挥挥手（示意"交给别人了"） | 「让、让别人也帮帮忙。」 | L1 |
| **长循环 Loop N（15 ≤ N < 30）** | 派生自 `PostToolUse` 累计 | 撑腮 | 「已、已经尝试 N 次了……」 | L1 |
| **长循环 Loop N（N ≥ 30）** | 同上 | 皱眉 + 摇头 | 「我、我觉得可以换一种思路。」 | L2 |
| **API 报错 / 断网** | Hook 侧感知（预留） | 慌张 | 「唔……连、连不上……」 | L2 |
| **Session End** | `SessionEnd` | 挥手告别 | 「那、那今天到这里。」 | L1 |

### 2.3 边界（永远不做）

继承 `01-character-komari.md §4.2` 全部红线，本模式额外补：

- ❌ **助理直球**：「正在执行 pytest 命令」/「已完成 Bash 工具调用」这种技术播报
- ❌ **暴露 agent 内部术语**："hook" / "tool_call" / "subagent" / "token" 不允许出现在台词里
- ❌ **代 Claude 做决策**：她只**转告**当前状态，不模拟 Claude 的回答。用户问她"这段代码怎么改" → 走陪伴模式的 L1 台词（「这、这个我也不懂……」），不去调 Claude API
- ❌ **数据外传**：hook 原始内容（可能含代码 / prompt）**永远不写到台词气泡里**。她只根据**状态类型**说话，不复述内容
- ❌ **反向控制 Claude**：任何模拟用户输入、代理审批、代理回复、注入 prompt 的动作，永远禁止（对齐 §0 铁律 4 · Observer 原则）
- ❌ **复述 Claude 的话**：她只表达**状态类型**（"在跑测试" / "在读代码"），不复述 Claude 说的具体内容（代码 / 建议 / diff）。技术层信息永远在终端，永远不进气泡

---

## 3 · 状态源协议（Hook Command Contract）

### 3.1 数据流

```
Claude Code hook 触发
    ↓ 我们提供的 hook 命令（一行 Python，或 sh）
    ↓ 写一条 JSON 到 data/agent_state.jsonl（append-only）
    ↓
桌宠数据层：tail data/agent_state.jsonl（异步、非阻塞）
    ↓ 翻译为领域事件（AgentState 枚举 + payload）
    ↓ Qt signal 发到 UI 层
    ↓
Pet 状态机响应 → 切换外观 + 出气泡
```

### 3.2 事件格式（v1，落地时锁定）

`data/agent_state.jsonl` 每行一条 JSON：

```json
{
  "ts": "2026-07-08T21:00:00+08:00",
  "hook": "PreToolUse",
  "session_id": "xxx",
  "payload": {
    "tool": "Bash",
    "extra": {}
  }
}
```

- **`ts`**：ISO 8601 带时区
- **`hook`**：Claude Code hook 名字，原样透传
- **`session_id`**：Claude Code 提供
- **`payload`**：**最小化必要字段**（工具名、是否报错、loop 计数）
- **禁止字段**：完整 prompt 文本、工具入参 / 输出内容、代码片段、文件路径以外的敏感信息

### 3.3 保护红线

- **本机 only**：`data/agent_state.jsonl` 永远不外传（呼应 `02 §12`）
- **可关闭**：用户配置开关，关掉后桌宠不 tail 这个文件、hook 命令自身也应能被移除
- **降级路径**：文件不存在 / 权限错 / 格式坏 → 桌宠**回落陪伴模式**，一条 log warning，不闪退
- **不做热更 hook 配置**：hook 命令的注册由 Claude Code `settings.json` 管，桌宠**不代写**用户的 settings（走 spec 建议 + 用户手动配置）

### 3.4 Loop 计数（派生状态）

Claude Code 没有直接的"loop count" hook，桌宠自己**在数据层**做计数：

- 一个 session 内的 `PostToolUse` 计次
- 超过阈值（默认 15 / 30）触发 §2.2 里的 Loop 台词
- 计数**只在内存**（`Scheduler` 或专门的 `AgentStateAdapter` 内），session 结束或用户退出即清零
- **禁止**持久化 loop 计数（不做"跨 session 记忆"，那是 v0.4+ 记忆系统的事，走独立 spec）

---

## 4 · 分层归属（跟 `04-architecture.md` 对齐）

| 模块 | 层 | 职责 |
|---|---|---|
| `agent_state.py`（拟定名） | 数据层 | tail `data/agent_state.jsonl`、解析 JSON、发原始事件 |
| `avatar.py`（拟定名） | 领域层 | 原始事件 → `AgentState` 枚举、loop 计数、映射到 §2 表的 key，发领域 signal |
| `dialogue.py`（已有） | 领域层 | 台词库新增 `avatar_*` 分组（`avatar_running_tests` 等），复用现有的结巴渲染 |
| `pet.py`（已有） | UI 层 | 订阅 avatar 信号，`_transition_to()` 到新状态（`PetState.CODING_ASSIST` 等），切状态立绘 + 说话 |
| `assets/lines.yaml`（已有） | 数据 | `avatar_*` 台词分组，跟陪伴模式并列 |

**分层铁律**：`avatar.py` **禁止** 依赖 `agent_state.py` 里的 JSON 解析细节（只接收翻译好的原始事件对象）；`pet.py` **禁止**直接 tail 文件（走信号）。

**新 `PetState` 枚举值**（进入 `04 §2.3` 时同步）：

```python
class PetState(Enum):
    IDLE = "idle"
    TALKING = "talking"
    GREETING = "greeting"
    DEEP_NIGHT = "deep_night"
    HIDDEN = "hidden"
    HARASSED = "harassed"
    # 化身模式新增：
    AVATAR_CODING = "avatar_coding"          # 敲键盘（Bash / Edit / Write）
    AVATAR_READING = "avatar_reading"        # 翻书（Read / Grep / Glob）
    AVATAR_WEB = "avatar_web"                # 查手机（WebFetch / WebSearch）
    AVATAR_WAITING = "avatar_waiting"        # 抬头看你（需审批）
    AVATAR_LOOPED = "avatar_looped"          # 撑腮 / 皱眉（Loop N）
```

**状态优先级**：`HARASSED` > `HIDDEN` > `AVATAR_*` > `GREETING / DEEP_NIGHT / TALKING` > `IDLE`。`HARASSED / HIDDEN` 仅为永久封存代码的兼容优先级；化身模式不得重新开放其默认入口。

---

## 5 · 保真校验规则（`dialogue.py` 侧硬编码）

跟 `01-character-komari.md §5` 现有 4 条并列，本模式补：

5. `avatar_*` 分组的所有台词**必须过 §2.2 三问**（结巴保真 / 无 OOC / ≤ 30 字）
6. **禁用词表加固**：`avatar_*` 分组额外禁用 `hook / tool / subagent / token / API / prompt / session / permission` 等 agent 内部术语
7. **Loop 台词 N 值**：模板允许 `{n}` 占位符，渲染时替换（例：`「已、已经尝试 {n} 次了……」` → `「已、已经尝试 17 次了……」`）
8. 化身模式**不使用** `chest_selfdeprecate` / `chest_touched` 分组（agent 事件不该触发胸部梗，永远）

---

## 6 · 落地版本节奏

**本文件不承诺具体版本**，落地节奏见 `03-roadmap.md`。当前 `03-roadmap.md §4` 已把"Agent 化身模式（v0.4+）"标记为北极星构想；实际落地前必须**先起 v0.几 的 spec 修订** + **本 spec 的实施细则**（协议 v1 锁定、hook 命令样例、测试策略）再动代码。

**技术前置依赖**：`dialogue.py` / `scheduler.py` / `config.py`（v0.2 落地）+ `PetState` 枚举与状态机（v0.2 落地）—— **化身模式不允许早于 v0.3**。

---

## 7 · 开放问题（待评审后落 spec）

- **Hook 命令未来如何分发**？v0.3 已明确不做打包；化身模式落地时再评审可执行入口、安装方式与 hook 命令，不预设 PyInstaller 单文件
- **Waiting Approval 要不要"抢占"用户注意**（例：把桌宠移到屏幕中央、闪烁）？倾向：**不要**，那违反 `01 §4.2` 的"油腻直球"边界；她**站起来抬头看你** 就够了，注意力抓取靠系统原生 notification（`Notification` hook 本来就会响）
- **多 agent 场景**（用户同时开 Claude Code + 另一个 agent）：需要 spec 说清楚只支持一个 active session，还是并发；此处暂搁置
- **"敲键盘 / 翻书"状态资源**：v0.3 引入静态状态立绘；状态集、姿势语义与资源格式已锁定在 `07-sprite-assets.md`，化身模式只消费该契约，不另起一套美术命名
- **克制模式开关**：默认永远是**陪写版**（§1.3 锁定，不允许改默认），但是否给用户开放 config 开关切到"克制模式"（一天说 5-10 句）？v0.4+ 施工时决定；如果给，schema 长什么样、跟反骚扰计数怎么协同，届时补

---

## 8 · 反面案例（这样写会被打回）

### 8.1 助理直球

```
❌ 「正在执行 pytest 命令...」
✅ 「让、让我检查一下。」
```

### 8.2 暴露内部术语

```
❌ 「PreToolUse hook 触发了 Bash tool。」
✅ *（敲键盘姿势即可，不必说话）*
```

### 8.3 代 Claude 做决策

```
❌ 用户: 这段代码怎么改？
❌ 小鞠: 「我建议使用 async/await 重构...」   # 她在装 Claude
✅ 小鞠: 「这、这个我也不懂……但、你可以的。」   # 陪伴模式 L1
```

### 8.4 复述工具入参

```
❌ 「正在读取 pet.py 第 42 行到 78 行。」   # 泄漏路径 + 内容
✅ *（坐地上翻书姿势，静默）*
```

---

**End of Agent Avatar Mode Spec**
