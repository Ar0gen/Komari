# DesktopPet · Specs

按序号阅读，每份 spec 一个主题，方便后续 review 和迭代。

| # | 文件 | 主题 | 类型 |
|---|---|---|---|
| 01 | [01-character-komari.md](01-character-komari.md) | 角色 · 小鞠知花人设 · 陪伴行为设计 | 长期规范 |
| 02 | [02-coding-spec.md](02-coding-spec.md) | 工程规范 · 技术栈 · 代码风格 · 测试 · Git · DoD | 长期规范 |
| 03 | [03-roadmap.md](03-roadmap.md) | 版本节奏 · 每版做什么 / 不做什么 · 未来构想 | 活文档 |
| 04 | [04-architecture.md](04-architecture.md) | 架构约束 · 分层 · 依赖方向 · 状态归属 · 副作用隔离 | 长期规范 |
| 05 | [05-ai-workflow.md](05-ai-workflow.md) | AI 改代码工作流 · 先分析后动手 · 架构违规先声明 · 免确认清单 | 长期规范 |
| 06 | [06-agent-avatar-mode.md](06-agent-avatar-mode.md) | Agent 化身模式 · 状态映射 · Hook 协议 · 保真边界（北极星） | 长期规范 |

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

- `07-visuals-and-assets.md` — 立绘、动画、气泡 UI 视觉规格（长期规范）
- `08-dialogue-library.md` — 台词库结构、保真校验、扩展流程（长期规范）
- `09-triggers-and-scheduler.md` — 事件触发器设计（长期规范）
- `10-config-and-persistence.md` — 用户配置与本地存储（长期规范）
- `11-packaging-and-distribution.md` — 打包、更新、分发（长期规范）
