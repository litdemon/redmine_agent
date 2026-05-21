import sys
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from src.agent import create_agent
from src.domains.redmine import RedmineDomainAdapter

def human_input(user_input=None):
    print("Redmine Task Management Agent (CLI)")
    print("Type 'exit' to quit.")

    agent = create_agent(MemorySaver(), domain=RedmineDomainAdapter())

    state = {
        "messages": [],
        "user_id": "1",
        "intent": "",
        "tool_calls": [],
        "tool_results": [],
        "rag_context": "",
        "active_skills": [],
        "mcp_tools": [],
        "selected_tool_names": [],
        "error": None,
        "final_answer": None
    }

    while True:
        if user_input is None:
            user_input = input("\nUser: ")
        if user_input.lower() in ["exit", "quit"]:
            break

        state["messages"].append(HumanMessage(content=user_input))

        result = agent.invoke(
            state,
            config={"configurable": {"thread_id": "cli-session"}},
        )

        state = result

        if state.get("final_answer"):
            print(f"\nAgent: {state['final_answer']}")
        elif state.get("error"):
            print(f"\nError: {state['error']}")
