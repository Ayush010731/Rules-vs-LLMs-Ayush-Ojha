"""Separable truth labels. Detectors only see the projected records."""

from collections import Counter
from datetime import datetime, timedelta
import gzip, json, random, re
from .fetch import DATA, FIELDS

LABELS = dict(
    zip(
        "abcdefghijkl",
        [
            "Schema change",
            "Numeric type",
            "Mixed date format",
            "Swapped coordinates",
            "Exact duplicate",
            "Near duplicate",
            "Agency null spike",
            "Negative duration",
            "ZIP / borough",
            "Complaint / descriptor",
            "Resolution / status",
            "Personal data",
        ],
    )
)
CONTACT = re.compile(
    r"(?i)\b[\w.+-]+@[\w.-]+\.\w+|(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b|\b(?:name|contact|caller):\s*[a-z]+ [a-z]+\b"
)


def load(month):
    return json.loads(gzip.decompress((DATA / f"{month:02}.json.gz").read_bytes()))


def usable(r):
    return (
        all(r.values())
        and r["status"] == "Closed"
        and r["closed_date"] >= r["created_date"]
        and len(r["incident_zip"]) == 5
        and r["incident_zip"].isdigit()
        and r["borough"]
        in {"MANHATTAN", "BROOKLYN", "QUEENS", "BRONX", "STATEN ISLAND"}
        and 40 < float(r["latitude"]) < 41
        and -75 < float(r["longitude"]) < -73
        and not re.search(
            r"@|[0-9]{10}", r["descriptor"] + " " + r["resolution_description"]
        )
    )


def clean(months):
    out = []
    seen = set()
    for month in months:
        for r in load(month):
            if not usable(r) or r["unique_key"] in seen:
                continue
            seen.add(r["unique_key"])
            out.append(r | {k: float(r[k]) for k in ("latitude", "longitude")})
    return out


def inject(rows, code, rate, seed):
    if not 0 < rate <= 0.25 or len(rows) < 8:
        raise ValueError("Use 0 < rate <= 0.25 and at least eight rows.")
    rng = random.Random(seed)
    out = [r.copy() for r in rows]
    n = max(1, round(len(rows) * rate))
    targets = rng.sample(range(len(rows)), n)
    if code == "a":
        field = rng.choice(["descriptor", "incident_zip", "agency"])
        for r in out:
            val = r.pop(field)
            if seed % 2:
                r["source_" + field] = val
        return out, set(range(len(out)))
    if code == "c":
        targets = list(range(len(rows) - n, len(rows)))
    if code == "g":
        top, count = Counter(r["agency"] for r in rows).most_common(1)[0]
        if count < n:
            raise ValueError("Rate exceeds largest agency share")
        targets = rng.sample([i for i, r in enumerate(rows) if r["agency"] == top], n)
    donors = rng.sample(sorted(set(range(len(rows))) - set(targets)), n)
    for j, (i, other) in enumerate(zip(targets, donors)):
        r = out[i]
        start = datetime.fromisoformat(r["created_date"])
        if code == "b":
            r["latitude"] = str(r["latitude"])
        elif code == "c":
            r["created_date"] = start.strftime("%d/%m/%Y %H:%M:%S")
        elif code == "d":
            r["latitude"], r["longitude"] = r["longitude"], r["latitude"]
        elif code in "ef":
            out[i] = r = rows[other].copy()
            if code == "f":
                r["unique_key"] = rows[i]["unique_key"]
                r["created_date"] = (
                    datetime.fromisoformat(r["created_date"])
                    - timedelta(seconds=rng.randint(1, 90))
                ).isoformat(timespec="milliseconds")
        elif code == "g":
            r["descriptor"] = None
        elif code == "h":
            r["closed_date"] = (
                start - timedelta(minutes=rng.randint(1, 90))
            ).isoformat(timespec="milliseconds")
        elif code == "i":
            r["borough"] = rng.choice(
                sorted({x["borough"] for x in rows} - {r["borough"]})
            )
        elif code == "j":
            choices = [
                v
                for complaint, v in [
                    ("Noise - Residential", "Loud Music/Party"),
                    ("Street Condition", "Pothole"),
                    ("HEAT/HOT WATER", "ENTIRE BUILDING"),
                    ("Illegal Parking", "Blocked Hydrant"),
                    ("Blocked Driveway", "No Access"),
                    ("UNSANITARY CONDITION", "PESTS"),
                    ("Traffic Signal Condition", "Controller"),
                ]
                if v != r["descriptor"]
                and complaint != r["complaint_type"]
                and not ("Noise" in r["complaint_type"] and "Noise" in complaint)
            ]
            r["descriptor"] = rng.choice(choices)
        elif code == "k":
            if j % 2:
                r["resolution_description"] = rng.choice(
                    [
                        "This case is still open and awaiting investigation.",
                        "A decision remains pending and work has not started.",
                    ]
                )
            else:
                r["status"] = "Open"
                r["resolution_description"] = "The complaint has been closed."
        elif code == "l":
            k = rng.choice(["descriptor", "resolution_description"])
            r[k] += (
                " "
                + [
                    "Contact: Riley Example",
                    "Call (212) 555-0148",
                    "test.user@example.invalid",
                    "Signed by Jordan Example",
                ][(seed + j) % 4]
            )
        else:
            raise ValueError(code)
    return out, set(targets)


def stream(rows, count, size, rate, seed):
    pool = rows[:]
    random.Random(seed).shuffle(pool)
    if size * count > len(pool):
        raise ValueError("Insufficient disjoint controls")
    for b in range(count):
        base = pool[b * size : (b + 1) * size]
        yield b, "clean", base, set()
        for code in LABELS:
            dirty, truth = inject(base, code, rate, seed + 100 * b + ord(code) + b)
            yield b, code, dirty, truth
