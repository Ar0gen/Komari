# Komari · Codex / Claude Agent 情境适配 · Spec

> Owner: 用户 / 起草: Codex
> 状态: **长期安全边界 + v0.4 适配参考** —— 双 Agent 状态适配、统一语义、Observer 与数据最小化边界
> 事实依据来源: 2026-08-19 产品设计对话；[Codex Hooks 官方文档](https://learn.chatgpt.com/docs/hooks)；具体 schema 以实现时复核结果为准
> 取代: `[DEPRECATED] 06-agent-avatar-mode.md`
> 关系: 通用情境、打扰与进程规则见 `08-conversation-and-context.md`

---

## 0 · 一句话原则

> **小鞠能够察觉用户和编程 Agent 正在做什么，并以自己的方式陪伴和回应；她不是 Codex、Claude 或任何 Agent 的皮套。**

Codex 与 Claude 是首批两个 Context Adapter。新增其他 Agent 时通过适配边界接入，不得把厂商协议扩散到领域层。Adapter 可以位于主进程、短生命周期写入器或未来独立服务中，部署位置不属于领域契约。

---

## 1 · 永久边界

1. **Observer-only**：只观察状态，不模拟用户输入、不审批、不控制 Agent。
2. **不复述内容**：不读取或表达完整 prompt、代码、diff、工具参数、输出或 Agent 回复。
3. **双通道**：技术内容留在 Codex / Claude；Komari 只承担角色化的情境表达。
4. **可拔插**：任一 Adapter 关闭或失败不影响其他来源与普通陪伴。
5. **供应商中立**：Companion Core 只理解统一领域事件，不理解 Hook 名称。

---

## 2 · 数据流

```text
Codex Hook  → Codex 原始安全事件  → CodexAdapter  ┐
                                                     ├→ ContextEvent → v0.4 SituationSnapshot
Claude Hook → Claude 原始安全事件 → ClaudeAdapter ┘
```

v0.4 Hook 写入器必须先做字段白名单，Adapter 再做语义翻译。禁止先保存完整 Hook payload 再“以后过滤”。未来传输实现可以替换，但数据必须在跨越持久化或进程边界前完成最小化。

### 2.1 原始安全事件

允许字段：

```text
source          codex / claude
occurred_at     ISO 8601 + timezone
session_id      opaque id
hook_name       生命周期事件名
tool_category   read / edit / command / test / search / other（可选）
outcome         started / succeeded / failed / waiting（可选）
```

禁止字段：

- prompt 与聊天正文
- 文件内容和代码片段
- 工具完整入参 / 输出
- Agent 完整回复或 reasoning
- 环境变量、API Key、token
- 与状态翻译无关的文件路径

### 2.2 统一 Agent 活动

两个 Adapter 最终只产生以下核心语义：

```text
SESSION_STARTED
THINKING
READING
EDITING
RUNNING_COMMAND
RUNNING_TESTS
SEARCHING
WAITING_APPROVAL
FAILED
COMPLETED
SESSION_ENDED
```

实现可以增加细分事件，但必须先说明其角色体验价值；不得为了暴露工具名而扩枚举。

---

## 3 · 行为映射

| 统一活动 | 默认视觉 | 台词策略 | 紧急程度 |
|---|---|---|---|
| `SESSION_STARTED` | `greeting` / 整理头发 | 可选短句 | 低 |
| `THINKING` | `idle` / 思考 | 默认静默 | 低 |
| `READING` | `reading` | 静默优先 | 低 |
| `EDITING` | `coding` | 可选短句 | 低 |
| `RUNNING_COMMAND` | `coding` | 默认静默 | 低 |
| `RUNNING_TESTS` | `coding` | 「让、让我检查一下。」 | 低 |
| `SEARCHING` | `reading` | 可选短句 | 低 |
| `WAITING_APPROVAL` | `waiting` | 「这、这里要你决定一下哦。」 | 高 |
| `FAILED` | `error` | 「唔……不、不太顺利。」 | 中 |
| `COMPLETED` | `success` | 「嗯……做、做完了。」 | 中 |
| `SESSION_ENDED` | `idle` | 默认静默 | 低 |

这些只是 ReactionIntent 候选，最终是否说话由 `08` 的对话优先级、冷却和打扰策略决定。状态变化不等于必然冒泡。

---

## 4 · Codex Adapter

第一实现路径使用 Codex 生命周期 Hooks。目标事件包括会话开始 / 结束、用户提交、工具前后、权限请求、停止与子任务状态；具体 Hook 名称和输入 schema 必须在施工时依据当前官方文档及本机版本锁定，不能照抄旧 Claude 表。

项目级配置优先放在 `.codex/`，但：

- Hook 必须由用户显式审阅和信任
- Komari 不绕过 Codex Hook trust
- 写入器使用异步 / 短耗时模式，不阻塞 Agent 工作
- Windows 命令路径单独验证
- Codex 不支持的语义允许缺失，不得通过读取完整 transcript 猜测

---

## 5 · Claude Adapter

Claude Code 同样通过生命周期 Hook 写入原始安全事件。旧 `06` 的 Claude 专属 JSONL 可以作为实现参考，但其协议和状态名不再是领域标准。

- Claude Hook → 白名单事件 → ClaudeAdapter → 统一活动
- 不要求 Codex 与 Claude 原始事件一一对应
- 只要求同义行为映射为同一个领域事件
- Claude 专属字段不得泄漏到 Companion Core 或 UI

---

## 6 · 并发与会话

Codex 和 Claude 可以同时运行，甚至同一来源可以有多个会话。v0.4 的 `SituationSnapshot.active_agents` 按 `source + session_id` 保存最新活动和最后更新时间。

- 新事件只更新对应会话
- `SESSION_ENDED` 只移除对应会话
- 超过 TTL 未更新的会话自动过期
- 多个会话同时活跃时不反复切换立绘；行为层合并为主要活动
- `WAITING_APPROVAL` 可比普通活动优先，但不得抢焦点
- 不持久化 loop 次数或短期 Agent 活动为长期记忆

---

## 7 · 传输与存储

v0.4 允许使用 append-only JSONL 作为跨进程事件收件箱，但它只是当前基础设施实现，不是领域协议，也不限制未来 Adapter 的进程数量或传输方式。

- 文件位于运行时数据目录并被 gitignore
- 写入必须追加且单条完整，读取端容忍半行 / 坏行
- 已消费事件需要轮转或有大小上限
- 不保存禁止字段
- 读取失败只关闭 Agent 感知，不影响桌宠
- 未来可换成函数调用、本地 socket、队列或 RPC；若事件语义需要变化，使用版本化契约迁移

---

## 8 · 反面案例

```text
❌ 「Codex 正在调用 apply_patch 修改 pet.py。」
✅ 「嗯……在、在改这里。」

❌ 「Claude 说应该重构成 async/await。」
✅ 不复述；技术建议留在 Claude。

❌ 小鞠替用户点击批准。
✅ 她只抬头提醒，由用户回到 Agent 决定。
```

---

## 9 · 验收标准

- Codex / Claude 的同义 fixture 得到相同 `ContextEvent.event_type`
- Adapter 输入包含禁止字段时，输出和落盘记录均不含该字段
- 坏行、未知 Hook、缺失字段和来源离线均可降级
- 并发会话能独立开始、更新、结束与过期
- 事件风暴经过合并和节流，不造成气泡刷屏
- Agent 全部关闭时，本地桌宠行为与 v0.3 一致
- 没有任何从 Komari 到 Agent 的控制通道

---

**End of Agent Context Adapters Spec**
