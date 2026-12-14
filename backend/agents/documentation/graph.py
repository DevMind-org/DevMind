"""Graph construction for the documentation agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.documentation.nodes import document_code, finish, prepare_context
from backend.agents.state import RunState


def build_graph():
    """Build the documentation graph."""
    graph = StateGraph(RunState)
    graph.add_node("prepare_context", prepare_context)
    graph.add_node("document", document_code)
    graph.add_node("finish", finish)
    graph.add_edge(START, "prepare_context")
    graph.add_edge("prepare_context", "document")
    graph.add_edge("document", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
