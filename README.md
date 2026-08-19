# Komari · 小鞠知花桌面伴侣

> **她是持续生活在你电脑里的小鞠。**
> 桌宠形态、自然对话、Codex / Claude 状态以及未来的记忆与环境感知，都是她理解当下、陪伴你并保持连续存在的能力。

产品定位、角色人设、工程规范、架构约束、AI 工作流约束都在 [`specs/`](specs/) 目录，按序号阅读。

## 当前版本 · v0.3（已完成）

已经具备透明置顶桌宠、拖拽、气泡、本地台词、场景触发、9 状态立绘、系统托盘和设置窗口。

下一阶段 v0.4 的目标是完成一个完整体验切片：自然对话、本地聊天记录、Codex + Claude 双 Agent 感知，以及统一情境核心。长期目标还包括关系成长、长期记忆、视频 / 游戏活动感知和可选的内容级感知。

版本节奏详见 [`specs/03-roadmap.md`](specs/03-roadmap.md)。

## 快速开始

```bash
pip install -r requirements.txt
python main.py
```

## 操作

| 操作 | 效果 |
|---|---|
| 左键拖拽 | 移动 |
| 双击 | 立刻说一句（L1 结巴） |
| 右键 | 菜单（打招呼 / 下一句 / 退出） |

## 当前结构

- `main.py` — 薄入口
- `komari/app/` — 应用装配
- `komari/ui/` — 桌宠、气泡、立绘、托盘和设置界面
- `komari/domain/` — 台词、调度与纯业务规则
- `komari/infrastructure/` — 配置和资源加载
- `specs/` — 产品规格 · 工程规范 · 架构约束 · AI 工作流

## 下一步

见 [`specs/03-roadmap.md`](specs/03-roadmap.md)。v0.4 的产品与情境设计见 [`specs/08-conversation-and-context.md`](specs/08-conversation-and-context.md)，Agent 适配边界见 [`specs/09-agent-context-adapters.md`](specs/09-agent-context-adapters.md)。每一步落地前，必须先过对应 spec，再动代码（见 [`specs/05-ai-workflow.md`](specs/05-ai-workflow.md)）。
