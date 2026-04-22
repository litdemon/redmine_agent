import sys
from langchain_core.messages import HumanMessage
from src.agent import agent

def human_input(user_input=None):
    print("Redmine Task Management Agent (CLI)")
    print("Type 'exit' to quit.")
    
    # Initialize state
    state = {
        "messages": [],
        "user_id": "1", # Default for testing
        "intent": "",
        "tool_calls": [],
        "tool_results": [],
        "rag_context": "",
        "active_skills": [],
        "error": None,
        "final_answer": None
    }

    while True:
        if user_input is None:
            user_input = input("\nUser: ")
        if user_input.lower() in ["exit", "quit"]:
            break
        
        # Add user message to state
        state["messages"].append(HumanMessage(content=user_input))
        
        # Run agent
        result = agent.invoke(state)
        
        # Update state with result
        state = result
        
        if state.get("final_answer"):
            print(f"\nAgent: {state['final_answer']}")
        elif state.get("error"):
            print(f"\nError: {state['error']}")
