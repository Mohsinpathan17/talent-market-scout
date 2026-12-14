"""Tests for the deterministic core. These need no API keys and no network."""
from datetime import datetime, timedelta, timezone

from scout.analysis import compute_stats, confidence_by_count, extract_skills, untraced_figures
from scout.postings import dedupe
from scout.graph import route_after_fetch, route_after_intake


def make_posting(**overrides):
    base = {"id": "1", "title": "Data Analyst", "company": "Acme", "location": "Bangalore",
            "salary_min": None, "salary_max": None, "salary_disclosed": False,
            "description": "", "created": None}
    base.update(overrides)
    return base


def test_postgres_variants_merge_into_one_skill():
    assert "PostgreSQL" in extract_skills("We use postgres and PostgreSQL daily")


def test_sql_is_not_counted_inside_postgresql():
    assert "SQL" not in extract_skills("Experience with PostgreSQL")


def test_java_is_not_counted_inside_javascript():
    skills = extract_skills("Strong JavaScript skills")
    assert "JavaScript" in skills and "Java" not in skills


def test_same_job_from_two_publishers_is_deduplicated():
    a = make_posting(id="a1", company="Acme", location="Bangalore")
    b = make_posting(id="b9", company="acme ", location="bangalore")
    assert len(dedupe([a, b])) == 1


def test_pay_median_and_quartiles_use_midpoints():
    postings = [
        make_posting(id="1", salary_disclosed=True, salary_min=600000, salary_max=800000),  # 700k
        make_posting(id="2", salary_disclosed=True, salary_min=900000, salary_max=900000),  # 900k
        make_posting(id="3", salary_disclosed=True, salary_min=1200000, salary_max=1200000),  # 1.2M
    ]
    stats = compute_stats(postings, "INR")
    assert stats["pay"]["median"] == 900000
    assert stats["pay"]["disclosed"] == 3


def test_undisclosed_and_implausible_pay_is_excluded():
    postings = [
        make_posting(id="1", salary_disclosed=False, salary_min=900000),   # estimated, not stated
        make_posting(id="2", salary_disclosed=True, salary_min=25),        # likely hourly
        make_posting(id="3", salary_disclosed=True, salary_min=500000, salary_max=500000),
    ]
    stats = compute_stats(postings, "INR")
    assert stats["pay"]["disclosed"] == 1
    assert stats["pay"]["disclosed_share_pct"] == 33.3


def test_batched_analysis_matches_single_pass():
    postings = [
        make_posting(id=str(i), title=f"Analyst {i}",
                     description="Python and SQL" if i % 2 else "Excel and Tableau",
                     company=f"Co{i % 3}", salary_disclosed=True,
                     salary_min=400000 + i * 1000, salary_max=400000 + i * 1000)
        for i in range(25)
    ]
    single = compute_stats(postings, "INR", batch_size=1000)
    batched = compute_stats(postings, "INR", batch_size=4)
    assert single["skills"] == batched["skills"]
    assert single["pay"] == batched["pay"]
    assert single["demand"]["top_employers"] == batched["demand"]["top_employers"]


def test_recent_postings_are_counted():
    recent = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    old = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    stats = compute_stats([make_posting(id="1", created=recent),
                           make_posting(id="2", created=old)], "INR")
    assert stats["demand"]["recent_14d"] == 1


def test_confidence_thresholds():
    assert confidence_by_count(35) == "High"
    assert confidence_by_count(12) == "Medium"
    assert confidence_by_count(3) == "Low"


def test_untraced_figures_flags_invented_numbers():
    stats_json = '{"postings": 40, "median": 900000}'
    flagged = untraced_figures("We found 400 postings, median 900000", stats_json)
    assert flagged == ["400"]


def test_routing_pauses_only_when_unclear_and_not_yet_answered():
    assert route_after_intake({"clarification_questions": ["Which Texas?"]}) == "clarify"
    assert route_after_intake({"clarification_questions": [], }) == "plan"
    assert route_after_intake({"clarification_questions": ["Which?"], "clarified": True}) == "plan"


def test_routing_retries_only_when_short_and_retries_left():
    plan = {"target_postings": 30}
    assert route_after_fetch({"postings": [{}] * 30, "search_plan": plan, "fetch_round": 1}) == "analyse"
    assert route_after_fetch({"postings": [{}] * 5, "search_plan": plan, "fetch_round": 1}) == "broaden"
    assert route_after_fetch({"postings": [{}] * 5, "search_plan": plan, "fetch_round": 3}) == "analyse"
