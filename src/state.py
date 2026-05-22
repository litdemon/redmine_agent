from typing import Annotated, Any, Dict, List, Optional, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    # Overall conversation history
    messages: Annotated[List[BaseMessage], add_messages]
    # Current user ID (Redmine user_id)
    user_id: str
    # Identified user intent
    intent: str
    # List of tools to call
    tool_calls: List[Dict[str, Any]]
    # Results from tool execution
    tool_results: List[Any]
    # Context retrieved from Qdrant
    rag_context: str
    # List of currently loaded skills
    active_skills: List[str]
    # MCP tool schemas loaded from .mcp.json (includes server routing info)
    mcp_tools: List[Dict[str, Any]]
    # tool_name → server_name mapping (populated by mcp_loader)
    tool_registry: Dict[str, str]
    # tool_name → {description, input_schema} (populated by mcp_loader)
    tool_definitions: Dict[str, Any]
    # alias mapping for conflict resolution (populated by mcp_loader)
    tool_mapping: Dict[str, str]
    # Tool names selected by tool_selector (cheap LLM pre-selection)
    selected_tool_names: List[str]
    # Tools forbidden by active skill policies (populated by skill_selector)
    forbidden_tools: List[str]
    # Error message if any
    error: Optional[str]
    # Final answer to be returned to the user
    final_answer: Optional[str]
