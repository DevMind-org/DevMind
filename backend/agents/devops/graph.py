"""Graph construction for the DevOps agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.devops.nodes import (
    assess_devops,
    finish,
    prepare_context,
    propose_github_action,
)
from backend.agents.state import RunState


def build_graph():
    """Build the DevOps graph."""
    graph = StateGraph(RunState)
    graph.add_node("prepare_context", prepare_context)
    graph.add_node("assess", assess_devops)
    graph.add_node("propose_github_action", propose_github_action)
    graph.add_node("finish", finish)
    graph.add_edge(START, "prepare_context")
    graph.add_edge("prepare_context", "assess")
    graph.add_edge("assess", "propose_github_action")
    graph.add_edge("propose_github_action", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
