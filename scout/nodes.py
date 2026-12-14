"""Graph nodes. Each takes the state and returns only the keys it changes.

A note on interrupt(): when the graph resumes, LangGraph re-runs the node that paused
from its first line. So the clarify node does nothing before calling interrupt(),
which means the re-run has no side effects.
"""
import json

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt

from .analysis import compute_stats, confidence_by_count, untraced_figures
from .config import COUNTRY_CURRENCY, load_settings
from .llm import get_chat_model
from .postings import dedupe
from .prompts import ASSESS_PROMPT, BRIEF_PROMPT, FETCH_PROMPT, PLAN_PROMPT
from .state import (GraphState, Insight, MarketBrief, Recommendations,
                    RequestAssessment, SearchPlan)
from .tools import search_jobs


def intake_node(state: GraphState) -> dict:
    """Parse the request into a RequestSpec and decide whether a clarifying pause is needed."""
    llm = get_chat_model().with_structured_output(RequestAssessment)
    assessment = llm.invoke([SystemMessage(ASSESS_PROMPT), HumanMessage(state["request"])])
    questions = [] if assessment.is_clear else assessment.clarifying_questions[:3]
    return {
        "spec": assessment.spec.model_dump(),
        "clarification_questions": questions,
        "notes": [f"Parsed request: role='{assessment.spec.role}', location='{assessment.spec.location}'"],
    }


def clarify_node(state: GraphState) -> dict:
    """Pause the graph, show the questions, and resume with the user's answer."""
    questions = state["clarification_questions"]
    answer = interrupt({"type": "clarification", "questions": questions})
    answer_text = str(answer).strip() or "No preference given"
    return {
        "clarification_answers": answer_text,
        "clarified": True,
        "notes": [f"Asked {len(questions)} clarifying question(s)", f"User answered: {answer_text}"],
    }


def plan_node(state: GraphState) -> dict:
    """Draft the search plan. Settings-driven values are set in code, not left to the LLM."""
    settings = load_settings()
    context = (
        f"Original request: {state['request']}\n"
        f"Parsed spec: {json.dumps(state['spec'])}\n"
        f"Clarifications from user: {state.get('clarification_answers') or 'none'}"
    )
    llm = get_chat_model().with_structured_output(SearchPlan)
    plan = llm.invoke([SystemMessage(PLAN_PROMPT), HumanMessage(context)])
    plan.target_postings = settings.target_postings
    return {
        "search_plan": plan.model_dump(),
        "fetch_round": 0,
        "notes": [f"Search plan: titles={plan.title_variants}, window={plan.max_days_old} days"],
    }


def fetch_node(state: GraphState) -> dict:
    """Model-driven tool calling: the LLM chooses the search calls, the graph executes them."""
    settings = load_settings()
    spec, plan = state["spec"], state["search_plan"]
    country = (spec.get("country") or settings.default_country).lower()
    days = plan["max_days_old"]

    llm = get_chat_model().bind_tools([search_jobs])
    ai_message = llm.invoke([
        SystemMessage(FETCH_PROMPT),
        HumanMessage(f"Title variants: {plan['title_variants']}. Location: {plan['location']}."),
    ])
    titles = [c["args"].get("title") for c in ai_message.tool_calls if c["args"].get("title")]
    titles = titles or plan["title_variants"]   # fall back to the plan if the model made no calls

    new_postings, errors = [], []
    for title in titles:
        # Location, country and window are forced from the plan, not trusted from the model.
        raw = search_jobs.invoke({"title": title, "location": plan["location"],
                                  "max_days_old": days, "country": country})
        data = json.loads(raw)
        if "error" in data:
            errors.append(data["error"])
            continue
        new_postings.extend(data["results"])

    merged = dedupe(state.get("postings", []) + new_postings)
    round_no = state.get("fetch_round", 0) + 1
    notes = [f"Fetch round {round_no}: {len(titles)} search(es), {len(new_postings)} raw results, "
             f"{len(merged)} unique after dedupe"]
    notes += [f"Jobs API issue: {e}" for e in sorted(set(errors))]
    return {"postings": merged, "fetch_round": round_no, "notes": notes}


