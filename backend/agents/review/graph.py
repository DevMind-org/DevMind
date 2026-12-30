"""Graph construction for the code-review agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.review.nodes import ensure_files, finish, review_code
from backend.agents.state import RunState


def build_graph():
    """Build the review graph."""
    graph = StateGraph(RunState)
    graph.add_node("ensure_files", ensure_files)
    graph.add_node("review_code", review_code)
    graph.add_node("finish", finish)
    graph.add_edge(START, "ensure_files")
    graph.add_edge("ensure_files", "review_code")
    graph.add_edge("review_code", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
