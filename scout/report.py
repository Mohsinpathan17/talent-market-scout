"""Render the structured brief as readable Markdown."""


def to_markdown(brief: dict) -> str:
    rec = brief["recommendations"]
    lines = [
        "# Talent Market Brief", "",
        "## Summary", brief["summary"], "",
        "## Insights",
    ]
    for insight in brief["insights"]:
        lines.append(
            f"- **{insight['finding']}**: confidence {insight['confidence']} "
            f"({insight['postings_count']} postings). {insight['confidence_reason']}.")
    lines += [
        "", "## Recommendations",
        f"- **Suggested job title:** {rec['job_title']}",
        f"- **Salary band:** {rec['salary_band']}",
        f"- **Lead the job description with:** {', '.join(rec['lead_skills']) or 'n/a'}",
        "", "## Hiring outlook",
        f"**{brief['hiring_outlook']}**: {brief['outlook_reason']}",
        "", "## Run notes",
    ]
    lines += [f"- {note}" for note in brief["run_notes"]] or ["- None"]
    return "\n".join(lines) + "\n"
