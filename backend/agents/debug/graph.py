"""Graph construction for the debug agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.debug.nodes import (
    finish,
    prepare_context,
    propose_fixes,
    route_after_propose,
    route_after_verify,
    verify_fixes,
)
from backend.agents.state import RunState


def build_graph():
    """Build the debug graph with a bounded retry loop."""
    graph = StateGraph(RunState)
    graph.add_node("prepare_context", prepare_context)
    graph.add_node("propose_fixes", propose_fixes)
    graph.add_node("verify_fixes", verify_fixes)
    graph.add_node("finish", finish)
    graph.add_edge(START, "prepare_context")
    graph.add_edge("prepare_context", "propose_fixes")
    graph.add_conditional_edges(
        "propose_fixes",
        route_after_propose,
        {"verify_fixes": "verify_fixes", "finish": "finish"},
    )
    graph.add_conditional_edges(
        "verify_fixes",
        route_after_verify,
        {"propose_fixes": "propose_fixes", "finish": "finish"},
    )
    graph.add_edge("finish", END)
    return graph.compile()
