#!/usr/bin/env python3
"""Shared configuration, model-policy, and usage-tracking utilities for tri-model-team."""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import time
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = SKILL_DIR / "team.toml"
USER_CONFIG_PATH = Path.home() / ".config" / "tri-model-team" / "team.toml"

VALID_PROVIDERS = ("agy", "codex", "claude")
BUILTIN_ROLES = ("orchestrator", "worker", "reviewer", "ui_designer")
VALID_ROLES = BUILTIN_ROLES  # backwards-compatible alias
VALID_EFFORTS = ("low", "medium", "high", "xhigh", "max")
VALID_MODES = ("write", "read-only", "restricted")

RESERVED_ROLE_NAMES = frozenset(
    {
        "config",
        "role",
        "show",
        "set",
        "set-usage",
        "add",
        "remove",
        "reset",
        "install-bins",
        "status",
        "check",
        "usage",
        "scope",
        "save",
        "quit",
        "all",
    }
)
ROLE_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")

EXIT_LOW_QUOTA = 10
EXIT_RATE_LIMITED = 11
EXIT_ROUND_CAP = 20
EXIT_BANNED_MODEL = 21

RATE_LIMIT_RE = re.compile(
    r"(rate[\s_-]?limit|quota[\s_-]?exceeded|insufficient[\s_-]?quota|"
    r"usage[\s_-]?limit|too many requests|\b429\b|overloaded_error|capacity exceeded)",
    re.IGNORECASE,
)


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = deep_merge(result[k], v)
        else:
            result[k] = copy.deepcopy(v)
    return result


def find_repo_config(target_dir: Path | None) -> Path | None:
    if target_dir is None:
        return None
    cur = target_dir.expanduser().resolve()
    if cur.is_file():
        cur = cur.parent
    for parent in (cur, *cur.parents):
        candidate = parent / ".agents" / "tri-model-team.toml"
        if candidate.is_file():
            return candidate
        if (parent / ".git").exists():
            break
    return None


