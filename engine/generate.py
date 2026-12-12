"""Call Claude and get back a structured roadmap."""

import os
from typing import Any, Dict, List, Optional, Tuple

from .prompt import SYSTEM_PROMPT, build_user_message
from .repair import repair_roadmap
from .schema import ROADMAP_TOOL
from .validate import validate_roadmap

DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_ATTEMPTS = 3


class GenerationError(Exception):
    """Raised when Claude does not return a usable roadmap.

    `attempts` holds what Claude sent each time and what was wrong with it,
    so a failure can be inspected instead of guessed at.
    """

    def __init__(self, message: str, attempts: Optional[List[Dict[str, Any]]] = None):
        super().__init__(message)
        self.attempts = attempts or []


def _as_param(block: Any) -> Any:
    """Turn a response block back into the minimal dict the API accepts as input."""
    kind = getattr(block, "type", None)
    if kind == "tool_use":
        return {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
    if kind == "text":
        return {"type": "text", "text": block.text}
    return block.model_dump(exclude_none=True) if hasattr(block, "model_dump") else block


def generate_roadmap(
    intake: Dict[str, str],
    client: Optional[Any] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """Send the intake to Claude and return a validated roadmap as a dict."""
    roadmap, _ = generate_roadmap_with_stats(intake, client=client, model=model)
    return roadmap


def generate_roadmap_with_stats(
    intake: Dict[str, str],
    client: Optional[Any] = None,
    model: Optional[str] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Like generate_roadmap, but also returns the attempts that were rejected
    before the valid one (an empty list means it was valid on the first try).

    Send the intake to Claude and return a validated roadmap as a dict.

    Current Claude models reject forced tool use (tool_choice "tool"/"any"),
    so the prompt asks for the tool call and tool_choice stays "auto". Each
    response goes through two steps:

      1. repair   - unwrap sections Claude sent as JSON text (engine/repair.py)
      2. validate - check every field against the schema (engine/validate.py)

    If it still fails, Claude is shown the exact problems as an error result
    for its tool call and asked to call the tool again, up to MAX_ATTEMPTS
    calls in total. Feedback fixes the real problem; a blind retry just
    rolls the dice again.

    `client` lets tests pass a mock; by default a real Anthropic client is made,
    which reads ANTHROPIC_API_KEY from the environment.
    """
    if client is None:
        from anthropic import Anthropic  # imported here so offline tests don't need it

        client = Anthropic()

    first_turn = {"role": "user", "content": build_user_message(intake)}
    messages: List[Dict[str, Any]] = [first_turn]
    attempts: List[Dict[str, Any]] = []

    for _ in range(MAX_ATTEMPTS):
        response = client.messages.create(
            model=model or os.getenv("CLAUDE_MODEL", DEFAULT_MODEL),
            max_tokens=8000,
            system=SYSTEM_PROMPT,
            tools=[ROADMAP_TOOL],
            tool_choice={"type": "auto"},
            messages=messages,
        )

        if getattr(response, "stop_reason", None) == "max_tokens":
            attempts.append({"problems": ["ran out of tokens before finishing"], "input": None})
            messages = [first_turn]  # a cut-off tool call can't be continued; start over
            continue

        call = next(
            (b for b in response.content
             if getattr(b, "type", None) == "tool_use" and b.name == ROADMAP_TOOL["name"]),
            None,
        )
        if call is None:
            attempts.append({"problems": ["answered without calling submit_roadmap"], "input": None})
            assistant_turn = {"role": "assistant", "content": [_as_param(b) for b in response.content]}
            messages = messages + [
                assistant_turn,
                {"role": "user", "content": "Please deliver the roadmap by calling the submit_roadmap tool."},
            ]
            continue

        roadmap = repair_roadmap(dict(call.input))
        problems = validate_roadmap(roadmap)
        if not problems:
            return roadmap, attempts

        attempts.append({"problems": problems, "input": dict(call.input)})
        assistant_turn = {"role": "assistant", "content": [_as_param(b) for b in response.content]}
        feedback = (
            "The roadmap did not match the tool schema:\n- "
            + "\n- ".join(problems)
            + "\nObjects and lists must be real JSON objects and arrays, not text. "
            "Call submit_roadmap again with the complete, corrected roadmap."
        )
        messages = messages + [
            assistant_turn,
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": call.id, "is_error": True, "content": feedback},
            ]},
        ]

    last = attempts[-1]["problems"] if attempts else ["no response"]
    raise GenerationError(
        f"No valid roadmap after {MAX_ATTEMPTS} attempts ({'; '.join(last[:3])}).",
        attempts,
    )
