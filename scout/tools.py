"""The jobs API exposed as a LangChain tool.

Failures never raise into the graph. They come back as {"error": ...} so the
fetch node can record them in the run log and carry on with what it has.
"""
import json
import time

import requests
from langchain_core.tools import tool

from .config import load_settings

ADZUNA_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"
MAX_RETRIES = 3


def _normalise(item: dict, country: str) -> dict:
    salary_min = item.get("salary_min")
    salary_max = item.get("salary_max")
    # Adzuna flags estimated salaries; only publisher-stated pay counts as disclosed.
    predicted = str(item.get("salary_is_predicted", "0")) == "1"
    return {
        "id": str(item.get("id", "")),
        "title": item.get("title", ""),
        "company": (item.get("company") or {}).get("display_name") or "Unknown",
        "location": (item.get("location") or {}).get("display_name", ""),
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_disclosed": bool(salary_min or salary_max) and not predicted,
        "contract_time": item.get("contract_time"),
        "created": item.get("created"),
        "description": (item.get("description") or "")[:2000],
        "country": country,
    }


@tool
def search_jobs(title: str, location: str, max_days_old: int = 30,
                country: str = "in", max_results: int = 50) -> str:
    """Search live job postings for a title and location.

    Returns a JSON string: {"count": int, "results": [postings]} on success,
    or {"error": "..."} on failure.
    """
    settings = load_settings()
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        return json.dumps({"error": "ADZUNA_APP_ID / ADZUNA_APP_KEY not set"})

    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_app_key,
        "what": title,
        "where": location,
        "max_days_old": max_days_old,
        "results_per_page": min(max_results, settings.results_per_page),
        "content-type": "application/json",
    }
    url = ADZUNA_URL.format(country=country.lower())
    last_error = "unknown error"
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(url, params=params, timeout=15)
            if response.status_code == 429:          # rate limited: back off and retry
                last_error = "rate limited (HTTP 429)"
                time.sleep(2 ** attempt)
                continue
            response.raise_for_status()
            data = response.json()
            results = [_normalise(item, country) for item in data.get("results", [])]
            return json.dumps({"count": data.get("count", len(results)), "results": results})
        except requests.RequestException as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            time.sleep(1 + attempt)
    return json.dumps({"error": f"Jobs API failed for '{title}' in {location}: {last_error}"})
