from src.state import AgentState

def router_node(state: AgentState):
    """
    Analyzes user input to classify intent.
    In a real scenario, this could be another LLM call or heuristic logic.
    For MVP, we'll let the main LLM handle intent if not specified.
    """
    last_message = state['messages'][-1].content.lower()
    
    intent = "unknown"
    if any(k in last_message for k in ["생성", "만들어", "create", "new issue"]):
        intent = "create_issue"
    elif any(k in last_message for k in ["조회", "검색", "찾아", "list", "query"]):
        intent = "query_issue"
    elif any(k in last_message for k in ["상태", "변경", "update", "status"]):
        intent = "update_issue"
    elif any(k in last_message for k in ["미할당", "누락", "unassigned", "check"]):
        intent = "check_unassigned"
        
    return {"intent": intent}
