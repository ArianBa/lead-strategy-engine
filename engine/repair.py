"""Fix the most common way Claude's tool input goes wrong, before validating it.

In real runs, Claude sometimes sends a nested section (executive_summary,
ai_clones, a {low, high} range) as a JSON-encoded *string* instead of an
object or list. The content is fine; only the packaging is wrong. This module
unwraps those strings and turns numeric strings ("8") into numbers, so a
correct answer isn't thrown away over formatting.

Anything that still doesn't fit the schema afterwards is left alone, and
validate.py rejects it.
"""

import json
from typing import Any

# Fields whose values are always objects or lists in the schema.
_STRUCTURED = {
    "executive_summary", "weekly_hours_lost", "paragraphs", "assumptions",
    "ai_clones", "tools", "hours_saved_per_week", "tech_stack",
    "roadmap_phases", "actions", "success_metrics", "maintenance", "inclusions",
}
_NUMERIC = {"low", "high"}


def _maybe_json(value: Any) -> Any:
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in "[{":
            # second try: Claude sometimes ends an object-as-text without its closing brace
            for candidate in (text, text + "}"):
                try:
                    return json.loads(candidate)
                except ValueError:
                    pass
    return value


def _maybe_number(value: Any) -> Any:
    if isinstance(value, str):
        try:
            num = float(value.strip())
            return int(num) if num.is_integer() else num
        except ValueError:
            pass
    return value


def _hoist_hours_lost(r: dict) -> dict:
    """Move weekly_hours_lost to the top level if Claude nested it in the summary."""
    es = _maybe_json(r.get("executive_summary"))
    if "weekly_hours_lost" not in r and isinstance(es, dict) and "weekly_hours_lost" in es:
        r = dict(r)
        es = dict(es)
        r["weekly_hours_lost"] = es.pop("weekly_hours_lost")
        r["executive_summary"] = es
    return r


def repair_roadmap(value: Any, key: str = "") -> Any:
    """Return a copy of the roadmap with stringified sections unwrapped."""
    if key == "" and isinstance(value, dict):
        value = _hoist_hours_lost(value)
    if key in _STRUCTURED:
        value = _maybe_json(value)
    if key in _NUMERIC:
        value = _maybe_number(value)
    if isinstance(value, dict):
        return {k: repair_roadmap(v, k) for k, v in value.items()}
    if isinstance(value, list):
        # an item like '{"name": ...}' inside ai_clones is an object sent as text
        return [
            repair_roadmap(_maybe_json(v) if isinstance(v, str) and v.strip().startswith("{") else v)
            for v in value
        ]
    return value
