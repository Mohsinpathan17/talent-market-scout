"""Deterministic analysis: every number in the brief is computed here, in code.

The LLM only narrates these figures. That keeps the brief traceable to real
postings, and lets us check the LLM's figures against the computed ones.

Analysis runs in batches and merges the partial results, so the same code path
works for 20 postings or 2,000 without exceeding any context window.
"""
import re
import statistics
from collections import Counter
from datetime import datetime, timedelta, timezone

MIN_PLAUSIBLE_ANNUAL = 1000   # below this, a "salary" is probably hourly or a parse error
RECENT_DAYS = 14

# Canonical skill name -> regex. Variant spellings are merged into one canonical name.
SKILL_PATTERNS = {
    "Python": r"\bpython\b",
    "SQL": r"\bsql\b",
    "PostgreSQL": r"\bpostgres(?:ql)?\b",
    "MySQL": r"\bmysql\b",
    "MongoDB": r"\bmongo(?:db)?\b",
    "Excel": r"\bexcel\b",
    "Power BI": r"\bpower\s?bi\b",
    "Tableau": r"\btableau\b",
    "Pandas": r"\bpandas\b",
    "Spark": r"\b(?:py)?spark\b",
    "Machine Learning": r"\bmachine learning\b",
    "Deep Learning": r"\bdeep learning\b",
    "LangChain": r"\blangchain\b",
    "Java": r"\bjava\b",
    "JavaScript": r"\bjavascript\b",
    "React": r"\breact(?:\.?js)?\b",
    "Node.js": r"\bnode(?:\.?js)?\b",
    "Flask": r"\bflask\b",
    "Django": r"\bdjango\b",
    "FastAPI": r"\bfastapi\b",
    "AWS": r"\baws\b|amazon web services",
    "Azure": r"\bazure\b",
    "GCP": r"\bgcp\b|google cloud",
    "Docker": r"\bdocker\b",
    "Kubernetes": r"\bkubernetes\b|\bk8s\b",
    "Git": r"\bgit\b",
    "REST APIs": r"\brest(?:ful)?\s+apis?\b",
}
_COMPILED = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in SKILL_PATTERNS.items()}


def extract_skills(text: str) -> set[str]:
    """Return the canonical skills mentioned in text. Each skill counts once per posting."""
    return {name for name, pattern in _COMPILED.items() if pattern.search(text)}


def confidence_by_count(support: int) -> str:
    """Confidence tag for a finding supported by `support` postings.

    Thresholds are a judgement call, documented in WRITEUP.md:
    High >= 30 postings, Medium >= 10, otherwise Low (directional only).
    """
    if support >= 30:
        return "High"
    if support >= 10:
        return "Medium"
    return "Low"


def _annual_midpoint(posting: dict) -> float | None:
    if not posting.get("salary_disclosed"):
        return None
    values = [v for v in (posting.get("salary_min"), posting.get("salary_max")) if v]
    if not values:
        return None
    mid = sum(values) / len(values)
    return mid if mid >= MIN_PLAUSIBLE_ANNUAL else None


def _is_recent(created: str | None, now: datetime) -> bool:
    if not created:
        return False
    try:
        posted = datetime.fromisoformat(created.replace("Z", "+00:00"))
    except ValueError:
        return False
    return now - posted <= timedelta(days=RECENT_DAYS)


def _analyse_batch(batch: list[dict], now: datetime) -> dict:
    partial = {"skills": Counter(), "employers": Counter(), "pay": [], "recent": 0}
    for posting in batch:
        text = f"{posting.get('title', '')} {posting.get('description', '')}"
        partial["skills"].update(extract_skills(text))
        partial["employers"][posting.get("company") or "Unknown"] += 1
        if _is_recent(posting.get("created"), now):
            partial["recent"] += 1
        mid = _annual_midpoint(posting)
        if mid is not None:
            partial["pay"].append(mid)
    return partial


def compute_stats(postings: list[dict], currency: str, batch_size: int = 200,
                  window_days: int = 30) -> dict:
    now = datetime.now(timezone.utc)
    batches = [postings[i:i + batch_size] for i in range(0, len(postings), batch_size)]
    partials = [_analyse_batch(batch, now) for batch in batches]

    # Merge step: counters add, pay lists concatenate, so batching never changes the answer.
    skills = sum((p["skills"] for p in partials), Counter())
    employers = sum((p["employers"] for p in partials), Counter())
    pay = [v for p in partials for v in p["pay"]]
    recent = sum(p["recent"] for p in partials)

    n = len(postings)
    pay_block = {
        "currency": currency,
        "period": "annual",
        "disclosed": len(pay),
        "disclosed_share_pct": round(100 * len(pay) / n, 1) if n else 0.0,
        "confidence": confidence_by_count(len(pay)),
        "p25": None, "median": None, "p75": None,
    }
    if pay:
        if len(pay) >= 2:
            q1, q2, q3 = statistics.quantiles(pay, n=4, method="inclusive")
        else:
            q1 = q2 = q3 = pay[0]
        pay_block.update(p25=round(q1), median=round(q2), p75=round(q3))

    return {
        "window_days": window_days,
        "batches": len(batches),
        "demand": {
            "postings": n,
            "recent_14d": recent,
            "recent_window_days": RECENT_DAYS,
            "top_employers": [{"name": name, "postings": c} for name, c in employers.most_common(5)],
        },
        "pay": pay_block,
        "skills": [
            {"skill": name, "postings": c, "share_pct": round(100 * c / n, 1),
             "confidence": confidence_by_count(c)}
            for name, c in skills.most_common(12)
        ],
    }


# ---------- Traceability check on LLM output ----------

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _figures(text: str) -> set[str]:
    found = set()
    for match in _NUM.finditer(text):
        try:
            value = float(match.group().replace(",", ""))
        except ValueError:
            continue
        found.add(str(int(value)) if value.is_integer() else str(value))
    return found


def untraced_figures(brief_text: str, stats_json: str) -> list[str]:
    """Figures of 10 or more in the brief that do not appear in the computed stats.

    Small numbers (counts of 1-9, "2-3 sentences") are ignored as noise. Anything
    flagged is reported in the run notes so a human checks it before sharing.
    """
    allowed = _figures(stats_json)
    return sorted(f for f in _figures(brief_text) if f not in allowed and float(f) >= 10)
