"""Bridge between the web app and the LangGraph agent.

Holds one compiled graph, so MemorySaver keeps paused runs alive between HTTP requests,
and a small in-memory registry of runs. For production, move both to a database.
"""
import logging
import uuid

from langgraph.types import Command

from .graph import build_graph

log = logging.getLogger(__name__)
_graph = build_graph()
_runs: dict[str, dict] = {}


def start_run(request: str) -> dict:
    run_id = str(uuid.uuid4())
    _runs[run_id] = {"config": {"configurable": {"thread_id": run_id}}, "status": "running",
                     "questions": [], "answers": [], "brief": None, "stats": None, "error": None}
    try:
        result = _graph.invoke({"request": request}, _runs[run_id]["config"])
    except Exception as exc:
        return _fail(run_id, exc)
    return _record(run_id, result)


def answer_run(run_id: str, answer: str) -> dict:
    run = _runs.get(run_id)
    if run is None:
        raise KeyError(run_id)
    if run["status"] != "needs_input":
        raise ValueError("This search is not waiting for an answer.")
    run["answers"].append({"questions": run["questions"], "answer": answer})
    run["status"] = "running"
    try:
        result = _graph.invoke(Command(resume=answer), run["config"])
    except Exception as exc:
        return _fail(run_id, exc)
    return _record(run_id, result)


def get_run(run_id: str) -> dict | None:
    if run_id not in _runs:
        return None
    return _public(run_id)


def _record(run_id: str, result: dict) -> dict:
    run = _runs[run_id]
    if "__interrupt__" in result:
        run.update(status="needs_input", questions=result["__interrupt__"][0].value["questions"])
    else:
        run.update(status="done", brief=result["brief"], stats=result.get("stats"))
    return _public(run_id)


def _fail(run_id: str, exc: Exception) -> dict:
    log.exception("Run %s failed", run_id)
    _runs[run_id].update(
        status="error",
        error=(f"The agent could not finish this search ({type(exc).__name__}). "
               "Check your API keys in .env and try again."))
    return _public(run_id)


def _public(run_id: str) -> dict:
    run = _runs[run_id]
    return {"run_id": run_id, "status": run["status"], "questions": run["questions"],
            "brief": run["brief"], "stats": run["stats"], "error": run["error"]}
