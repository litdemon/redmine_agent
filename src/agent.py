from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.nodes.skill_selector import skill_selector_node
from src.nodes.mcp_loader import mcp_loader_node
from src.nodes.tool_selector import tool_selector_node
from src.nodes.llm import llm_node
from src.nodes.tool_executor import tool_executor_node
from src.nodes.alert import alert_node


def create_agent(checkpointer=None):
    workflow = StateGraph(AgentState)

    workflow.add_node("skill_selector", skill_selector_node)
    workflow.add_node("mcp_loader", mcp_loader_node)
    workflow.add_node("tool_selector", tool_selector_node)
    workflow.add_node("llm", llm_node)
    workflow.add_node("tool_executor", tool_executor_node)
    workflow.add_node("alert", alert_node)

    workflow.set_entry_point("skill_selector")

    def route_after_skill_selector(state: AgentState):
        if state.get("intent") == "check_unassigned":
            return "alert"
        return "mcp_loader"

    workflow.add_conditional_edges(
        "skill_selector",
        route_after_skill_selector,
        {"alert": "alert", "mcp_loader": "mcp_loader"},
    )

    workflow.add_edge("mcp_loader", "tool_selector")
    workflow.add_edge("tool_selector", "llm")
    workflow.add_edge("alert", END)

    def should_continue(state: AgentState):
        if state.get("tool_calls"):
            return "tool_executor"
        return END

    workflow.add_conditional_edges(
        "llm",
        should_continue,
        {"tool_executor": "tool_executor", END: END},
    )

    workflow.add_edge("tool_executor", "llm")

    return workflow.compile(checkpointer=checkpointer)
