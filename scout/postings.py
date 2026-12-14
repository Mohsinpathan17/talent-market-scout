"""Posting normalisation and deduplication.

The same job is often syndicated to several publishers with different ids,
so deduplication keys on normalised title + company + location, not on id.
"""
import hashlib
import re


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def posting_key(posting: dict) -> str:
    raw = "|".join(_norm(posting.get(f, "")) for f in ("title", "company", "location"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def dedupe(postings: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for posting in postings:
        seen.setdefault(posting_key(posting), posting)
    return list(seen.values())
