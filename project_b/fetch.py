"""Fetch official aggregate counts and a fixed-window monthly sample."""

import csv, io, json, gzip, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
API = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
FIELDS = "unique_key,created_date,closed_date,agency,complaint_type,descriptor,incident_zip,borough,latitude,longitude,status,resolution_description".split(
    ","
)
YEAR = "created_date >= '2023-01-01' AND created_date < '2024-01-01'"


def get(params):
    url = API + "?" + urllib.parse.urlencode({"$" + k: v for k, v in params.items()})
    for retry in range(4):
        try:
            with urllib.request.urlopen(url, timeout=110) as res:
                body = res.read().decode("utf-8-sig")
            rows = list(csv.DictReader(io.StringIO(body)))
            if not rows:
                raise ValueError(body[:160])
            return rows
        except Exception as e:
            if hasattr(e, "read"):
                print(e.read()[:300])
            print(str(e), params, flush=True)
            if retry == 3:
                raise
            time.sleep(3 * 2**retry)


def fetch(i):
    if not i:
        params = dict(
            select="count(*) as total,"
            + ",".join(f"count({k}) as filled_{k}" for k in FIELDS),
            where=YEAR,
        )
    elif i == 14:
        params = dict(
            select="unique_key,created_date,closed_date",
            where=YEAR + " AND closed_date < created_date",
            limit=5,
        )
    elif i == 13:
        params = dict(
            select="count(*) as reversed_dates",
            where=YEAR + " AND closed_date < created_date",
        )
    else:
        start = f"2023-{i:02}-15"
        params = dict(
            select=",".join(FIELDS),
            where=f"created_date >= '{start}' AND created_date < '2023-{i:02}-16'",
            order="created_date ASC,unique_key ASC",
            limit=1500,
        )
    rows = get(params)
    print(i, len(rows), rows[0] if i in (0, 13) else rows[0]["unique_key"], flush=True)
    dest = DATA / f"{i:02}.json.gz"
    if i == 14:
        assert all(r["closed_date"] < r["created_date"] for r in rows)
    elif i in (0, 13):
        assert len(rows) == 1 and all(v.isdigit() for v in rows[0].values())
    else:
        assert len(rows) == 1500 and all(
            r["created_date"].startswith(start) for r in rows
        )
    dest.write_bytes(gzip.compress(json.dumps(rows).encode(), mtime=0))


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, [0, 13, 14, *range(1, 13)]))
