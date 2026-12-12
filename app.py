"""Local intake form: fill it in, get a roadmap.

Run:  python app.py        then open http://127.0.0.1:5000
      python app.py --mock (no API key needed; uses placeholder content)
"""

import datetime
import json
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template_string, request

from engine.generate import GenerationError, generate_roadmap
from engine.mock import MockClient
from engine.prompt import INTAKE_FIELDS
from engine.render import render_roadmap

load_dotenv()
USE_MOCK = "--mock" in sys.argv
OUTPUT = Path(__file__).parent / "output"
app = Flask(__name__)

FORM = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Stark Logic · AI Efficiency Roadmap</title>
<meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="font-family:Helvetica,Arial,sans-serif;background:#f2f2f0;margin:0">
<main style="max-width:640px;margin:0 auto;padding:32px 16px">
<h1 style="margin:0 0 4px">Stark Logic · AI Efficiency Roadmap</h1>
<p style="margin:0 0 24px;color:#555">Five quick questions. Your personalized 90-day roadmap appears on the next page.{% if mock %} <strong>(Mock mode: placeholder content, no API call.)</strong>{% endif %}</p>
{% if error %}<p role="alert" style="background:#fbebeb;padding:12px;border-radius:6px">{{ error }}</p>{% endif %}
<form method="post" action="/roadmap" style="display:flex;flex-direction:column;gap:16px">
<label>Email<br><input name="email" type="email" required value="{{ v.get('email','') }}" style="width:100%;padding:10px;box-sizing:border-box"></label>
{% for key, label in fields %}
<label>{{ label }}<br>
{% if key == 'name_business' %}<input name="{{ key }}" required value="{{ v.get(key,'') }}" placeholder="Jane Doe - Doe Dental" style="width:100%;padding:10px;box-sizing:border-box">
{% else %}<textarea name="{{ key }}" required rows="3" style="width:100%;padding:10px;box-sizing:border-box">{{ v.get(key,'') }}</textarea>{% endif %}
</label>
{% endfor %}
<button type="submit" style="padding:12px;background:#1a1a1a;color:#f5c64a;border:0;border-radius:6px;font-size:16px;cursor:pointer">Generate my roadmap</button>
</form></main></body></html>"""


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "prospect"


@app.get("/")
def form():
    return render_template_string(FORM, fields=INTAKE_FIELDS, v={}, error=None, mock=USE_MOCK)


@app.post("/roadmap")
def roadmap():
    intake = {k: request.form.get(k, "").strip() for k, _ in INTAKE_FIELDS}
    intake["email"] = request.form.get("email", "").strip()
    try:
        client = MockClient(intake) if USE_MOCK else None
        data = generate_roadmap(intake, client=client)
        html = render_roadmap(data)
    except GenerationError as e:
        return render_template_string(FORM, fields=INTAKE_FIELDS, v=intake, error=str(e), mock=USE_MOCK)
    except Exception as e:  # API key missing, network, etc.
        msg = f"Something went wrong calling Claude: {type(e).__name__}: {e}"
        return render_template_string(FORM, fields=INTAKE_FIELDS, v=intake, error=msg, mock=USE_MOCK)

    # Saved locally only; the output/ folder is git-ignored.
    OUTPUT.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = OUTPUT / f"{stamp}-{_slug(intake['name_business'])}"
    base.with_suffix(".html").write_text(html, encoding="utf-8")
    base.with_suffix(".json").write_text(json.dumps({"intake": intake, "roadmap": data}, indent=2), encoding="utf-8")
    return html


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
