"""Fail-closed grammar. Every non-filler clause must be accounted for."""

import re
from decimal import Decimal
from .engine import validate

LABELS = {
    "salary": r"(?:gross )?(?:salary|pay|income|earn|kamata hu|vetan)",
    "basic": "basic(?: pay)?",
    "hra": "hra",
    "rent": "rent|kiraya",
    "c": r"(?:section )?80c|ppf|elss",
    "nps": r"additional nps|80ccd\(1b\)",
    "health": r"family premium|health premium|self premium",
    "parents": r"parents? premium",
    "interest": r"(?:self occupied |home loan )?interest",
}
UNITS = {
    "l": 100000,
    "lakh": 100000,
    "lakhs": 100000,
    "lac": 100000,
    "lpa": 100000,
    "k": 1000,
    "cr": 10000000,
    "crore": 10000000,
}
FLAGS = {
    "resident": (
        "resident|indian resident|resident indian",
        "nri|non resident|nonresident",
    ),
    "metro": (
        "metro|delhi|kolkata|chennai|mumbai",
        "non metro|pune|bengaluru|noida|gurugram|hyderabad",
    ),
    "family_senior": (
        "senior family|family senior",
        "non senior family|family under 60",
    ),
    "parent_senior": (
        "senior parents?|parents? senior",
        "non senior parents?|parents? under 60",
    ),
    "limited": ("repair loan|limited loan", "qualifying loan"),
}


def parse(text):
    if not isinstance(text, str) or len(text) > 3000:
        raise ValueError("Provide a short description.")
    p = {}

    def put(key, value):
        if key in p and p[key] != value:
            raise ValueError(f"Conflicting {key}. Which value is correct?")
        p[key] = value

    for group in re.findall(r"\d+(?:,\d+)+", text):
        if not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})", group):
            raise ValueError(
                "Please check comma grouping or separate clauses with spaces."
            )
    text = re.sub(
        r"(?<=\d),(?=\d)", "", text.lower().replace("₹", "").replace("non-", "non ")
    )
    for clause in re.split(r"[,;\n]|\.(?=\s|$)|\s+and\s+", text):
        s = " ".join(clause.split()).strip(" .")
        s = re.sub(r"^(?:(?:i am|i'm|i|my|meri|mera|main|bhai|me)\s+)+", "", s)
        s = re.sub(r" (?:hai|hu|hoon)$", "", s)
        if not s or s == "bhai":
            continue
        if s in (
            "no deductions",
            "no claims",
            "koi deduction nahi",
            "nothing to claim",
        ):
            put("none", True)
            continue
        if s in (
            "nothing else",
            "no other claims",
            "no other deductions",
            "bas itna",
            "that is all",
        ):
            put("done", True)
            continue
        a = re.fullmatch(
            r"(?:age(?: is)? |aged )?(\d{1,3})(?: years old| saal| yrs| year old)?", s
        )
        if a:
            put("age", int(a[1]))
            continue
        found = False
        for key, opts in FLAGS.items():
            for i, pattern in enumerate(opts):
                if re.fullmatch(pattern, s):
                    put(key, i == 0)
                    found = True
        if found:
            continue
        for key, label in LABELS.items():
            m = re.fullmatch(
                r"(?:(annual|yearly|monthly) )?(?:"
                + label
                + r")\s*(?:is |of |: ?|= ?)?(?:rs\.? ?)?(\d+(?:\.\d+)?)\s*(lpa|lakhs?|lac|l|k|cr|crore)?\s*(annual|yearly|per year|pa|monthly|per month|/month|/yr|salana)?",
                s,
            )
            if not m:
                continue
            periods = {
                v in ("monthly", "per month", "/month")
                for v in (m[1], m[4], "pa" if m[3] == "lpa" else None)
                if v
            }
            if len(periods) != 1:
                raise ValueError(f"Is {key} monthly or annual? Please specify one.")
            value = Decimal(m[2]) * UNITS.get(m[3], 1) * (12 if True in periods else 1)
            if value != int(value):
                raise ValueError("Provide whole annual rupees.")
            put(key, int(value))
            found = True
            break
        if not found:
            raise ValueError(
                f'Please clarify "{s[:75]}". Use a separate label, amount and period for each claim.'
            )
    none = p.pop("none", False)
    done = p.pop("done", False)
    if none and (p.keys() - {"age", "salary", "resident"}):
        raise ValueError("You mentioned no claims and claim details. Which is correct?")
    if not (none or done):
        raise ValueError(
            'Any other deductions or HRA? Add details or confirm "nothing else".'
        )
    for k, flag in [
        ("metro", "hra"),
        ("family_senior", "health"),
        ("parent_senior", "parents"),
        ("limited", "interest"),
        ("basic", "hra"),
    ]:
        if k in p and flag not in p:
            raise ValueError(f"Please specify {flag} or remove {k}.")
    validate(p, "2024-25")
    return p
