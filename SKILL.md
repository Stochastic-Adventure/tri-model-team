---
name: tri-model-team
description: >-
  Orchestrate a configurable multi-role software engineering team
  (Orchestrator, Worker, Reviewer, UI Designer, plus custom roles) across Gemini
  (agy), Codex (GPT), Claude Code, and DeepSeek Harness (dsh). Includes pre-flight
  usage/quota checks, local usage ledger tracking, strict orchestrator no-self-edit
  separation, reviewer low-tier model ban lists, customizable DeepSeek Harness
  operation modes (native/code/both/minimal), and hot-swappable per-role models
  via team.toml, env vars, or chat. Use when the user asks for multi-model
  collaboration, invokes Codex/Claude/Gemini/DeepSeek sub-roles, starts a
  non-trivial feature/refactor needing implementation + review, or asks for
  frontend UI/visual polish.
---

# Tri-Model Engineering Team (Configurable 4-Role Orchestration)

Scripts live in this skill's `scripts/` directory:
- `scripts/tri-config` — interactive arrow-key TUI (for terminal, including DeepSeek API key paste wizard & TOML preset loader) & non-interactive `add`/`remove`/`set`/`load`/`export`/`setup-dsh`/`show`/`reset`/`install-bins` CLI (for `agy` chat)
- `scripts/tri-run` — unified multi-role dispatcher (`config`, `orchestrator`, `worker`, `reviewer`, `ui_designer`, plus any custom role via `tri-run <custom_role>` or `tri-run role <custom_role>`)
- `scripts/tri-usage` — live `agy` quota check + local rolling 5h/7d usage ledger (`status`, `check`) for all built-in and custom roles
- Legacy direct wrappers (`scripts/codex-worker`, `scripts/codex-review`, `scripts/claude-ui`) remain available for compatibility, but prefer `scripts/tri-run`.

Absolute base path: resolve `<skill_dir>` to the directory containing this `SKILL.md` (or invoke `tri-run`, `tri-usage`, `tri-config` directly if linked onto `PATH` via `<skill_dir>/scripts/tri-config install-bins`).

---

## 0. Pre-Flight Usage Gate (Mandatory First Step)

Before dispatching any non-trivial task, run the pre-flight usage check:

```bash
<skill_dir>/scripts/tri-usage check --target <repo_dir>
```

- `agy` (Gemini) checks **live** 5-hour and weekly remaining quota via `agy usage --json`.
- `codex`, `claude`, and `dsh` check the local rolling 5h/7d usage ledger (`~/.local/state/tri-model-team/usage.jsonl`) against configured soft budgets and recent rate-limit events.
- **On exit code `10` (`LOW_QUOTA`, < 10% remaining) or exit code `11` (`RATE_LIMITED` mid-run)**:
  **STOP immediately.** Report the remaining quota / reset time to the user and ask which alternative provider/model they want to swap that role to (or whether to proceed with `--skip-usage-check`).

---

## 1. Configurable 4-Role Division of Labor

Defaults live in [team.toml](./team.toml) and can be overridden globally (`~/.config/tri-model-team/team.toml`), per-repo (`<repo>/.agents/tri-model-team.toml`), via env vars (`TRI_<ROLE>_PROVIDER`, `TRI_<ROLE>_MODEL`, `TRI_<ROLE>_EFFORT`, `TRI_<ROLE>_DSH_MODE`), or per-call CLI flags (`--provider`, `--model`, `--effort`, `--dsh-mode`, `--dsh-permission-mode`, `--dsh-patch`).

| Role | Default Provider / Model | Owns | Hard Rules |
|---|---|---|---|
| **1. Orchestrator** | `agy` (Gemini) | Thinking, clarifying requirements, codebase research (`file:line`), planning, running tests, diff inspection, communicating with the user | **`can_edit_code = false` by default**: do **NOT** write or edit application code yourself. Delegate all code edits to `worker` and all UI edits to `ui_designer` unless the user explicitly asks you to edit directly. |
| **2. Worker** | `codex` (GPT) | Writing and modifying backend, algorithm, logic, data, and test code; deep read-only investigations (`--read-only`) | Always dispatch via `tri-run worker`; hot-swappable to `agy` (Gemini), `claude`, or `dsh` (DeepSeek) on user request. |
| **3. Reviewer** | `claude` (`fable`) | Strict, pragmatic read-only code review (BLOCKER vs SUGGESTION) | **1 round by default**; Round 2 only if Round 1 had BLOCKERs or user asks (hard cap: 2). **Banned models enforced in code** (exit `21`): `opus-5-5`, `opus-5.5`, `opus`, `sonnet`, `haiku`, `mini`, `nano`, `agy:flash`, `hydrogen`, `terra`, `luna`, `sol` (for GPT use `astra`; for Claude use `fable`; for Gemini use `neon`/`carbon`; for DeepSeek use `deepseek-v4-flash`/`deepseek-v4-pro`). |
| **4. UI Designer** | `claude` (`--restricted`) | Frontend UI components, visual hierarchy, typography, CSS/layout, motion | Strictly UI/presentational files only (`--restricted`, no shell/Bash). Coordinator audits `git_status` and trims verbose UI copy. Hot-swappable to `agy`, `codex`, or `dsh`. |

