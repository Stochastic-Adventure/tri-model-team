# tri-model-team

An Antigravity (`agy`) skill for orchestrating a **configurable 4-role multi-model software engineering team** across **Gemini (`agy`)**, **Codex (`codex`)**, and **Claude Code (`claude`)**.

## 4 Configurable Roles

| Role | Default | Purpose |
|---|---|---|
| **Orchestrator** | `agy` (Gemini) | Thinker, researcher, planner, test runner, communicator (`can_edit_code = false` by default — never writes implementation code itself) |
| **Worker** | `codex` (GPT) | Actual code writer (hot-swappable to `agy` or `claude`) |
| **Reviewer** | `claude` (`fable`) | Read-only code review gate — **1 round by default** (max 2), with a code-enforced **banned-models list** (`opus-5-5`, `opus`, `sonnet`, `haiku`, `mini`, `nano`, `flash`, `hydrogen`, `terra`, `luna`, `sol`) |
| **UI Designer** | `claude` (`--restricted`) | Frontend UI, layout, CSS, and motion (hot-swappable to `agy` or `codex`) |

Every role's `provider`, `model`, and `effort` can be changed independently via:
1. CLI flags (`--provider`, `--model`, `--effort`)
2. Environment variables (`TRI_WORKER_PROVIDER`, `TRI_REVIEWER_MODEL`, etc.)
3. Per-repo config: `<repo>/.agents/tri-model-team.toml`
4. User-global config: `~/.config/tri-model-team/team.toml`
5. Skill default: [`team.toml`](./team.toml)

## Pre-Flight Usage Gate & Ledger

- `scripts/tri-usage status` — shows live 5-hour & weekly remaining quota from `agy usage --json`, plus a local rolling 5h/7d usage ledger (`~/.local/state/tri-model-team/usage.jsonl`) for `agy`, `codex`, and `claude`.
- `scripts/tri-usage check` — pre-flight gate run before dispatching tasks. Exits `10` (`LOW_QUOTA`) when remaining quota drops below `min_remaining_pct` (default `10%`), prompting the orchestrator to pause and ask the user whether to switch models.
- Runtime rate-limit errors exit `11` (`RATE_LIMITED`) and log to the ledger so subsequent checks warn automatically.

## Installation

Install and keep updated via the `skills` CLI (lockfile-tracked):

```bash
npx skills add Stochastic-Adventure/tri-model-team -g
npx skills update -g
```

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

# Add a custom role (e.g. read-only security auditor)
tri-config add --role security_auditor --provider claude --model fable --effort high \
  --mode read-only --description "Security & threat-model auditor" --ban opus-5-5

# Dispatch the custom role directly
tri-run security_auditor /path/to/repo "Audit auth and session handling"

# Remove a custom role
tri-config remove --role security_auditor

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
