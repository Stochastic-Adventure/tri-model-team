# tri-model-team

An Antigravity (`agy`) skill for orchestrating a **configurable multi-role multi-model software engineering team** across **Gemini (`agy`)**, **Codex (`codex`)**, **Claude Code (`claude`)**, and **DeepSeek Harness (`dsh`)**.

## 4 Configurable Roles

| Role | Default | Purpose |
|---|---|---|
| **Orchestrator** | `agy` (Gemini) | Thinker, researcher, planner, test runner, communicator (`can_edit_code = false` by default — never writes implementation code itself) |
| **Worker** | `codex` (GPT) | Actual code writer (hot-swappable to `agy`, `claude`, or `dsh`) |
| **Reviewer** | `claude` (`fable`) | Read-only code review gate — **1 round by default** (max 2), with a code-enforced **banned-models list** (`opus-5-5`, `opus`, `sonnet`, `haiku`, `mini`, `nano`, `agy:flash`, `hydrogen`, `terra`, `luna`, `sol`) |
| **UI Designer** | `claude` (`--restricted`) | Frontend UI, layout, CSS, and motion (hot-swappable to `agy`, `codex`, or `dsh`) |

Every role's `provider`, `model`, `effort`, and (for `dsh`) `dsh_mode` can be changed independently via:
1. CLI flags (`--provider`, `--model`, `--effort`, `--dsh-mode`, `--dsh-permission-mode`, `--dsh-patch`)
2. Environment variables (`TRI_WORKER_PROVIDER`, `TRI_REVIEWER_MODEL`, `TRI_WORKER_DSH_MODE`, etc.)
3. Per-repo config: `<repo>/.agents/tri-model-team.toml`
4. User-global config: `~/.config/tri-model-team/team.toml`
5. Skill default: [`team.toml`](./team.toml)

## Pre-Flight Usage Gate & Ledger

- `scripts/tri-usage status` — shows live 5-hour & weekly remaining quota from `agy usage --json`, plus a local rolling 5h/7d usage ledger (`~/.local/state/tri-model-team/usage.jsonl`) for `agy`, `codex`, `claude`, and `dsh`.
- `scripts/tri-usage check` — pre-flight gate run before dispatching tasks. Exits `10` (`LOW_QUOTA`) when remaining quota drops below `min_remaining_pct` (default `10%`), prompting the orchestrator to pause and ask the user whether to switch models.
- Runtime rate-limit errors exit `11` (`RATE_LIMITED`) and log to the ledger so subsequent checks warn automatically.

## Installation

Install and keep updated via the `skills` CLI (lockfile-tracked):

```bash
npx skills add Stochastic-Adventure/tri-model-team -g
npx skills update -g
```

> **Post-install wizard (DeepSeek API key & role setup):** `npx skills` does not execute custom post-install scripts by design. Right after installing or updating, run `tri-config` (or `tri-config setup-dsh`) to paste your `DEEPSEEK_API_KEY` via a masked terminal prompt (saved locally to `~/.dsh/.credentials.yaml` with `chmod 0600` — never written to `team.toml` or git).

For manual/offline installs, copy this repository directory into your agent's skills folder (e.g. `~/.gemini/config/skills/tri-model-team` or `.agents/skills/tri-model-team`) and ensure `scripts/*` are executable (`chmod +x scripts/*`).

### Release Integrity & Verification

Tagged releases (`v*`) are built by GitHub Actions with `SHA256SUMS` digests and keyless Sigstore build-provenance attestations:

```bash
# Download a tagged release tarball and SHA256SUMS
gh release download v1.0.0 --repo Stochastic-Adventure/tri-model-team

# 1. Verify Sigstore provenance signature
gh attestation verify tri-model-team-v1.0.0.tar.gz --repo Stochastic-Adventure/tri-model-team

# 2. Verify SHA-256 digest
sha256sum -c --ignore-missing SHA256SUMS
```

## Interactive CLI Configurator (`tri-config`)

Install the short commands (`tri-config`, `tri-run`, `tri-usage`) onto your `PATH` (`~/.local/bin`):

```bash
~/.gemini/config/skills/tri-model-team/scripts/tri-config install-bins
```

Then run the interactive arrow-key TUI (like `npx skills`) from any terminal:

```bash
tri-config                # edit ~/.config/tri-model-team/team.toml (global)
tri-config --scope repo   # edit <repo>/.agents/tri-model-team.toml (per-repo)
```

Or configure and add custom roles non-interactively (also used by `agy` chat via `ask_question`):

