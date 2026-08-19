# Komari project guide

## Start here

- Read `README.md` and `specs/README.md` before substantial work.
- For product or implementation work, read `specs/01-character-komari.md`, `specs/03-roadmap.md`, `specs/04-architecture.md`, and `specs/05-ai-workflow.md`.
- For v0.4 conversation or context work, also read `specs/08-conversation-and-context.md` and `specs/09-agent-context-adapters.md`.
- `specs/06-agent-avatar-mode.md` is deprecated historical context and must not constrain new implementation.

## Product north star

Komari is a continuously present personal desktop companion. The desktop body, natural conversation, Codex / Claude awareness, and future memory or environment sensing are capabilities that help her understand the present and maintain continuity; none of them is her identity.

## Current status

- v0.3 is implemented.
- v0.4 product design is approved; implementation has not started.
- v0.4 includes natural conversation, local chat history, an OpenAI-compatible provider, a compact chat panel, a unified context core, and observer-only Codex / Claude adapters.
- Long-term memory and video / game sensing are documented future goals, not v0.4 implementation scope.

## Working agreements

- Specs are the durable source of truth; chats are working context.
- Update the relevant spec before changing a locked product, privacy, architecture, or data boundary.
- Keep local lines and the desktop pet usable when models, agents, or sensors are unavailable.
- Never collect or persist prompts, code, tool parameters, tool outputs, screenshots, audio, or media content without an explicit reviewed spec and user authorization.
- Distinguish long-term architecture principles, evolvable domain contracts, and version-specific implementation choices. Current folders, Qt signals, JSONL, and the v0.4 single-process topology are not permanent product constraints.
- Organize the system in two dimensions: technical layers control dependency direction, while Identity, Relationship, Memory, Situation, Behavior, and Conversation define business capabilities across those layers.
- Use the existing `Komari` conda environment for checks. The baseline command is `D:\Develop\miniconda\envs\Komari\python.exe -m pytest -q`.
