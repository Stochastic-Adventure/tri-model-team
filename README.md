# tri-model-team

An Antigravity (`agy`) skill for orchestrating multi-model software engineering:
- **Antigravity (Gemini)** as coordinator, codebase researcher, and copy/UX polisher
- **Codex (GPT)** via `scripts/codex-worker` and `scripts/codex-review` for backend/algorithm/data work and 2-round pre-merge code reviews
- **Claude Code** via `scripts/claude-ui` in strictly fenced `--restricted` mode for frontend UI, visual design, and layout

## Install on Another `agy` Machine

Clone directly into your Antigravity skills directory:

```bash
mkdir -p ~/.gemini/config/skills
git clone https://github.com/Stochastic-Adventure/tri-model-team.git ~/.gemini/config/skills/tri-model-team
```

Ensure the wrapper scripts remain executable (preserved by Git):

```bash
chmod +x ~/.gemini/config/skills/tri-model-team/scripts/*
```

## Prerequisites

- Python 3
- [`codex`](https://github.com/openai/codex) CLI installed and authenticated (`codex login`)
- [`claude`](https://docs.anthropic.com/en/docs/claude-code) CLI installed and authenticated (`claude auth`)

## Contents

- `SKILL.md` — skill instructions and workflows loaded by `agy`
- `scripts/codex-worker` — isolated Codex worker wrapper (`workspace-write` / `--read-only`, `--resume`, `--worktree`)
- `scripts/codex-review` — two-tier Codex code review gate with a 2-round cap and sensitive-path escalation
- `scripts/claude-ui` — strictly fenced Claude Code UI/visual/layout wrapper (`--restricted`, no shell/Bash)
