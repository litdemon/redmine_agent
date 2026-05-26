from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.nodes.skill_selector import skill_selector_node
from src.nodes.mcp_loader import mcp_loader_node
from src.nodes.rag import rag_node
from src.nodes.tool_selector import tool_selector_node
from src.nodes.llm import llm_node
from src.nodes.approval_gate import approval_gate_node
from src.nodes.tool_executor import tool_executor_node


def create_agent(checkpointer=None, domain=None):
    workflow = StateGraph(AgentState)

    workflow.add_node("skill_selector", skill_selector_node)
    workflow.add_node("mcp_loader", mcp_loader_node)
    workflow.add_node("rag", rag_node)
    workflow.add_node("tool_selector", tool_selector_node)
    workflow.add_node("llm", llm_node)
    workflow.add_node("approval_gate", approval_gate_node)
    workflow.add_node("tool_executor", tool_executor_node)

    short_circuit: dict = {}
    if domain is not None:
        for name, fn in domain.extra_nodes().items():
            workflow.add_node(name, fn)
            workflow.add_edge(name, END)
        short_circuit = domain.short_circuit_intents()
        from src.nodes.router import register_intents, register_keyword_rules
        register_intents(domain.intent_descriptions())
        if hasattr(domain, "keyword_rules"):
            register_keyword_rules(domain.keyword_rules())

    workflow.set_entry_point("skill_selector")

    def route_after_skill_selector(state: AgentState):
        intent = state.get("intent")
        if intent in short_circuit:
            return short_circuit[intent]
        return "mcp_loader"

    routing_map = {"mcp_loader": "mcp_loader"}
    routing_map.update({node: node for node in short_circuit.values()})

    workflow.add_conditional_edges(
        "skill_selector",
        route_after_skill_selector,
        routing_map,
    )

    workflow.add_edge("mcp_loader", "rag")
    workflow.add_edge("rag", "tool_selector")
    workflow.add_edge("tool_selector", "llm")

    def should_continue(state: AgentState):
        if state.get("tool_calls"):
            return "approval_gate"
        return END

    def route_after_approval(state: AgentState):
        if state.get("tool_calls"):
            return "tool_executor"
        return END

    workflow.add_conditional_edges(
        "llm",
        should_continue,
        {"approval_gate": "approval_gate", END: END},
    )

    workflow.add_conditional_edges(
        "approval_gate",
        route_after_approval,
        {"tool_executor": "tool_executor", END: END},
    )

    workflow.add_edge("tool_executor", "llm")

    return workflow.compile(checkpointer=checkpointer)
