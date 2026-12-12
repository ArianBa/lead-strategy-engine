"""Turn a structured roadmap into the branded HTML email."""

import datetime
from pathlib import Path
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader, select_autoescape

_TEMPLATES = Path(__file__).parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATES)),
    autoescape=select_autoescape(["html"]),  # prospect text can never inject HTML
)


def _fmt_range(r: Dict[str, Any]) -> str:
    low, high = r.get("low", 0), r.get("high", 0)
    fmt = lambda n: f"{n:g}"  # noqa: E731
    return fmt(low) if low == high else f"{fmt(low)}–{fmt(high)}"


def render_roadmap(roadmap: Dict[str, Any]) -> str:
    clones = roadmap.get("ai_clones", [])
    total = {
        "low": sum(c["hours_saved_per_week"]["low"] for c in clones),
        "high": sum(c["hours_saved_per_week"]["high"] for c in clones),
    }
    return _env.get_template("roadmap.html").render(
        r=roadmap,
        fmt_range=_fmt_range,
        total_saved=_fmt_range(total),
        year=datetime.date.today().year,
    )
