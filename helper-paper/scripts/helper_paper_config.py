#!/usr/bin/env python3
"""Shared settings for Helper Paper scripts: vault location, research question, search directions.

Resolution order for every setting: command-line value > environment variable > config.local.json
(next to SKILL.md, never committed) > config.example.json > built-in default.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[1]
LOCAL_CONFIG = SKILL_ROOT / "config.local.json"
EXAMPLE_CONFIG = SKILL_ROOT / "config.example.json"
DEFAULT_VAULT = Path.home() / "Documents" / "helper-paper-vault" / "paper"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


# The user's own content never falls back to the example file: an example research topic must not
# silently become the user's search.
PERSONAL_KEYS = ("research_question", "directions", "top_venues", "vault_root")


def load_config() -> dict[str, Any]:
    """Example defaults for general settings, overlaid by the user's local values."""
    merged = {k: v for k, v in _read_json(EXAMPLE_CONFIG).items() if k not in PERSONAL_KEYS}
    merged.update({k: v for k, v in _read_json(LOCAL_CONFIG).items() if v not in (None, "")})
    return merged


def windows_user_env(name: str) -> str | None:
    """User-level variables set after the agent started are not in os.environ; read the registry too."""
    if os.name != "nt":
        return None
    try:
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, _ = winreg.QueryValueEx(key, name)
        return value if isinstance(value, str) and value else None
    except OSError:
        return None


def env_value(name: str) -> str | None:
    return os.environ.get(name) or windows_user_env(name)


def _expand(value: str) -> Path:
    return Path(os.path.expandvars(value)).expanduser()


def resolve_vault_root(explicit: str | None = None) -> Path:
    if explicit:
        return _expand(explicit)
    from_env = env_value("HELPER_PAPER_VAULT_ROOT")
    if from_env:
        return _expand(from_env)
    configured = _read_json(LOCAL_CONFIG).get("vault_root")
    if isinstance(configured, str) and configured.strip():
        return _expand(configured)
    return DEFAULT_VAULT


def research_question(config: dict[str, Any] | None = None) -> str:
    value = (config or load_config()).get("research_question")
    return value.strip() if isinstance(value, str) else ""


def validate_directions(data: Any) -> dict[str, tuple[str, tuple[str, ...]]]:
    """{name: {"query": str, "terms": [lowercase str, ...]}} with 1..8 directions and 1..20 terms each."""
    if not isinstance(data, dict) or not 1 <= len(data) <= 8:
        raise ValueError("directions must map 1..8 names to {query, terms}")
    result: dict[str, tuple[str, tuple[str, ...]]] = {}
    for name, item in data.items():
        if not isinstance(name, str) or not name.strip() or len(name) > 40:
            raise ValueError(f"invalid direction name: {name!r}")
        if not isinstance(item, dict) or set(item) != {"query", "terms"}:
            raise ValueError(f"direction {name!r} needs exactly query and terms")
        query, terms = item["query"], item["terms"]
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError(f"direction {name!r}: query must be 1..200 characters")
        if (not isinstance(terms, list) or not 1 <= len(terms) <= 20
                or any(not isinstance(t, str) or not t.strip() or len(t) > 60 or t != t.lower() for t in terms)):
            raise ValueError(f"direction {name!r}: terms must be 1..20 lowercase strings")
        result[name] = (query.strip(), tuple(t.strip() for t in terms))
    return result


def directions(config: dict[str, Any] | None = None) -> dict[str, tuple[str, tuple[str, ...]]]:
    """Validated directions from config; empty when the user has not set any yet."""
    data = (config or load_config()).get("directions")
    return validate_directions(data) if data else {}


def top_venues(config: dict[str, Any] | None = None) -> list[str]:
    value = (config or load_config()).get("top_venues") or []
    return [v for v in value if isinstance(v, str) and v.strip()] if isinstance(value, list) else []


def daily_max(config: dict[str, Any] | None = None) -> int:
    value = (config or load_config()).get("daily_max", 1)
    return value if isinstance(value, int) and 1 <= value <= 5 else 1
