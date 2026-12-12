"""Check that Claude's roadmap matches the shape the template needs.

Without forced tool use, the API doesn't guarantee schema-valid tool input,
so every response is checked here before it is rendered. A malformed response
is rejected and generate_roadmap asks again.
"""

from typing import Any, List

Problems = List[str]


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _range(x: Any, where: str, out: Problems) -> None:
    if not (isinstance(x, dict) and _is_num(x.get("low")) and _is_num(x.get("high"))):
        out.append(f"{where} must be {{low, high}} numbers")


def _str(x: Any, where: str, out: Problems) -> None:
    if not isinstance(x, str) or not x.strip():
        out.append(f"{where} must be non-empty text")


def _str_list(x: Any, where: str, out: Problems, min_len: int = 0) -> None:
    if not isinstance(x, list) or len(x) < min_len or not all(isinstance(s, str) for s in x):
        out.append(f"{where} must be a list of at least {min_len} text items")


def _obj_list(x: Any, where: str, out: Problems, exact: int = 0, min_len: int = 0) -> bool:
    ok = isinstance(x, list) and all(isinstance(i, dict) for i in x)
    if ok and exact and len(x) != exact:
        ok = False
    if ok and len(x) < min_len:
        ok = False
    if not ok:
        size = f"exactly {exact}" if exact else f"at least {min_len}"
        out.append(f"{where} must be a list of {size} objects")
    return ok


def validate_roadmap(r: Any) -> Problems:
    out: Problems = []
    if not isinstance(r, dict):
        return ["roadmap is not an object"]

    for key in ("prospect_first_name", "business_name", "industry", "next_move_intro"):
        _str(r.get(key), key, out)
    _str_list(r.get("assumptions", []), "assumptions", out)
    _range(r.get("weekly_hours_lost"), "weekly_hours_lost", out)

    es = r.get("executive_summary")
    if isinstance(es, dict):
        _str(es.get("headline"), "executive_summary.headline", out)
        _str_list(es.get("paragraphs"), "executive_summary.paragraphs", out, 1)
    else:
        out.append("executive_summary must be an object")

    if _obj_list(r.get("ai_clones"), "ai_clones", out, exact=3):
        for i, c in enumerate(r["ai_clones"], 1):
            _str(c.get("name"), f"ai_clones[{i}].name", out)
            _str(c.get("what_it_does"), f"ai_clones[{i}].what_it_does", out)
            _str_list(c.get("tools"), f"ai_clones[{i}].tools", out, 1)
            _range(c.get("hours_saved_per_week"), f"ai_clones[{i}].hours_saved_per_week", out)

    ts = r.get("tech_stack")
    if isinstance(ts, dict):
        _str(ts.get("summary"), "tech_stack.summary", out)
        if _obj_list(ts.get("tools"), "tech_stack.tools", out, min_len=1):
            for t in ts["tools"]:
                _str(t.get("name"), "tech_stack.tools.name", out)
                _str(t.get("role"), "tech_stack.tools.role", out)
    else:
        out.append("tech_stack must be an object")

    if _obj_list(r.get("roadmap_phases"), "roadmap_phases", out, exact=3):
        for i, p in enumerate(r["roadmap_phases"], 1):
            for key in ("days", "title", "expected_outcome"):
                _str(p.get(key), f"roadmap_phases[{i}].{key}", out)
            _str_list(p.get("actions"), f"roadmap_phases[{i}].actions", out, 1)

    if _obj_list(r.get("success_metrics"), "success_metrics", out, min_len=1):
        for m in r["success_metrics"]:
            _str(m.get("metric"), "success_metrics.metric", out)
            _str(m.get("target"), "success_metrics.target", out)

    mt = r.get("maintenance")
    if isinstance(mt, dict):
        _str(mt.get("summary"), "maintenance.summary", out)
        _str_list(mt.get("inclusions"), "maintenance.inclusions", out, 1)
    else:
        out.append("maintenance must be an object")

    return out