### Interactive Configuration (Terminal TUI vs. Inside `agy` Chat)

- **In a regular terminal**: run `tri-config` (or `<skill_dir>/scripts/tri-config`) for an interactive arrow-key TUI (like `npx skills`) to pick **provider, model, effort, and `dsh_mode`** (`native|code|both|minimal`), paste your **DeepSeek API key** securely into `~/.dsh/.credentials.yaml` (`0600`), and save to global or repo config.
- **DeepSeek Harness (`dsh`) quick setup** (after `npx skills add` / `npx skills update`):
  ```bash
  tri-config setup-dsh          # masked terminal prompt -> ~/.dsh/.credentials.yaml (0600)
  tri-config setup-dsh --check  # verify key presence without ever printing secrets
  ```
- **Port / share a preset TOML across machines:**
  ```bash
  tri-config export -o my-team.toml                  # export secret-free global overrides
  tri-config load my-team.toml                       # validate & apply preset (aliases: load-toml, import)
  tri-config load my-team.toml --merge --scope repo  # merge preset into repo-local config
  cat my-team.toml | tri-config load -               # load directly from stdin
  ```
- **Inside `agy` chat** (no interactive TTY attached to tool calls): whenever the user asks to configure or change the team setup, use `ask_question` to let them pick **Role → Provider → Model → Effort → (if `dsh`, `dsh_mode`) → Scope (`global` / `repo`)**, then persist with:
  ```bash
  <skill_dir>/scripts/tri-config set \
    --role <orchestrator|worker|reviewer|ui_designer> \
    --provider <agy|codex|claude|dsh> --model <model|default> \
    --effort <default|low|medium|high|xhigh|max|persistent> \
    [--dsh-mode <native|code|both|minimal>] --scope <global|repo>
  ```
  Never ask the user to paste an API key into chat — instruct them to run `tri-config setup-dsh` in their own terminal (or export `DEEPSEEK_API_KEY`).

### Adding & Managing Custom Roles

You can add unlimited custom roles beyond the 4 defaults (e.g. `security_auditor`, `test_writer`, `docs_writer`, `perf_engineer`) with their own `provider`, `model`, `effort`, `mode` (`write` | `read-only` | `restricted`), optional `system_prompt`, and optional `banned_models`:
- **In terminal TUI**: run `tri-config` → select **`+ Add new custom role`** (or **`- Remove custom role`**).
- **Via CLI / `agy` chat**:
  ```bash
  <skill_dir>/scripts/tri-config add \
    --role security_auditor --provider claude --model fable --effort high \
    --mode read-only --description "Threat modeling and security audit" \
    --ban opus-5-5 --ban sonnet --scope global
  ```
- **Dispatch any custom role** (shorthand or explicit `role` subcommand):
  ```bash
  <skill_dir>/scripts/tri-run security_auditor <repo_dir> "Audit auth and token handling..."
  ```
- **Remove a custom role**: `<skill_dir>/scripts/tri-config remove --role security_auditor --scope global` (built-in roles are protected from removal).

### Switching Roles on the Fly