def broaden_node(state: GraphState) -> dict:
    """Widen the search window (capped at 90 days) before fetching again."""
    plan = dict(state["search_plan"])
    old_days = plan["max_days_old"]
    plan["max_days_old"] = min(old_days * 2, 90)
    count = len(state.get("postings", []))
    return {
        "search_plan": plan,
        "notes": [f"Only {count} unique postings; widening window from {old_days} to {plan['max_days_old']} days"],
    }


def analyse_node(state: GraphState) -> dict:
    """Compute the market statistics in batches, then merge them."""
    settings = load_settings()
    spec = state["spec"]
    country = (spec.get("country") or settings.default_country).lower()
    currency = spec.get("currency") or COUNTRY_CURRENCY.get(country, "USD")
    window = state["search_plan"]["max_days_old"]
    stats = compute_stats(state.get("postings", []), currency,
                          batch_size=settings.batch_size, window_days=window)
    return {
        "stats": stats,
        "notes": [f"Analysed {stats['demand']['postings']} unique postings in {stats['batches']} batch(es)"],
    }


def fallback_brief(state: GraphState) -> MarketBrief:
    """Deterministic brief used when there are no postings or the LLM keeps failing."""
    stats, spec = state["stats"], state["spec"]
    n = stats["demand"]["postings"]
    pay, skills = stats["pay"], stats["skills"]
    role, location = spec["role"], spec["location"]
    cur = pay["currency"]

    insights = [Insight(
        finding=f"{n} unique postings found for {role} in {location} in the last {stats['window_days']} days",
        confidence=confidence_by_count(n), confidence_reason=f"Based on {n} postings",
        postings_count=n)]
    if pay["median"]:
        insights.append(Insight(
            finding=f"Median advertised pay is {cur} {pay['median']:,} a year",
            confidence=pay["confidence"],
            confidence_reason=f"Based on the {pay['disclosed']} postings that disclose pay",
            postings_count=pay["disclosed"]))
    if skills:
        top = skills[:3]
        insights.append(Insight(
            finding="Most requested skills: " + ", ".join(f"{s['skill']} ({s['postings']})" for s in top),
            confidence=top[0]["confidence"],
            confidence_reason="Counted once per posting",
            postings_count=top[0]["postings"]))

    band = (f"{cur} {pay['p25']:,} to {pay['p75']:,} a year" if pay["p25"]
            else "Not enough disclosed pay data")
    return MarketBrief(
        summary=(f"The agent found {n} unique postings for {role} in {location}. "
                 "This is an automatic summary without model narration."),
        insights=insights,
        recommendations=Recommendations(
            job_title=role, salary_band=band,
            lead_skills=[s["skill"] for s in skills[:5]]),
        hiring_outlook="Competitive",
        outlook_reason="Default outlook: evidence was too thin for a stronger call",
        run_notes=[],
    )


def write_brief_node(state: GraphState) -> dict:
    """Write the brief with the LLM, validate it, retry once, then fall back to deterministic output."""
    stats = state["stats"]
    new_notes: list[str] = []

    if stats["demand"]["postings"] == 0:
        brief = fallback_brief(state)
        new_notes.append("No postings found; the brief is a directional placeholder")
    else:
        brief = None
        llm = get_chat_model().with_structured_output(MarketBrief)
        messages = [SystemMessage(BRIEF_PROMPT),
                    HumanMessage(json.dumps({"spec": state["spec"], "stats": stats}, indent=2))]
        for attempt in range(2):
            try:
                brief = llm.invoke(messages)
                break
            except Exception as exc:  # malformed structured output, provider errors, etc.
                new_notes.append(f"Brief generation attempt {attempt + 1} failed ({type(exc).__name__})")
        if brief is None:
            brief = fallback_brief(state)
            new_notes.append("Used the deterministic brief after LLM failures")

    flagged = untraced_figures(brief.model_dump_json(), json.dumps(stats))
    if flagged:
        new_notes.append("Figures not found in computed stats, verify before sharing: " + ", ".join(flagged))

    full_log = list(state.get("notes", [])) + new_notes
    brief.run_notes = full_log + brief.run_notes
    return {"brief": brief.model_dump(), "notes": new_notes}
