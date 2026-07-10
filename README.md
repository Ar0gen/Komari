# DesktopPet · 小鞠知花桌宠

> 一只住在你屏幕角落、陪你一起写代码的**害羞女朋友**。
> 保留原作的口吃、傲娇、社恐、阴角底色，用嘴硬的"去、去死"和小心翼翼的靠近陪你度过写代码的每一刻。

产品定位、角色人设、工程规范、架构约束、AI 工作流约束都在 [`specs/`](specs/) 目录，按序号阅读。

## 当前版本 · v0.1（施工中）

**做**：无边框透明置顶窗 + 拖拽 + 右键菜单 + 定时冒泡（硬编码 L0/L1 台词）+ emoji 占位精灵。

**不做**（等 v0.2 起）：YAML 台词库、场景触发器（idle / 深夜）、反骚扰计数、用户配置、立绘 / 动画。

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

## 结构

- `main.py` — 入口，只负责起 `QApplication` + 装配主 Widget
- `pet.py` — 宠物 Widget（无边框透明置顶 + 拖拽 + 右键菜单 + idle 帧动画）
- `bubble.py` — 对话气泡（圆角 + 小尾巴 + 自动淡出）
- `specs/` — 产品规格 · 工程规范 · 架构约束 · AI 工作流

## 下一步

见 [`specs/03-roadmap.md`](specs/03-roadmap.md)。每一步落地前，必须先过对应 spec，再动代码（见 [`specs/05-ai-workflow.md`](specs/05-ai-workflow.md)）。
