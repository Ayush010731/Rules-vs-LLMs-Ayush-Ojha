"""Paired batch benchmark. Fit, selection, and holdout months are disjoint."""

import json, time, statistics, platform
from .batches import clean, stream, load, DATA, FIELDS, LABELS, CONTACT
from .detectors import scan, fit, POLICIES
from . import review


def profile():
    agg = load(0)[0]
    total = int(agg["total"])
    rows = [r for m in range(1, 13) for r in load(m)]
    table = {}
    for key in FIELDS:
        missing = [r for r in rows if not r[key]]
        table[key] = [
            total - int(agg["filled_" + key]),
            len(missing),
            [r["unique_key"] for r in missing[:3]],
        ]
    backwards = [
        r for r in rows if r["closed_date"] and r["closed_date"] < r["created_date"]
    ]
    table["Closed before created"] = [
        int(load(13)[0]["reversed_dates"]),
        len(backwards),
        [r["unique_key"] for r in load(14)[:3]],
    ]
    flags = {}
    for desc, func in [
        (
            "Closed without closed_date",
            lambda r: r["status"] == "Closed" and not r["closed_date"],
        ),
        ("Unspecified borough", lambda r: r["borough"] == "Unspecified"),
        ("Coordinate pair absent", lambda r: not r["latitude"] and not r["longitude"]),
        (
            "Possible contact text",
            lambda r: CONTACT.search(
                r["descriptor"] + " " + r["resolution_description"]
            ),
        ),
    ]:
        found = [r["unique_key"] for r in rows if func(r)]
        flags[desc] = [len(found), found[:3]]
    return dict(
        total=total, sample=len(rows), table=table, example=load(14)[0], other=flags
    )


def local(examples, m, policy):
    obs = []
    for b, c, rows, truth in examples:
        t = time.perf_counter()
        hits = scan(rows, m, policy)
        sec = time.perf_counter() - t
        obs.append((b, c, truth, dict(hits=hits, seconds=sec)))
    return obs


def rates(obs, size):
    result = {}
    for code in LABELS:
        pos = [(truth, r) for _, c, truth, r in obs if c == code]
        neg = [r for _, c, _, r in obs if c == "clean" and r["hits"] is not None]
        flagged = 0
        tp = 0
        examples = []
        for truth, r in pos:
            a = (r["hits"] or {}).get(code, {})
            matched = truth & set(map(int, a))
            flagged += bool(matched)
            tp += len(matched)
            if matched:
                examples.append(next(iter(a.values())))
        false = sum(bool(r["hits"].get(code)) for r in neg)
        times = [r["seconds"] + r.get("prep", 0) for _, r in pos]
        result[code] = dict(
            detected=flagged,
            n=len(pos),
            false=false,
            controls=len(neg),
            matched=tp,
            targets=sum(len(t) for t, r in pos),
            invalid=sum(r["hits"] is None for _, r in pos),
            speed=size * len(times) / sum(times) if times else None,
            reason=examples[0] if examples else None,
            visible=sum(bool(t & set(r.get("indices", t))) for t, r in pos),
        )
    return result


def score(r):
    # Prefer exact localization. Penalize false batch alarms twice as much.
    return (
        0.5 * r["detected"] / r["n"]
        + 0.5 * r["matched"] / r["targets"]
        - 2 * r["false"] / r["controls"]
    )


def run(limit=0, rate=0.10, size=40, batches=24):
    train, dev, test = [clean(range(m, m + 4)) for m in (1, 5, 9)]
    m = fit(train)
    valid = list(stream(dev, 12, size, rate, 41))
    evaluation = list(stream(test, batches, size, rate, 93))
    tuning = {k: rates(local(valid, m, p), size) for k, p in POLICIES.items()}
    choice = {k: max(POLICIES, key=lambda p: score(tuning[p][k])) for k in LABELS}
    families = {}
    raw = []
    for name, policy in {**POLICIES, "hybrid": choice}.items():
        obs = local(evaluation, m, policy)
        families[name] = rates(obs, size)
        raw.extend(
            dict(method=name, batch=b, code=c, truth=sorted(t), **r)
            for b, c, t, r in obs
        )
    # Independent fixed-policy stress pass using one changed row per batch.
    stress = local(
        list(stream(test[batches * size :], 12, size, 1 / size, 912)), m, choice
    )
    sparse = rates(stress, size)
    secs = [o[-1]["seconds"] for o in obs]
    controls = [r for _, c, _, r in obs if c == "clean"]
    summary = dict(
        speed=len(secs) * size / sum(secs),
        p95=sorted(secs)[int(0.95 * len(secs))],
        false=sum(bool(r["hits"]) for r in controls),
        detected=sum(r["detected"] for r in families["hybrid"].values()),
        alarms=sum(len(r["hits"]) for _, _, _, r in obs),
        extra=sum(len(set(r["hits"]) - {c}) for _, c, _, r in obs),
        flagged=sum(bool(r["hits"]) for _, _, _, r in obs),
    )
    llm = review.run(evaluation, train, limit)
    families["gemini"] = rates(llm, size)
    with (DATA / "observations.jsonl").open("w") as out:
        for row in raw:
            out.write(json.dumps(row) + "\n")
    result = dict(
        sparse=sparse,
        profile=profile(),
        methods=families,
        policy=choice,
        tuning=tuning,
        summary=summary,
        rate=rate,
        batches=batches,
        size=size,
        splits=list(map(len, (train, dev, test))),
        machine=platform.platform(),
        python=platform.python_version(),
        live=dict(
            calls=len(llm),
            model=review.MODEL,
            invalid=sum(r["hits"] is None for _, _, _, r in llm),
            tokens=sum(r["tokens"].get("totalTokenCount", 0) for _, _, _, r in llm),
        ),
    )
    (DATA / "metrics.json").write_text(json.dumps(result, indent=2))
    return result
