"""The structured output Claude must return, defined as a tool.

Claude returns JSON through this tool instead of free-form HTML, which is what
removes v1's stray code-fence bug. The API does not enforce the schema, so
engine/validate.py checks every response.

Design note: weekly_hours_lost used to sit inside executive_summary, after the
long paragraphs. In evals, Claude often closed that object early or put the
range at the top level, causing most retries. It is now a top-level field.

Field order matters: Claude writes fields in schema order. ai_clones comes
before executive_summary so the summary is written after the hour figures
are decided, and can quote their total instead of guessing it.
"""

_RANGE = {
    "type": "object",
    "description": "A projected range, in hours per week.",
    "required": ["low", "high"],
    "properties": {
        "low": {"type": "integer", "minimum": 0},
        "high": {"type": "integer", "minimum": 0},
    },
}

ROADMAP_TOOL = {
    "name": "submit_roadmap",
    "description": "Submit the completed 90-Day AI Efficiency Roadmap for this prospect.",
    "input_schema": {
        "type": "object",
        "required": [
            "prospect_first_name",
            "business_name",
            "industry",
            "weekly_hours_lost",
            "assumptions",
            "ai_clones",
            "executive_summary",
            "tech_stack",
            "roadmap_phases",
            "success_metrics",
            "maintenance",
            "next_move_intro",
        ],
        "properties": {
            "prospect_first_name": {"type": "string"},
            "business_name": {"type": "string"},
            "industry": {"type": "string", "description": "Short label, e.g. 'dental practice'."},
            "weekly_hours_lost": {
                **_RANGE,
                "description": "Projected hours per week the prospect loses to this work today.",
            },
            "assumptions": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Assumptions made because an intake answer was vague. Empty if none.",
            },
            "ai_clones": {
                "type": "array",
                "minItems": 3,
                "maxItems": 3,
                "items": {
                    "type": "object",
                    "required": ["name", "what_it_does", "tools", "hours_saved_per_week"],
                    "properties": {
                        "name": {"type": "string", "description": "e.g. 'The Proposal Engine'"},
                        "what_it_does": {"type": "string"},
                        "tools": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                        "hours_saved_per_week": _RANGE,
                    },
                },
            },
            "executive_summary": {
                "type": "object",
                "required": ["headline", "paragraphs"],
                "properties": {
                    "headline": {"type": "string", "description": "One sentence naming the bleeding-neck problem."},
                    "paragraphs": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 3},
                    "weekly_hours_lost": _RANGE,
                },
            },
            "tech_stack": {
                "type": "object",
                "required": ["summary", "tools"],
                "properties": {
                    "summary": {"type": "string"},
                    "tools": {
                        "type": "array",
                        "minItems": 3,
                        "items": {
                            "type": "object",
                            "required": ["name", "role"],
                            "properties": {"name": {"type": "string"}, "role": {"type": "string"}},
                        },
                    },
                },
            },
            "roadmap_phases": {
                "type": "array",
                "minItems": 3,
                "maxItems": 3,
                "items": {
                    "type": "object",
                    "required": ["days", "title", "actions", "expected_outcome"],
                    "properties": {
                        "days": {"type": "string", "description": "'Days 1-30', 'Days 31-60' or 'Days 61-90'"},
                        "title": {"type": "string"},
                        "actions": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 6},
                        "expected_outcome": {"type": "string"},
                    },
                },
            },
            "success_metrics": {
                "type": "array",
                "minItems": 3,
                "maxItems": 6,
                "items": {
                    "type": "object",
                    "required": ["metric", "target"],
                    "properties": {"metric": {"type": "string"}, "target": {"type": "string"}},
                },
            },
            "maintenance": {
                "type": "object",
                "required": ["summary", "inclusions"],
                "properties": {
                    "summary": {"type": "string"},
                    "inclusions": {"type": "array", "items": {"type": "string"}, "minItems": 3},
                },
            },
            "next_move_intro": {
                "type": "string",
                "description": "One or two personalized sentences leading into the fixed call to action.",
            },
        },
    },
}
