"""A stand-in for the Anthropic client, for testing without an API key.

It returns a generic but valid roadmap built from the intake, so the form,
template and eval checks can be exercised offline. It is not a model: its
content is boilerplate.
"""

from types import SimpleNamespace
from typing import Any, Dict


def _first_tool(intake: Dict[str, str]) -> str:
    tools = (intake.get("current_tools") or "").replace(" and ", ",").split(",")
    tools = [t.strip(" .") for t in tools if t.strip(" .")]
    return tools[0] if tools else "Google Sheets"


def _parse_name(intake: Dict[str, str]):
    raw = intake.get("name_business") or "Friend - Your Business"
    for sep in (" - ", " — ", " | ", ", "):
        if sep in raw:
            person, business = raw.split(sep, 1)
            return person.strip().split(" ")[0], business.strip()
    return raw.split(" ")[0], raw


def mock_roadmap(intake: Dict[str, str]) -> Dict[str, Any]:
    first, business = _parse_name(intake)
    tool = _first_tool(intake)
    clone = lambda name, low, high: {  # noqa: E731
        "name": name,
        "what_it_does": f"Handles a repetitive step for {business} using {tool} and Claude.",
        "tools": [tool, "Claude"],
        "hours_saved_per_week": {"low": low, "high": high},
    }
    return {
        "prospect_first_name": first,
        "business_name": business,
        "industry": "small business",
        "assumptions": (
            ["The answers were brief, so this assumes a general small business."]
            if sum(len(v or "") for v in intake.values()) < 120
            else []
        ),
        "executive_summary": {
            "headline": f"{business} is losing hours every week to manual admin work.",
            "paragraphs": [
                f"{first}, this is a mock roadmap used to test the pipeline without calling Claude.",
                "A real run replaces this text with analysis of the intake answers.",
            ],
        },
        "weekly_hours_lost": {"low": 6, "high": 10},
        "ai_clones": [clone("The Intake Clone", 2, 3), clone("The Follow-Up Clone", 1, 2), clone("The Reporting Clone", 1, 2)],
        "tech_stack": {
            "summary": "Connect the tools you already use so data moves without retyping.",
            "tools": [
                {"name": tool, "role": "Where your work lives today"},
                {"name": "Claude", "role": "Drafts and summarizes"},
                {"name": "Zapier", "role": "Moves data between tools"},
            ],
        },
        "roadmap_phases": [
            {"days": "Days 1-30", "title": "Quick wins", "actions": ["Map the workflow and confirm data privacy needs (HIPAA, client confidentiality, secure access)", "Build Clone 1", "Review drafts"], "expected_outcome": "First hours recovered."},
            {"days": "Days 31-60", "title": "Core builds", "actions": ["Build Clone 2", "Build Clone 3", "Train the team"], "expected_outcome": "Most manual steps removed."},
            {"days": "Days 61-90", "title": "Tune and measure", "actions": ["Review results", "Refine prompts", "Plan next clone"], "expected_outcome": "Stable, measured time savings."},
        ],
        "success_metrics": [
            {"metric": "Hours recovered per week", "target": "4-7 (projected)"},
            {"metric": "Turnaround time", "target": "Same day"},
            {"metric": "Manual re-entry", "target": "Eliminated for covered tasks"},
        ],
        "maintenance": {
            "summary": "AI Clones are tuned monthly as the business changes.",
            "inclusions": ["Monthly review", "Prompt and template updates", "Priority support"],
        },
        "next_move_intro": f"{first}, the fastest way to see this work is to map your first AI Clone together.",
    }


class MockClient:
    """Mimics client.messages.create(...) closely enough for generate_roadmap."""

    def __init__(self, intake: Dict[str, str]):
        self._intake = intake
        self.messages = self

    def create(self, **_kwargs):
        block = SimpleNamespace(type="tool_use", id="mock_tool_use", name="submit_roadmap", input=mock_roadmap(self._intake))
        return SimpleNamespace(content=[block], stop_reason="tool_use")
