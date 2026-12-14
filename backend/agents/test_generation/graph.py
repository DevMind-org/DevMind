"""Graph construction for the test-generation agent."""

from langgraph.graph import END, START, StateGraph

from backend.agents.state import RunState
from backend.agents.test_generation.nodes import (
    collect_results,
    generate_tests,
    run_tests,
    select_targets,
    write_tests,
)


def build_graph():
    """Build the test-generation graph."""
    graph = StateGraph(RunState)
    graph.add_node("select_targets", select_targets)
    graph.add_node("generate_tests", generate_tests)
    graph.add_node("write_tests", write_tests)
    graph.add_node("run_tests", run_tests)
    graph.add_node("collect_results", collect_results)
    graph.add_edge(START, "select_targets")
    graph.add_edge("select_targets", "generate_tests")
    graph.add_edge("generate_tests", "write_tests")
    graph.add_edge("write_tests", "run_tests")
    graph.add_edge("run_tests", "collect_results")
    graph.add_edge("collect_results", END)
    return graph.compile()
