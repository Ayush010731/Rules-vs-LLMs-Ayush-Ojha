"""Inspect a projected JSON batch without an API key. Report local indices only."""

import json, sys
from .batches import DATA, clean, inject
from .detectors import fit, scan


def audit(rows):
    if (
        not isinstance(rows, list)
        or not rows
        or any(not isinstance(r, dict) for r in rows)
    ):
        raise ValueError("Provide a non-empty list of record objects")
    if any(
        v is not None and not isinstance(v, (str, int, float, bool))
        for r in rows
        for v in r.values()
    ):
        raise ValueError("Only scalar fields are supported.")
    model = fit(clean(range(1, 5)))
    chosen = json.loads((DATA / "metrics.json").read_text())["policy"]
    hits = scan(rows, model, chosen)
    return dict(row_count=len(rows), alerts=hits, policy=chosen)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf8") as f:
            batch = json.load(f)
    else:
        batch, _ = inject(clean([12])[:40], "h", 0.1, 77)
    print(json.dumps(audit(batch), indent=2))
