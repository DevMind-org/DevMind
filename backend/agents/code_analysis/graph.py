"""Graph construction for the code-analysis agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.code_analysis.nodes import analyze, finish, ingest_repo, parse_result
from backend.agents.state import RunState


def build_graph():
    """Build the code-analysis graph."""
    graph = StateGraph(RunState)
    graph.add_node("ingest_repo", ingest_repo)
    graph.add_node("analyze", analyze)
    graph.add_node("parse_result", parse_result)
    graph.add_node("finish", finish)
    graph.add_edge(START, "ingest_repo")
    graph.add_edge("ingest_repo", "analyze")
    graph.add_edge("analyze", "parse_result")
    graph.add_edge("parse_result", "finish")
    graph.add_edge("finish", END)
    return graph.compile()


def build_analysis_graph():
    """Build only the analysis steps, for reuse after repository ingestion."""
    graph = StateGraph(RunState)
    graph.add_node("analyze", analyze)
    graph.add_node("parse_result", parse_result)
    graph.add_node("finish", finish)
    graph.add_edge(START, "analyze")
    graph.add_edge("analyze", "parse_result")
    graph.add_edge("parse_result", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