```bash
# Edit a built-in role
tri-config set --role worker --provider agy --model gemini-4-carbon-high --effort high
tri-config set --role reviewer --provider codex --model gpt-6.2-astra --effort xhigh

# Configure DeepSeek API key via masked terminal prompt (~/.dsh/.credentials.yaml, 0600)
tri-config setup-dsh
tri-config setup-dsh --check

# Add a DeepSeek read-only walkthrough role in Code Mode (PTC)
tri-config add --role deepseek_walkthrough --provider dsh --model deepseek-v4-flash \
  --dsh-mode code --mode read-only --description "Independent DeepSeek codebase walkthrough"

# Add a custom role (e.g. read-only security auditor)
tri-config add --role security_auditor --provider claude --model fable --effort high \
  --mode read-only --description "Security & threat-model auditor" --ban opus-5-5

# Dispatch the custom role directly
tri-run deepseek_walkthrough /path/to/repo "Walk through architecture and flag bugs"
tri-run security_auditor /path/to/repo "Audit auth and session handling"

# Remove a custom role
tri-config remove --role security_auditor

# Export / load a portable preset TOML across machines (validated; rejects accidental secrets)
tri-config export -o my-team.toml
tri-config load my-team.toml                       # aliases: load-toml, import (or '-' for stdin)
tri-config load my-team.toml --merge --scope repo  # merge into <repo>/.agents/tri-model-team.toml

tri-config set-usage --min-pct 10
tri-config show
```

## Quick Examples

```bash
# View resolved 4-role configuration
scripts/tri-run config

# Check live quota & local usage ledger
scripts/tri-usage status
scripts/tri-usage check

# Dispatch worker using Gemini Carbon instead of Codex
scripts/tri-run worker --provider agy --model gemini-4-carbon-high /path/to/repo "Implement feature X"

# Run Round 1 review with default Reviewer (Claude Fable)
scripts/tri-run reviewer --round 1 /path/to/repo

# Run an independent read-only walkthrough with DeepSeek Harness in Code Mode
scripts/tri-run worker --provider dsh --model deepseek-flash --dsh-mode code --read-only \
  /path/to/repo "Walk through this repo and report concrete bugs or architectural risks"

# Override a Codex role (e.g. qa-worker on gpt-6.3-astra) to Persistent Mode for a hard task
scripts/tri-run qa-worker --effort persistent /path/to/repo \
  "OUTCOME: ... DONE WHEN: pytest passes. BUDGET: stop at 2h or when done. NEVER SUBSTITUTE."

# Switch Reviewer to Codex Astra
scripts/tri-run reviewer --provider codex --model gpt-6.2-astra /path/to/repo

# Banned low-tier model is blocked automatically (exit 21)
scripts/tri-run reviewer --provider claude --model opus-5-5 /path/to/repo
```

## Prerequisites

- Python 3.11+ (uses stdlib `tomllib`, zero external packages)
- [`agy`](https://antigravity.google) CLI (for Gemini roles and live `agy usage` checks)
- [`codex`](https://github.com/openai/codex) CLI (`codex login`)
- [`claude`](https://docs.anthropic.com/en/docs/claude-code) CLI (`claude auth`)
- *(Optional)* [`@deepseek-ai/dsh`](https://github.com/deepseek-ai/deepseek-harness) (`npm i -g @deepseek-ai/dsh` or cached via `npx @deepseek-ai/dsh`) + `tri-config setup-dsh` for DeepSeek roles

### DeepSeek Harness (`dsh`) Operation Modes

When `provider = "dsh"`, `tri-run` invokes `dsh --profile headless` with deterministic headless approval (`approval.policy = never`) and enforces the role's sandbox boundary via `DSH_PERMISSION_MODE` (`read-only` or `workspace-write`, overridable via `--dsh-permission-mode`). Customize the tool/operation mode per role or per call via `--dsh-mode` / `dsh_mode` / `TRI_<ROLE>_DSH_MODE`:

- `native` *(default)* — standard tool-calling mode (`DSH_TOOLS_MODE=native`)
- `code` — Code Mode / PTC (`DSH_TOOLS_MODE=code`, TypeScript SDK batching via `run_code`)
- `both` — exposes both native tools and Code Mode (`DSH_TOOLS_MODE=both`)
- `minimal` — strips auxiliary orchestration plugins via Cordis patch overlay (lightweight shell + editor core)
- Plus `--dsh-patch <path.yml>` (or `dsh_patch` in `team.toml`) to stack custom Cordis YAML overlays.
