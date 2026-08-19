# DesktopPet · Specs

按序号阅读，每份 spec 一个主题，方便后续 review 和迭代。

| # | 文件 | 主题 | 类型 |
|---|---|---|---|
| 01 | [01-character-komari.md](01-character-komari.md) | 角色 · 小鞠知花人设 · 陪伴行为设计 | 长期规范 |
| 02 | [02-coding-spec.md](02-coding-spec.md) | 工程规范 · 技术栈 · 代码风格 · 测试 · Git · DoD | 长期规范 |
| 03 | [03-roadmap.md](03-roadmap.md) | 版本节奏 · 每版做什么 / 不做什么 · 未来构想 | 活文档 |
| 04 | [04-architecture.md](04-architecture.md) | 长期原则 · 技术分层 × 能力模块 · v0.4 参考架构 · 部署演进 | 长期原则 + 当前参考 |
| 05 | [05-ai-workflow.md](05-ai-workflow.md) | AI 改代码工作流 · 先分析后动手 · 架构违规先声明 · 免确认清单 | 长期规范 |
| 06 | [06-agent-avatar-mode.md](06-agent-avatar-mode.md) | Claude 专属化身模式的历史决策记录 | **已废弃** |
| 07 | [07-sprite-assets.md](07-sprite-assets.md) | 静态状态立绘 · 资源格式 · 视觉 QA | v0.3 锁定规范 |
| 08 | [08-conversation-and-context.md](08-conversation-and-context.md) | 自然对话 · 情境融合 · 打扰策略 · 远期环境感知 | 长期规范 |
| 09 | [09-agent-context-adapters.md](09-agent-context-adapters.md) | Codex / Claude 双 Agent 感知 · Hook 适配 · Observer 边界 | 长期规范 |

## 命名约定

- `NN-<slug>.md`，两位数序号 + kebab-case slug
- 序号只增不改，废弃的 spec 打 `[DEPRECATED]` 标记但保留
- 每份 spec 顶部必写：Owner / 状态 / 事实依据来源
- **长期规范类** spec 不写版本号（改一次都要评审）
- **活文档类** spec 承载所有时效性内容（版本、路线图、当前平台支持）

## 分类

- **长期规范**：怎么做事的红线，跟版本无关，不轻易改
- **活文档**：随版本演进的现状，每次版本节点必改

## 计划中的 spec 位（占位，写到再落地）

- `10-config-and-persistence.md` — 用户配置与本地存储（长期规范）
- `11-packaging-and-distribution.md` — 打包、更新、分发（长期规范）