def load_config(
    target_dir: Path | None = None,
    explicit_config: Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Load merged configuration and return (config_dict, loaded_sources)."""
    sources: list[str] = []
    cfg: dict[str, Any] = {}

    paths: list[Path] = [DEFAULT_CONFIG_PATH, USER_CONFIG_PATH]
    repo_cfg = find_repo_config(target_dir)
    if repo_cfg:
        paths.append(repo_cfg)
    if explicit_config:
        paths.append(explicit_config.expanduser().resolve())

    for path in paths:
        if path.is_file():
            with path.open("rb") as fh:
                data = tomllib.load(fh)
            cfg = deep_merge(cfg, data)
            sources.append(str(path))

    # Apply environment variable overrides for all configured roles (built-in + custom):
    # TRI_<ROLE_UPPER>_PROVIDER / MODEL / EFFORT
    roles = cfg.setdefault("roles", {})
    for role in get_all_roles(cfg):
        role_cfg = roles.setdefault(role, {})
        env_role = role.upper().replace("-", "_")
        prefix = f"TRI_{env_role}_"
        for field in ("provider", "model", "effort"):
            val = os.environ.get(prefix + field.upper())
            if val is not None and val.strip() != "":
                role_cfg[field] = val.strip()

    min_pct = os.environ.get("TRI_MIN_REMAINING_PCT")
    if min_pct:
        try:
            cfg.setdefault("usage", {})["min_remaining_pct"] = float(min_pct)
        except ValueError:
            pass

    return cfg, sources


def get_all_roles(cfg: dict[str, Any]) -> list[str]:
    """Return all configured role names: built-in roles first, then custom roles in order."""
    roles = cfg.get("roles", {})
    ordered = [r for r in BUILTIN_ROLES if r in roles]
    for r in BUILTIN_ROLES:
        if r not in ordered:
            ordered.append(r)
    for r in roles:
        if r not in ordered:
            ordered.append(r)
    return ordered


def validate_custom_role_name(name: str) -> str | None:
    """Return an error message if `name` is not a valid new custom role name, else None."""
    if not name or not ROLE_NAME_RE.match(name):
        return "Role name must be 2–32 chars, lowercase, start with a letter, and use only a-z, 0-9, _, -."
    if name in BUILTIN_ROLES:
        return f"'{name}' is a built-in role. Use `tri-config set --role {name}` to edit it."
    if name in RESERVED_ROLE_NAMES:
        return f"'{name}' is a reserved CLI command name."
    return None


def match_banned_model(model: str | None, banned_models: list[str]) -> str | None:
    """Return the matched banned pattern if `model` is banned, else None."""
    if not model or not banned_models:
        return None
    model_norm = model.strip().lower()
    for pattern in banned_models:
        pat = pattern.strip().lower()
        if not pat:
            continue
        regex = re.compile(rf"(?:^|[-_./\s]){re.escape(pat)}(?:$|[-_./\s])")
        if model_norm == pat or regex.search(model_norm):
            return pattern
    return None


def get_ledger_path(cfg: dict[str, Any]) -> Path:
    raw = cfg.get("usage", {}).get("ledger_path", "~/.local/state/tri-model-team/usage.jsonl")
    return Path(raw).expanduser()


def append_usage_record(cfg: dict[str, Any], record: dict[str, Any]) -> None:
    ledger = get_ledger_path(cfg)
    try:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": datetime.now(timezone.utc).isoformat(), **record}
        with ledger.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
    except OSError:
        # Never fail a coding task just because a read-only sandbox blocks writing the ledger.
        pass


def read_usage_ledger(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    ledger = get_ledger_path(cfg)
    if not ledger.is_file():
        return []
    records: list[dict[str, Any]] = []
    try:
        for line in ledger.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    records.append(obj)
            except json.JSONDecodeError:
                continue
    except OSError:
        return []
    return records


def summarize_ledger(records: list[dict[str, Any]], now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    cutoff_5h = now - timedelta(hours=5)
    cutoff_7d = now - timedelta(days=7)
    cutoff_rl = now - timedelta(minutes=15)

    summary: dict[str, Any] = {}
    for p in VALID_PROVIDERS:
        summary[p] = {
            "runs_5h": 0,
            "runs_weekly": 0,
            "tokens_5h": 0,
            "tokens_weekly": 0,
            "usd_5h": 0.0,
            "usd_weekly": 0.0,
            "recent_rate_limit": False,
            "last_rate_limit_ts": None,
            "by_model_weekly": {},
        }

    for rec in records:
        provider = rec.get("provider")
        if provider not in summary:
            continue
        ts_raw = rec.get("ts")
        try:
            ts = datetime.fromisoformat(ts_raw) if isinstance(ts_raw, str) else None
        except ValueError:
            ts = None
        if ts is None:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        tokens = int(rec.get("total_tokens") or 0)
        if tokens == 0:
            tokens = int(rec.get("input_tokens") or 0) + int(rec.get("output_tokens") or 0)
        cost = float(rec.get("cost_usd") or 0.0)
        model = str(rec.get("model") or "(cli default)")
        s = summary[provider]

        if ts >= cutoff_7d:
            s["runs_weekly"] += 1
            s["tokens_weekly"] += tokens
            s["usd_weekly"] = round(s["usd_weekly"] + cost, 6)
            m = s["by_model_weekly"].setdefault(model, {"runs": 0, "tokens": 0, "usd": 0.0})
            m["runs"] += 1
            m["tokens"] += tokens
            m["usd"] = round(m["usd"] + cost, 6)

        if ts >= cutoff_5h:
            s["runs_5h"] += 1
            s["tokens_5h"] += tokens
            s["usd_5h"] = round(s["usd_5h"] + cost, 6)

        if rec.get("rate_limited") and ts >= cutoff_rl:
            s["recent_rate_limit"] = True
            s["last_rate_limit_ts"] = ts.isoformat()

    return summary


def fetch_agy_live_usage(timeout: int = 12) -> dict[str, Any]:
    """Query `agy usage --json` for live 5-hour and weekly quota buckets."""
    try:
        proc = subprocess.run(
            ["agy", "usage", "--json"],
            text=True,
            capture_output=True,
            timeout=timeout,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return {"available": False, "error": str(exc), "groups": []}

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
        return {"available": False, "error": err, "groups": []}

    try:
        payload = json.loads(proc.stdout.strip())
    except json.JSONDecodeError as exc:
        return {"available": False, "error": f"invalid json: {exc}", "groups": []}

    groups = payload.get("command", {}).get("data", {}).get("groups", [])
    parsed_groups = []
    for g in groups:
        buckets = []
        for b in g.get("buckets", []):
            frac = b.get("remaining_fraction")
            pct = round(float(frac) * 100.0, 1) if isinstance(frac, (int, float)) else None
            buckets.append(
                {
                    "id": b.get("id"),
                    "name": b.get("name"),
                    "window": b.get("window"),
                    "remaining_pct": pct,
                    "reset_time": b.get("reset_time"),
                }
            )
        parsed_groups.append(
            {
                "name": g.get("name"),
                "description": g.get("description", ""),
                "buckets": buckets,
            }
        )
    return {"available": True, "error": None, "groups": parsed_groups}


def select_agy_group(model: str | None, groups: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Pick the matching agy quota group (Gemini vs Claude/GPT 3P) for a given model."""
    if not groups:
        return None
    m = (model or "").lower()
    is_3p = any(tok in m for tok in ("claude", "opus", "sonnet", "haiku", "fable", "gpt", "codex"))
    for g in groups:
        name = (g.get("name") or "").lower()
        if is_3p and ("claude" in name or "gpt" in name):
            return g
        if not is_3p and "gemini" in name:
            return g
    return groups[0]


def evaluate_usage_gate(
    cfg: dict[str, Any],
    provider: str,
    model: str | None = None,
    min_remaining_pct: float | None = None,
    agy_live: dict[str, Any] | None = None,
    ledger_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate whether `provider`/`model` has sufficient quota to proceed.

    Returns a dict with:
      ok: bool
      warnings: list[str]
      details: dict
    """
    threshold = (
        float(min_remaining_pct)
        if min_remaining_pct is not None
        else float(cfg.get("usage", {}).get("min_remaining_pct", 10))
    )
    if ledger_summary is None:
        ledger_summary = summarize_ledger(read_usage_ledger(cfg))

    warnings: list[str] = []
    details: dict[str, Any] = {
        "provider": provider,
        "model": model or "(cli default)",
        "threshold_pct": threshold,
        "ledger": ledger_summary.get(provider, {}),
    }

    p_ledger = ledger_summary.get(provider, {})
    if p_ledger.get("recent_rate_limit"):
        warnings.append(
            f"{provider} hit a rate/quota limit recently ({p_ledger.get('last_rate_limit_ts')})."
        )

    if provider == "agy":
        live = agy_live if agy_live is not None else fetch_agy_live_usage()
        details["live"] = live
        if live.get("available"):
            group = select_agy_group(model, live.get("groups", []))
            details["matched_group"] = group
            if group:
                for b in group.get("buckets", []):
                    pct = b.get("remaining_pct")
                    if pct is not None and pct < threshold:
                        warnings.append(
                            f"agy ({group['name']}) {b['window']} quota is {pct:.1f}% remaining "
                            f"(< {threshold:.0f}% threshold; resets {b.get('reset_time')})."
                        )
        else:
            details["live_note"] = f"Live agy usage check unavailable: {live.get('error')}"

    elif provider == "codex":
        budgets = cfg.get("usage", {}).get("soft_budgets", {}).get("codex", {})
        for window, key in (("5h", "tokens_5h"), ("weekly", "tokens_weekly")):
            cap = float(budgets.get(key) or 0)
            used = float(p_ledger.get(key) or 0)
            if cap > 0:
                rem_pct = max(0.0, (cap - used) / cap * 100.0)
                details[f"remaining_{window}_pct"] = round(rem_pct, 1)
                if rem_pct < threshold:
                    warnings.append(
                        f"codex local {window} token budget is {rem_pct:.1f}% remaining "
                        f"({int(used):,}/{int(cap):,} tokens; < {threshold:.0f}% threshold)."
                    )

    elif provider == "claude":
        budgets = cfg.get("usage", {}).get("soft_budgets", {}).get("claude", {})
        for window, key in (("5h", "usd_5h"), ("weekly", "usd_weekly")):
            cap = float(budgets.get(key) or 0)
            used = float(p_ledger.get(key) or 0)
            if cap > 0:
                rem_pct = max(0.0, (cap - used) / cap * 100.0)
                details[f"remaining_{window}_pct"] = round(rem_pct, 1)
                if rem_pct < threshold:
                    warnings.append(
                        f"claude local {window} USD budget is {rem_pct:.1f}% remaining "
                        f"(${used:.2f}/${cap:.2f}; < {threshold:.0f}% threshold)."
                    )

    return {
        "ok": len(warnings) == 0,
        "warnings": warnings,
        "details": details,
    }


def detect_rate_limit(stdout: str, stderr: str) -> bool:
    combined = f"{stdout}\n{stderr}"
    return bool(RATE_LIMIT_RE.search(combined))


def now_monotonic() -> float:
    return time.monotonic()
