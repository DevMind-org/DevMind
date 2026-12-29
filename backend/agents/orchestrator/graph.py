"""Full-pipeline orchestrator graph."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from backend.agents.orchestrator.nodes import (
    _route,
    assess_quality,
    build_report,
    error_report,
    route_after_tests,
    run_code_analysis,
    run_debug,
    run_devops,
    run_documentation,
    run_ingest,
    run_review,
    run_test_generation,
)
from backend.agents.state import RunState

_CHECKPOINTER = MemorySaver()


def build_graph(*, checkpointer=None):
    """Build the orchestrator graph, optionally with checkpoint-based resumption."""
    graph = StateGraph(RunState)
    graph.add_node("ingest_repo", run_ingest)
    graph.add_node("code_analysis", run_code_analysis)
    graph.add_node("review_agent", run_review)
    graph.add_node("test_generation", run_test_generation)
    graph.add_node("debug_agent", run_debug)
    graph.add_node("quality_assessment", assess_quality)
    graph.add_node("devops_agent", run_devops)
    graph.add_node("documentation_agent", run_documentation)
    graph.add_node("report", build_report)
    graph.add_node("error_report", error_report)

    graph.add_edge(START, "ingest_repo")
    graph.add_conditional_edges(
        "ingest_repo",
        _route("code_analysis"),
        {"code_analysis": "code_analysis", "error_report": "error_report"},
    )
    graph.add_conditional_edges(
        "code_analysis",
        _route("review_agent"),
        {"review_agent": "review_agent", "error_report": "error_report"},
    )
    graph.add_conditional_edges(
        "review_agent",
        _route("test_generation"),
        {"test_generation": "test_generation", "error_report": "error_report"},
    )
    graph.add_conditional_edges(
        "test_generation",
        route_after_tests,
        {
            "debug_agent": "debug_agent",
            "quality_assessment": "quality_assessment",
            "error_report": "error_report",
        },
    )
    graph.add_conditional_edges(
        "debug_agent",
        _route("quality_assessment"),
        {"quality_assessment": "quality_assessment", "error_report": "error_report"},
    )
    graph.add_conditional_edges(
        "quality_assessment",
        _route("devops_agent"),
        {"devops_agent": "devops_agent", "error_report": "error_report"},
    )
    graph.add_conditional_edges(
        "devops_agent",
        _route("documentation_agent"),
        {"documentation_agent": "documentation_agent", "error_report": "error_report"},
    )
    graph.add_conditional_edges(
        "documentation_agent",
        _route("report"),
        {"report": "report", "error_report": "error_report"},
    )
    graph.add_edge("report", END)
    graph.add_edge("error_report", END)
    return graph.compile(checkpointer=checkpointer)


def build_resumable_graph():
    """Return a graph whose checkpoints allow resuming a run after approval."""
    return build_graph(checkpointer=_CHECKPOINTER)


def build_target_graph(target: str):
    """Ingest the project, run only the chosen agent and record its result."""
    nodes = {
        "code_analysis": run_code_analysis,
        "review": run_review,
        "test_generation": run_test_generation,
        "debug": run_debug,
        "quality": assess_quality,
        "devops": run_devops,
        "documentation": run_documentation,
    }
    if target not in nodes:
        raise ValueError(f"Unknown target agent: {target}")
    node = target + "_target"
    graph = StateGraph(RunState)
    graph.add_node("ingest_repo", run_ingest)
    graph.add_node(node, nodes[target])
    graph.add_node("report", build_report)
    graph.add_node("error_report", error_report)
    graph.add_edge(START, "ingest_repo")
    graph.add_conditional_edges(
        "ingest_repo", _route(node), {node: node, "error_report": "error_report"}
    )
    graph.add_conditional_edges(
        node, _route("report"), {"report": "report", "error_report": "error_report"}
    )
    graph.add_edge("report", END)
    graph.add_edge("error_report", END)
    return graph.compile(checkpointer=_CHECKPOINTER)


def build_target_resumable_graph(target: str):
    """Targeted graph with checkpointing (approval pause/resume safe)."""
    return build_target_graph(target)
