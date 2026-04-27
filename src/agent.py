from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.nodes.router import router_node
from src.nodes.llm import llm_node
from src.nodes.tool_executor import tool_executor_node

from src.nodes.rag import rag_node
from src.nodes.skill_loader import skill_loader_node
from src.nodes.mcp_loader import mcp_loader_node

from src.nodes.alert import alert_node

def create_agent(checkpointer=None):
    workflow = StateGraph(AgentState)

    # Define Nodes
    workflow.add_node("router", router_node)
    workflow.add_node("rag", rag_node)
    workflow.add_node("skill_loader", skill_loader_node)
    workflow.add_node("mcp_loader", mcp_loader_node)
    workflow.add_node("llm", llm_node)
    workflow.add_node("tool_executor", tool_executor_node)
    workflow.add_node("alert", alert_node)

    # Define Edges
    workflow.set_entry_point("router")
    
    def route_after_router(state: AgentState):
        if state.get("intent") == "check_unassigned":
            return "alert"
        return "rag"

    workflow.add_conditional_edges(
        "router",
        route_after_router,
        {
            "alert": "alert",
            "rag": "rag"
        }
    )
    
    workflow.add_edge("rag", "skill_loader")
    workflow.add_edge("skill_loader", "mcp_loader")
    workflow.add_edge("mcp_loader", "llm")
    workflow.add_edge("alert", END) # Alert node can terminate or return
    
    # Conditional edge from LLM
    def should_continue(state: AgentState):
        if state.get("tool_calls"):
            return "tool_executor"
        return END

    workflow.add_conditional_edges(
        "llm",
        should_continue,
        {
            "tool_executor": "tool_executor",
            END: END
        }
    )

    workflow.add_edge("tool_executor", "llm") # Return to LLM after tool execution

    return workflow.compile(checkpointer=checkpointer)
