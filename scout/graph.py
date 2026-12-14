"""Graph wiring: nodes, edges, the two routing decisions and the checkpointer.

  START -> intake -[unclear]-> clarify (interrupt) -> plan -> fetch
  fetch -[enough postings or retries used]-> analyse -> write_brief -> END
  fetch -[too few, retries left]-> broaden -> fetch
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .config import load_settings
from .nodes import (analyse_node, broaden_node, clarify_node, fetch_node,
                    intake_node, plan_node, write_brief_node)
from .state import GraphState


def route_after_intake(state: GraphState) -> str:
    needs_pause = bool(state.get("clarification_questions")) and not state.get("clarified")
    return "clarify" if needs_pause else "plan"


def route_after_fetch(state: GraphState) -> str:
    settings = load_settings()
    enough = len(state.get("postings", [])) >= state["search_plan"]["target_postings"]
    retries_left = state.get("fetch_round", 0) <= settings.max_fetch_retries
    if enough or not retries_left:
        return "analyse"   # continue with what we have; the brief will say so
    return "broaden"


def build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("intake", intake_node)
    graph.add_node("clarify", clarify_node)
    graph.add_node("plan", plan_node)
    graph.add_node("fetch", fetch_node)
    graph.add_node("broaden", broaden_node)
    graph.add_node("analyse", analyse_node)
    graph.add_node("write_brief", write_brief_node)

    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", route_after_intake,
                                {"clarify": "clarify", "plan": "plan"})
    graph.add_edge("clarify", "plan")
    graph.add_edge("plan", "fetch")
    graph.add_conditional_edges("fetch", route_after_fetch,
                                {"broaden": "broaden", "analyse": "analyse"})
    graph.add_edge("broaden", "fetch")
    graph.add_edge("analyse", "write_brief")
    graph.add_edge("write_brief", END)

    # MemorySaver keeps paused runs in memory, keyed by thread_id. Swap for a
    # persistent checkpointer (e.g. SqliteSaver) if runs must survive a restart.
    return graph.compile(checkpointer=MemorySaver())