When the user asks to swap a role in chat (for one task or the whole session), translate directly into `tri-run` flags and keep passing them for the rest of the session:
- *"Use Gemini Carbon high as worker"* → `tri-run worker --provider agy --model gemini-4-carbon-high --effort high <dir> "<task>"`
- *"Run qa-worker in persistent mode on this task"* → `tri-run qa-worker --effort persistent <dir> "OUTCOME: ... DONE WHEN: <test command passes>. BUDGET: stop at 2h or when done. NEVER SUBSTITUTE."` *(Codex / `gpt-6.3-astra` only; run in background and always include measurable `DONE WHEN:` + `BUDGET:` stop conditions)*
- *"Have DeepSeek do a read-only walkthrough in Code Mode"* → `tri-run worker --provider dsh --model deepseek-v4-flash --dsh-mode code --read-only <repo> "<task>"`
- *"Switch reviewer to DeepSeek Pro"* → `tri-run reviewer --provider dsh --model deepseek-v4-pro --dsh-mode native <repo>`
- *"Switch reviewer to Gemini Carbon"* → `tri-run reviewer --provider agy --model gemini-4-carbon-high --effort high <repo>`
- *"Switch reviewer to Codex Astra xhigh"* → `tri-run reviewer --provider codex --model gpt-6.2-astra --effort xhigh <repo>`
- *"Switch orchestrator to Claude Fable"* → inform the user of the exact launch command via `tri-run orchestrator --provider claude --model fable` (or `/model` inside `agy`), since the active top-level orchestrator is the session host itself.

Inspect active effective config at any time:
```bash
<skill_dir>/scripts/tri-run config --target <repo_dir>
```

---

## 2. Standard Workflows

### A. Plan & Research (Orchestrator, Optional Second Opinion)
1. Research the codebase yourself (cite exact `file:line`) and draft a concise plan.
2. For high-stakes architecture or hard bugs, optionally get an unanchored read-only check from the worker:
   ```bash
   <skill_dir>/scripts/tri-run worker \
     --read-only <repo_dir> "Raw goal, facts, and constraints..."
   ```

### B. Code Implementation (`worker`)
Never write implementation code yourself when `can_edit_code = false`. Dispatch to the configured `worker`:
```bash
<skill_dir>/scripts/tri-run worker \
  [--provider P] [--model M] [--effort E] [--worktree] <target_dir> \
  "Interface, scope, files, and acceptance criteria..."
```
- Iterate on the same worker session with `--resume <session_id>`.
- **Briefing GPT-6.3 Astra (`codex`)**: include concise `OUTCOME:`, `PROOF:` (exact command that proves done), and optional `TIME:` budget (e.g., `TIME: quick 3-min check` vs `TIME: take 15 min, be thorough`). For `--effort persistent`, always include measurable `DONE WHEN:` + `BUDGET:` + `NEVER SUBSTITUTE` and run in the background.
- **Orchestrator verification**: inspect `git diff` and run the test/build suite yourself.

### C. Frontend UI / Visual / Layout (`ui_designer`)
```bash
<skill_dir>/scripts/tri-run ui_designer \
  [--provider P] [--model M] [--effort E] [--plan] [--max-budget-usd N] <frontend_dir> \
  "Visual goal, component scope, design system constraints, and explicit non-goals..."
```
- **Mandatory post-run audit**: verify `git_status` touched UI/styling files only; revert any out-of-scope edits; run build/lint checks yourself.

### D. Pre-Merge Code Review Gate (`reviewer`, 1 Round Default)
Before committing or finishing any substantial change:
1. Run **Round 1**:
   ```bash
   <skill_dir>/scripts/tri-run reviewer \
     [--provider P] [--model M] [--effort E] [--uncommitted | --base main | --commit SHA] \
     --round 1 <repo_dir>
   ```
   Sensitive paths (`auth`, `pay`, `billing`, `token`, `secret`, `deploy`, `migration`, etc.) auto-bump effort to `xhigh` unless `--effort` or `--no-auto-sensitive` is passed.
2. If Round 1 returns `VERDICT: PASS` (zero BLOCKERs): **stop reviewing** — do not run a second round.
3. If Round 1 finds **BLOCKER**s: send fixes to `worker`, verify tests, and run `--round 2` (or ask the user if they want Round 2).
4. **Hard stop after Round 2**: if blockers remain, stop and escalate to the user.

---

## 3. Safety, Auth & Evidence Discipline

- **Evidence over claims**: cite verified `file:line` references and actual command output.
- **Turn real bugs into guardrails**: add a type check, lint rule, or unit test when a bug is caught.
- **Never inspect credential files** (`~/.codex/*`, `~/.claude/*`, `~/.gemini/*`, `~/.dsh/.credentials.yaml` auth/token files) and never run interactive logins inside non-interactive calls. On auth errors, stop and ask the user to run `codex login`, `claude auth`, or `tri-config setup-dsh` in their own terminal.
- **Usage report on demand**: run `tri-usage status` whenever the user asks about remaining quota or model spend.
- **Pull-request workflow**: never blind-push directly to `main`. Create a feature branch, commit, push the branch, and open a PR (`gh pr create`) for user review.
