"""All checks return {code: {row index: reason}}. No truth labels enter here."""

from collections import Counter, defaultdict
from datetime import datetime
from statistics import median
import re, math
from .batches import CONTACT, LABELS, FIELDS


def stamp(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def shape(value):
    return re.sub("[0-9]", "9", str(value))


def cell(r):
    return (
        r.get("agency"),
        r.get("complaint_type"),
        r.get("descriptor"),
        r.get("latitude"),
        r.get("longitude"),
    )


def chars(s):
    return Counter(s[i : i + 3].lower() for i in range(len(s) - 2))


def fit(rows):
    m = {}
    m["keys"] = Counter(tuple(sorted(r)) for r in rows)
    m["type"] = Counter(type(r["latitude"]) for r in rows)
    m["date"] = Counter(shape(r["created_date"]) for r in rows)
    for field in ["latitude", "longitude"]:
        a = [r[field] for r in rows]
        center = median(a)
        m[field] = (center, median(abs(x - center) for x in a))
    m["zip"] = defaultdict(Counter)
    m["problem"] = defaultdict(Counter)
    m["status"] = defaultdict(Counter)
    m["grams"] = Counter()
    m["shared_contacts"] = Counter(
        v for r in rows for v in CONTACT.findall(r["resolution_description"])
    )
    m["location"] = Counter()
    m["agency"] = Counter()
    m["durations"] = []
    for r in rows:
        m["zip"][r["incident_zip"]][r["borough"]] += 1
        m["problem"][r["descriptor"]][r["complaint_type"]] += 1
        m["status"][r["resolution_description"]][r["status"]] += 1
        m["location"][cell(r)] += 1
        m["agency"][r["agency"]] += 1
        m["grams"].update(chars(r["descriptor"] + " " + r["resolution_description"]))
        m["durations"].append(
            (stamp(r["closed_date"]) - stamp(r["created_date"])).total_seconds()
        )
    m["low"] = min(m["durations"])
    m["n"] = len(rows)
    return m


def scan(rows, m, policy):
    hits = defaultdict(dict)

    def flag(c, i, msg):
        hits[c][i] = msg

    exact = {}
    groups = defaultdict(list)
    counts = Counter()
    gaps = defaultdict(list)
    for i, r in enumerate(rows):
        lat, lon = r.get("latitude"), r.get("longitude")
        date = r.get("created_date")
        start, end = stamp(date), stamp(r.get("closed_date"))
        agency = r.get("agency")
        desc = str(r.get("descriptor") or "")
        res = str(r.get("resolution_description") or "")
        if policy["a"] == "rule":
            if set(r) != set(FIELDS):
                flag(
                    "a",
                    i,
                    "Missing or extra fields: " + str(sorted(set(FIELDS) ^ set(r))),
                )
        elif not m["keys"][tuple(sorted(r))]:
            flag("a", i, "Schema frequency in training = 0")
        if policy["b"] == "rule":
            if type(lat) not in (float, int) or type(lon) not in (float, int):
                flag("b", i, "Coordinate must be numeric")
        elif not m["type"][type(lat)]:
            flag("b", i, "Unseen latitude data type")
        if policy["c"] == "rule":
            if not start or "T" not in date:
                flag("c", i, "created_date needs ISO date and time")
        elif not m["date"][shape(date)]:
            flag("c", i, "Timestamp pattern unseen in training")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            if policy["d"] == "rule":
                if lat < 0 and lon > 0:
                    flag("d", i, "Latitude negative and longitude positive for NYC")
            else:
                for f in ("latitude", "longitude"):
                    mu, mad = m[f]
                    z = abs(r[f] - mu) / max(mad * 1.4826, 1e-8)
                    if z > 8:
                        flag("d", i, f + " robust z score %.2f" % z)
        key = tuple(r.get(k) for k in sorted(r))
        if policy["e"] == "stat":
            key = r.get("unique_key")
        if key in exact:
            for idx in [i, exact[key]]:
                flag(
                    "e",
                    idx,
                    (
                        "Exact row repeated"
                        if policy["e"] == "rule"
                        else "Key frequency exceeds training maximum of one"
                    ),
                )
        exact[key] = i
        if start and lat is not None:
            bucket = cell(r)
            for j, other in groups[bucket]:
                delta = abs((start - other).total_seconds())
                if rows[j]["unique_key"] == r["unique_key"]:
                    continue
                if policy["f"] == "rule":
                    if delta > 60:
                        continue
                    why = "Same agency, issue and coordinates within 60s"
                else:
                    # Approximate chance of a second arrival under homogeneous time.
                    risk = (m["location"][bucket] + 1) / m["n"] * (1 + delta) / 86400
                    if risk > 0.000001 or delta > 120:
                        continue
                    why = "Rare space/time collision score %.2g" % risk
                flag("f", j, why)
                flag("f", i, why)
            groups[bucket].append((i, start))
        counts[agency] += 1
        if "descriptor" in r and not desc:
            gaps[agency].append(i)
        if start and end:
            secs = (end - start).total_seconds()
            if policy["h"] == "rule" and secs < 0:
                flag("h", i, "closed_date precedes created_date")
            if policy["h"] == "stat" and secs < m["low"]:
                flag("h", i, f'Duration {secs:g}s below fitted minimum {m["low"]:g}s')
        z = str(r.get("incident_zip") or "")
        borough = r.get("borough")
        if policy["i"] == "rule":
            # Coarse NYC prefixes. Shared 104/110/116 exceptions require review.
            allowed = {
                "100": "MANHATTAN",
                "101": "MANHATTAN",
                "103": "STATEN ISLAND",
                "104": "BRONX",
                "111": "QUEENS",
                "112": "BROOKLYN",
                "113": "QUEENS",
                "114": "QUEENS",
                "116": "QUEENS",
            }
            if z[:3] in allowed and allowed[z[:3]] != borough:
                flag("i", i, "ZIP prefix disagrees with borough map")
        else:
            freq = m["zip"].get(z, Counter())
            if freq.total() >= 5 and freq[borough] / freq.total() < 0.05:
                flag("i", i, f"Borough seen {freq[borough]}/{freq.total()} for ZIP")
        issue = str(r.get("complaint_type") or "")
        if policy["j"] == "rule":
            for token, word in [
                ("pothole", "street"),
                ("music", "noise"),
                ("blocked hydrant", "parking"),
                ("entire building", "heat"),
            ]:
                if token in desc.lower() and word not in issue.lower():
                    flag("j", i, "Descriptor keyword expects " + word)
        else:
            freq = m["problem"].get(desc, Counter())
            if freq.total() >= 10 and freq[issue] / freq.total() < 0.01:
                flag(
                    "j",
                    i,
                    f"Complaint occurs {freq[issue]}/{freq.total()} for descriptor",
                )
        status = r.get("status")
        if policy["k"] == "rule":
            if (
                status == "Closed"
                and re.search(
                    "still open|awaiting investigation|not yet closed|remains pending",
                    re.sub(r"[^.]*original complaint[^.]*", "", res, flags=re.I),
                    re.I,
                )
            ) or (
                status != "Closed"
                and re.search("has been closed|case closed", res, re.I)
            ):
                flag("k", i, "Resolution wording conflicts with status")
        else:
            freq = m["status"].get(res, Counter())
            if freq.total() >= 4 and freq[status] == 0:
                flag(
                    "k",
                    i,
                    f"Unseen status for template with {freq.total()} observations",
                )
        text = desc + " " + res
        if policy["l"] == "rule":
            if CONTACT.search(desc) or any(
                m["shared_contacts"][token] < 5 for token in CONTACT.findall(res)
            ):
                flag("l", i, "Potential contact detail [redacted]")
        else:
            grams = chars(text)
            novelty = sum(v for gram, v in grams.items() if not m["grams"][gram])
            if novelty >= 10:
                flag("l", i, f"{novelty} unseen character trigrams, review text")
    for agency, idx in gaps.items():
        n = counts[agency]
        if policy["g"] == "rule":
            if len(idx) / n < 0.20:
                continue
            msg = f"{agency} descriptor missing {len(idx)}/{n} (20% limit)"
        else:
            baseline = 1 / (m["agency"][agency] + 2)
            z = (len(idx) - n * baseline) / math.sqrt(n * baseline * (1 - baseline))
            if z < 3:
                continue
            msg = f"{agency} smoothed null z={z:.1f}"
        for i in idx:
            flag("g", i, msg)
    return dict(hits)


POLICIES = {name: dict.fromkeys(LABELS, name) for name in ("rule", "stat")}
