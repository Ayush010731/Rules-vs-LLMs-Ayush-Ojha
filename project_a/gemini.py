"""Gemini REST client. Never execute model-provided Python."""

from urllib.request import Request, urlopen
from urllib.error import HTTPError
import os, json, re, time
from .engine import DATA, YEARS, summary, COMPILED, validate


def model():
    name = os.getenv("GEMINI_MODEL", "")
    if not re.fullmatch("[a-zA-Z0-9.-]+", name) or not os.getenv("GEMINI_API_KEY"):
        raise ValueError("Set GEMINI_MODEL and GEMINI_API_KEY locally for live runs.")
    return name


def rules(year):
    if year not in YEARS:
        raise ValueError("Invalid FY")
    return (DATA / "common.txt").read_text() + (DATA / f"{year}.txt").read_text()


def generate(prompt):
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model()}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    req = Request(
        endpoint,
        json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": os.environ["GEMINI_API_KEY"],
        },
    )
    start = time.perf_counter()
    try:
        with urlopen(req, timeout=90) as response:
            raw = json.load(response)
    except HTTPError as e:
        raise RuntimeError(
            f"Gemini HTTP {e.code}. Check quota, model and key. Resume later."
        ) from None
    try:
        content = raw["candidates"][0]["content"]["parts"][-1]["text"]
        result = json.loads(content)
        if type(result) != dict:
            raise ValueError()
    except (IndexError, KeyError, ValueError, TypeError):
        result = {"invalid_response": True}
    return result, dict(
        model=model(),
        ms=(time.perf_counter() - start) * 1000,
        tokens=raw.get("usageMetadata", {}),
    )


PROMPT = """Compute both regimes yourself. Return JSON only with old and new objects each containing integer payable, integer taxable and trace (object mapping specific legal clauses to numbers or arithmetic). Do not use tools. Input profile: """


def query(p, year):
    validate(p, year)
    out, meta = generate(rules(year) + PROMPT + json.dumps(p))
    for k in ("old", "new"):
        v = out.get(k)
        if (
            not isinstance(v, dict)
            or any(type(v.get(i)) != int or v[i] < 0 for i in ("payable", "taxable"))
            or not isinstance(v.get("trace"), dict)
        ):
            return dict(error="Invalid Gemini output", meta=meta, raw=out)
    return dict(
        year=year,
        old=out["old"],
        new=out["new"],
        meta=meta,
        **summary(out["old"]["payable"], out["new"]["payable"]),
    )


SCHEMA = """Compile the above to one JSON object, numbers in rupees and integer percentages, no commentary.
old, new: each an array of [exclusive lower bound, positive marginal percent] (default adult).
senior: array of [starting age, old exemption]. standard: [old,new].
hra: [rent offset %, nonmetro %, metro %].
caps: object with c, nps (numbers), health and parents (each [ordinary,senior]), interest [ordinary,limited].
old_rebate, rebate: each [income limit, statutory cap] respectively old and new.
surcharge: all old [exclusive threshold,percent] pairs ascending. new_max: maximum surcharge percent. cess: percent."""


def compile_candidate(year):
    candidate, meta = generate(rules(year) + SCHEMA)
    path = DATA / f"candidate-{year}.json"
    path.write_text(json.dumps(dict(policy=candidate, meta=meta), indent=2))
    print(
        path,
        "matches reviewed policy:",
        candidate == COMPILED[year],
        "Review before promotion.",
    )
