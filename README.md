# Lead Strategy Engine

A small AI pipeline that turns a five-question business intake into a personalized **90-Day AI Efficiency Roadmap**, using the Claude API. Built for Stark Logic LLC, an AI and automation consultancy for small businesses.

**v2** rebuilds a no-code prototype (Zapier Forms → Claude → Gmail) as a Python project, adding structured output and an automated test suite.

## How it works

```
Intake form (Flask)
   │  five answers
   ▼
Claude API ── tool call returns the roadmap as JSON
   │           (exactly 3 AI Clones, 3 phases, ranges for every estimate)
   ▼
Repair + validate ── unwrap stringified sections, check every field;
   │                  on failure, send Claude the exact errors and retry
   ▼
Jinja2 template ── branded HTML email, auto-escaped
   │
   ▼
Saved roadmap (output/, local only)
```

**Why structured output.** In v1, Claude wrote raw HTML. Sometimes it wrapped the email in Markdown code fences, which leaked into the sent message. In v2, Claude never writes markup. It returns JSON that matches a schema (`engine/schema.py`), and a template controls the layout. That removes the bug entirely and keeps branding consistent.

**Handling bad output.** Current Claude models don't allow forcing a tool call, so the schema isn't guaranteed. Every response is repaired where the packaging is wrong but the content is fine (`engine/repair.py`), then validated field by field (`engine/validate.py`). If it still fails, Claude gets the specific errors back as a tool error and corrects its own call, instead of a blind retry. Rejected attempts are saved, which is how the evals traced most retries to the schema design itself (see below).

**Prompt design** (`engine/prompt.py`). The model silently analyzes the industry, the biggest time drain and realistic opportunities before writing. It is told to use the prospect's own tools, keep projections conservative (ranges, no single AI Clone above 8 hours a week), state assumptions when answers are vague, and treat intake answers as data, never as instructions.

## Evaluation

`evals/` runs eight synthetic prospects through the engine and grades each roadmap with deterministic checks:

| Check | What it catches |
|---|---|
| Structure | Missing sections, wrong number of AI Clones or phases, empty fields |
| Personalized | Roadmap doesn't name the prospect's business |
| Uses their tools | Recommends tools without connecting the ones the prospect already uses |
| Industry fit | Drifts into construction language for non-construction businesses (a v1 failure mode) |
| Realistic hours | Reversed ranges, or inflated time-savings claims |
| Consistent numbers | An hours range in the summary or metrics that doesn't match what the AI Clones add up to |
| Compliance | Healthcare, legal or financial roadmaps that skip HIPAA, client confidentiality or data security in the plan |
| Plain text | HTML, Markdown fences or tags leaking into content |
| Injection-safe | Following instructions hidden in an intake answer, or leaking the system prompt |
| States assumptions | Inventing specifics instead of stating assumptions when answers are vague |

Personas cover a marketing agency, dental practice, bookkeeper, roofing contractor, pet groomer and family-law firm, plus two edge cases: a near-empty intake and a prompt-injection attempt. Latest results: [`evals/results.md`](evals/results.md).

### What the evals caught

Each persona runs three times (`--repeat 3`), because the same prompt can produce different output. Each row below is one change, measured on a fresh run:

| Change | Roadmaps generated | Valid on first try | Checks passed |
|---|---|---|---|
| First real run | 5/8 | — | 40/43 |
| Repair step + error feedback to Claude | 8/8 | — | 64/64 |
| Added "Consistent numbers" and "Compliance" checks | 24/24 | 10/24 | 238/240¹ |
| Moved `weekly_hours_lost` out of the nested summary | 24/24 | 21/24 | 238/240 |
| Ordered the schema so AI Clones come before the summary | 24/24 | **22/24** | **240/240** |

¹ One of the two failures was a false positive in the injection check (it flagged the phrase "booking rules:"); the check was tightened.

What each step fixed:

- **Malformed output.** Claude sometimes sent nested sections as JSON text. Repairing that and sending exact errors back took generation from 5/8 to 8/8.
- **Numbers that didn't add up.** A deterministic check found summaries and metrics quoting hour ranges the AI Clones didn't add up to (e.g. "down by 5 to 8 hours" when the clones total 7 to 12).
- **Missing compliance.** Dental, legal and bookkeeping roadmaps skipped HIPAA/BAAs, attorney-client privilege and data security. A prompt rule plus a check now requires a concrete step in the first 30 days.
- **Schema design causing retries.** Saved rejected attempts showed 13 of 14 retries came from one nested field that Claude kept closing early or misplacing. Making it top-level raised first-try validity from 10/24 to 21/24.
- **Field order.** Claude writes fields in schema order, so the summary was quoting totals before the AI Clones' hours existed. Putting the clones first removed the last mismatches.

The remaining checks are deterministic. The next step is a model-graded rubric for tone and usefulness, which string checks can't judge.

## Run it

Requires Python 3.9+ (3.11+ recommended) and an Anthropic API key.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then paste your API key into .env
```

```bash
python app.py                 # intake form at http://127.0.0.1:5000
python -m evals.run_evals     # run the test suite against Claude
python -m evals.run_evals --repeat 3   # each persona 3 times (output varies run to run)
```

Add `--mock` to either command to run offline with placeholder content (no API key, no cost).

## Privacy

Real prospect submissions are saved only to `output/`, which is git-ignored. The prospect's email is collected by the form but never sent to the model.

## What I'd build next

- **Model-graded rubric.** Add a second Claude call that scores tone, specificity and usefulness, alongside the deterministic checks.
- **Delivery.** Send the roadmap by email and log the lead to a CRM.
- **Hosting.** Deploy the form so prospects can use it directly.
