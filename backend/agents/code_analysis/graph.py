"""Graph construction for the code-analysis agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.code_analysis.nodes import analyze, finish, load_files, parse_result
from backend.agents.state import RunState


def build_graph():
    """Build the code-analysis graph."""
    graph = StateGraph(RunState)
    graph.add_node("load_files", load_files)
    graph.add_node("analyze", analyze)
    graph.add_node("parse_result", parse_result)
    graph.add_node("finish", finish)
    graph.add_edge(START, "load_files")
    graph.add_edge("load_files", "analyze")
    graph.add_edge("analyze", "parse_result")
    graph.add_edge("parse_result", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
