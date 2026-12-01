---
name: tri-model-team
description: >-
  Orchestrate multi-model software engineering from Antigravity (Gemini as coordinator,
  codebase researcher, and copy/UX polisher) by delegating heavy backend/algorithm/data work
  and strict code reviews to Codex (GPT), and delegating frontend UI, visual design, and layout
  tasks strictly to Claude Code in restricted mode. Use when the user asks for multi-model
  collaboration, asks to invoke Codex or Claude, starts a non-trivial feature/refactor needing
  rigorous implementation or review, or asks for frontend UI/visual polish.
---

# Tri-Model Engineering Team (Antigravity / Gemini Coordinator)

Scripts live in this skill's `scripts/` directory:
- `scripts/codex-worker`: isolated Codex worker (`workspace-write` or `--read-only`, supports `--resume`)
- `scripts/codex-review`: two-tier Codex code review gate (2-round cap, sensitive-path auto-escalation)
- `scripts/claude-ui`: strictly fenced Claude Code UI/visual/layout worker (`--restricted`, no shell/Bash)

Base path (default install location):
`~/.gemini/config/skills/tri-model-team/scripts/`

## 1. Division of Labor

| Role | Owner | Owns | Must NOT Do |
|---|---|---|---|
| **Coordinator & Researcher** | **Antigravity (Gemini)** | Requirement clarification, codebase search & architecture synthesis (with `file:line` evidence), small edits (< ~50 lines), UI copy/UX polishing, diff inspection, running tests, translating Codex/Claude outputs into clear human summaries | Never claim checks passed without running them; never guess file contents without reading |
| **Backend / Logic / Reviewer** | **Codex (GPT)** via `codex-worker` & `codex-review` | Cohesive backend/algorithm/data/performance modules with clear interfaces; deep bug hunts (`--read-only`); mandatory pre-merge code review | Do not dispatch trivial tweaks (communication overhead > edit cost); never invoke raw `codex exec` with full access |
| **UI / Visual / Layout Only** | **Claude** via `claude-ui` | Frontend UI components, visual hierarchy, typography, CSS/layout, motion/animations | **Never** act as coordinator; **never** edit backend, APIs, DB, auth, configs, or run shell commands (enforced by `--restricted`) |

## 2. Dynamic Model & Effort Control (Never Hardcode)

Do **not** hardcode models or reasoning effort. By default, omit `--model` and `--effort` so each
script inherits the user's local CLI configuration.

Whenever the user specifies a model or effort in chat (for one task or for the whole session),
translate it directly into flags:
- `--model <name>` (e.g., `gpt-6.2-astra`, `gpt-6.2-sol`, `fable`, `opus`, `sonnet`)
- `--effort <low|medium|high|xhigh|max>`

If the user sets a session preference (e.g., *"today use Codex high and Claude fable"*), keep
passing those flags for subsequent calls in the same conversation until the user changes them.

## 3. Standard Workflows

### A. Major Architecture / Plan (Optional Dual-Perspective)
1. Research the codebase yourself (cite exact `file:line`) and draft a concise plan.
2. For high-stakes architecture or tricky bug root-causes, optionally get an independent read-only
   check from Codex:
   ```bash
   ~/.gemini/config/skills/tri-model-team/scripts/codex-worker \
     --read-only <repo_dir> "Independent analysis prompt with user's raw goal and constraints..."
   ```
   Give Codex the user's original goal and facts—not your draft—so you get an unanchored check.
3. Reconcile both views against actual code, then present one concise recommendation to the user.

### B. Cohesive Backend / Algorithm / Data Implementation
Only delegate self-contained modules with clear interfaces and acceptance criteria (keep small
edits and quick glue code yourself).
1. Prefer an isolated git worktree (or pass `--worktree` to `codex-worker`).
2. Dispatch in the background if non-trivial:
   ```bash
   ~/.gemini/config/skills/tri-model-team/scripts/codex-worker \
     [--model M] [--effort E] <target_dir> "Interface, scope, files, and acceptance criteria..."
   ```
