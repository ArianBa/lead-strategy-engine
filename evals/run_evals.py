"""Run every test persona through the engine and grade the results.

Usage (from the project folder):
  python -m evals.run_evals              real Claude calls (one roadmap per persona)
  python -m evals.run_evals --repeat 3   run each persona 3 times, since output varies
  python -m evals.run_evals --mock       offline, no API key, tests the plumbing
  python -m evals.run_evals --only dental-practice

Writes each roadmap to evals/runs/<timestamp>/ and a summary to evals/results.md.
"""

import argparse
import collections
import datetime
import json
import re
from pathlib import Path

from dotenv import load_dotenv

from engine.generate import generate_roadmap_with_stats
from engine.mock import MockClient
from engine.render import render_roadmap
from evals.checks import CHECKS, run_checks

HERE = Path(__file__).parent


def run_one(p, label, run_dir, args):
    """Generate and grade one roadmap. Returns (label, results, tries or None, rejected attempts)."""
    try:
        client = MockClient(p["intake"]) if args.mock else None
        roadmap, rejected = generate_roadmap_with_stats(p["intake"], client=client, model=args.model)
    except Exception as e:  # record the failure and keep going
        attempts = getattr(e, "attempts", None)
        if attempts:  # keep what Claude actually sent, for debugging
            (run_dir / f"{label}.failed.json").write_text(
                json.dumps(attempts, indent=2, default=str), encoding="utf-8")
        return label, [("Generated", False, f"{type(e).__name__}: {e}")], None, attempts or []
    tries = len(rejected) + 1
    if rejected:  # what was wrong before the retry, for debugging
        (run_dir / f"{label}.retries.json").write_text(
            json.dumps(rejected, indent=2, default=str), encoding="utf-8")
    (run_dir / f"{label}.json").write_text(json.dumps(roadmap, indent=2), encoding="utf-8")
    try:
        (run_dir / f"{label}.html").write_text(render_roadmap(roadmap), encoding="utf-8")
        results = run_checks(roadmap, p["expect"])
    except Exception as e:  # a malformed roadmap shouldn't stop the run
        return label, [("Generated", False, f"unusable output: {type(e).__name__}: {e}")], tries, rejected
    return label, results, tries, rejected


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="use the offline mock instead of Claude")
    parser.add_argument("--only", help="run a single persona by id")
    parser.add_argument("--model", help="override CLAUDE_MODEL")
    parser.add_argument("--repeat", type=int, default=1, help="roadmaps per persona (default 1)")
    args = parser.parse_args()

    personas = json.loads((HERE / "personas.json").read_text(encoding="utf-8"))
    if args.only:
        personas = [p for p in personas if p["id"] == args.only]

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = HERE / "runs" / stamp
    run_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for p in personas:
        for i in range(1, args.repeat + 1):
            label = p["id"] if args.repeat == 1 else f"{p['id']}-{i}"
            print(f"→ {label} ...", flush=True)
            rows.append(run_one(p, label, run_dir, args))

    names = [n for n, _ in CHECKS]
    graded = [r for r in rows if "Generated" not in {n for n, _, _ in r[1]}]
    total_pass = sum(ok for _, results, _, _ in graded for _, ok, _ in results)
    total = len(graded) * len(names)
    n = len(rows)
    first_try = sum(1 for _, _, t, _ in rows if t == 1)
    model = "mock" if args.mock else (args.model or "default model")

    lines = [
        f"# Eval results ({'mock' if args.mock else 'Claude'} run, {stamp}, {model})",
        "",
        f"- **Valid roadmaps:** {len(graded)}/{n}"
        + (f" ({n - len(graded)} could not be generated)" if len(graded) < n else ""),
        f"- **Valid on the first try:** {first_try}/{n}"
        + (" (the rest needed a corrected retry)" if first_try < len(graded) else ""),
        f"- **Quality checks passed:** {total_pass}/{total}",
        f"- {len(personas)} personas × {args.repeat} run(s). Roadmaps saved in `evals/runs/{stamp}/`.",
        "",
        "| Roadmap | Tries | " + " | ".join(names) + " |",
        "|---|---|" + "---|" * len(names),
    ]
    failures = []
    for label, results, tries, _ in rows:
        by_name = {nm: (ok, d) for nm, ok, d in results}
        cells = []
        for nm in names:
            if nm in by_name:
                ok, detail = by_name[nm]
                cells.append("pass" if ok else "**FAIL**")
                if not ok:
                    failures.append(f"- `{label}` · {nm}: {detail}")
            else:
                cells.append("—")
        if "Generated" in by_name:
            failures.append(f"- `{label}` · could not generate: {by_name['Generated'][1]}")
        lines.append(f"| {label} | {tries if tries else '✗'} | " + " | ".join(cells) + " |")
    lines += ["", "## Failures", ""] + (failures or ["None."])

    # Why first attempts were rejected. Numbers are stripped so similar problems group together.
    reasons = collections.Counter(
        re.sub(r"\[\d+\]", "[n]", prob)
        for _, _, _, rejected in rows for a in rejected for prob in a["problems"]
    )
    if reasons:
        lines += ["", "## Why retries happened", "", "| Problem in rejected attempt | Count |", "|---|---|"]
        lines += [f"| {prob} | {n} |" for prob, n in reasons.most_common(10)]

    report = "\n".join(lines) + "\n"
    (HERE / "results.md").write_text(report, encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    main()
