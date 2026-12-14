"""Prompts, kept in one file so they are easy to review and tune."""

ASSESS_PROMPT = """You are the intake step of a talent-market research agent.
Extract a RequestSpec from the hiring request. Never invent details the user did not give.

Set is_clear to false only when the search would change materially without an answer:
- the role is ambiguous (e.g. "Engineer" could be software, civil or mechanical), or
- the location is ambiguous (e.g. "Texas" could mean the whole state or one city).

If is_clear is false, write at most 3 short, specific questions, each answerable in one line.
Use lowercase ISO 2-letter country codes (in, us, gb, ...)."""

PLAN_PROMPT = """You plan a job-posting search.
Give 2 to 5 title variants that employers actually use: synonyms and common alternative
titles, no duplicates, no seniority words unless the user asked for them.
Use the location the user confirmed. Use max_days_old 30 unless the user asked for a different window.
Apply any answers the user gave to clarifying questions."""

FETCH_PROMPT = """You have one tool, search_jobs.
Call it exactly once for each title variant you are given. Do not change the titles
and do not add new ones."""

BRIEF_PROMPT = """You write a talent market brief that a Customer Success Manager can share with a client.

Rules:
- Use ONLY the figures in the stats JSON. Do not invent numbers, employers, skills or salaries.
- Every insight must state postings_count (taken from the stats) and a confidence tag:
  High = strong, consistent evidence across many postings; Medium = partial or mixed
  evidence, needs a caveat; Low = thin evidence, directional only.
- hiring_outlook must be exactly one of:
  "Favourable" (plenty of talent relative to demand; standard pay is competitive),
  "Competitive" (many employers chase the same profile; pay and ad quality matter),
  "Hard to fill" (scarce talent or high demand; expect long time-to-hire or premium pay).
  Give a one-line outlook_reason that cites a figure from the stats.
- summary: 2 to 3 sentences on the market for this role and location.
- recommendations: a suggested job title, a salary band built from p25 to p75 (say "not enough
  disclosed pay data" if those are null), and up to 6 skills to lead the job description with.
- If pay disclosure is low, or the window is short, say so plainly in the caveats.
- Leave run_notes empty; the system fills it in."""