3. To iterate on the same Codex session, use the printed `session_id`:
   ```bash
   ~/.gemini/config/skills/tri-model-team/scripts/codex-worker \
     --resume <session_id> <target_dir> "Follow-up fix or clarification..."
   ```
4. **Coordinator acceptance**: read `git diff`, run the test suite yourself, and verify edge cases.

### C. Frontend UI / Visual / Layout Work
1. Confine Claude to the frontend subdirectory or an isolated worktree:
   ```bash
   ~/.gemini/config/skills/tri-model-team/scripts/claude-ui \
     [--plan] [--model M] [--effort E] [--max-budget-usd N] <frontend_dir> \
     "Visual goal, component scope, design system constraints, and explicit non-goals..."
   ```
   Use `--plan` first when exploring a new visual direction so Claude proposes without editing files.
2. **Post-run audit (mandatory)**:
   - Check the printed `git_status` to confirm Claude touched **UI/styling files only**. Revert any
     out-of-scope edits immediately.
   - Review the UI copy and micro-interactions yourself (Gemini) and trim any stiff or wordy
     explanatory text Claude tends to add.
   - Run the build/lint/preview checks yourself.

### D. Pre-Merge Code Review Gate (2-Round Cap)
Before merging or finishing any substantial change (written by Gemini, Codex, or Claude):
1. Run Round 1:
   ```bash
   ~/.gemini/config/skills/tri-model-team/scripts/codex-review \
     [--uncommitted | --base main | --commit SHA] [--model M] [--effort E] --round 1 <repo_dir>
   ```
   Sensitive paths (auth, payments/money, permissions, deploy, outbound messaging) automatically
   bump effort to `xhigh` unless `--effort` or `--no-auto-sensitive` is passed.
2. Fix every **BLOCKER** (record **SUGGESTION**s without blocking).
3. If Round 1 had blockers, run `--round 2` to verify the fixes.
4. **Hard stop after Round 2**: if blockers remain after Round 2, do NOT loop. Summarize the
   remaining blockers and your recommendation so the user can decide whether to merge or fix further.

## 4. Anti-Regression & Evidence Discipline

- **Evidence over claims**: every claim about code behavior or test results must cite verified
  `file:line` references or actual command output from this run.
- **Turn mistakes into guardrails**: whenever the user catches an omission or `codex-review` flags
  a real bug, add a mechanical guard (type check, lint rule, or unit/guard test) in the same change
  so the whole class of bug cannot silently return.
- **Safety**: never read, print, or log CLI credential/auth files (`~/.codex/*`, `~/.claude/*`,
  etc.). If a CLI returns an auth or quota error, stop immediately and report it to the user.

## 5. Auth / Login Recovery & Troubleshooting

- **Never run interactive logins inside background/non-interactive calls**, and never inspect
  credential files. If `codex-worker`, `codex-review`, or `claude-ui` fails with an authentication,
  session-expiry, or quota error, stop immediately and ask the user to refresh login in their own
  terminal:
  - **Codex**: run `codex login` (or `codex doctor` to diagnose auth/config health).
  - **Claude Code**: run `claude auth` / `claude` in an interactive terminal (or `claude doctor`).
- **After the user re-authenticates**, verify connectivity with a minimal zero-write smoke test:
  - Codex: `codex-worker --read-only --ephemeral <git_repo_dir> "Reply with only: CODEX_OK"`
  - Claude: `claude-ui --plan <dir> "Reply with only: CLAUDE_OK"`
- **Non-Git directory note**: `codex exec` refuses to run outside a Git repository unless
  `--skip-git-repo-check` is passed. Always target the actual Git repo/worktree subdirectory (or
  pass `--skip-git-repo-check` for standalone non-Git folders).
