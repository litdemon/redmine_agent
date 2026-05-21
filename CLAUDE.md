# Redmine Task Management Agent - Gemini Instructions

This file provides context and instructions for AI interactions within this repository. It defines the project's architecture, tools, and development standards.

## 📖 Project Overview
This project is an AI-powered agent built with **LangGraph** to manage Redmine tasks through natural language. It functions as a state machine that routes user intents, retrieves context via RAG, and executes actions through Model Context Protocol (MCP) or built-in tools.

### Core Tech Stack
- **Framework:** LangGraph (State Machine), LangChain
- **LLMs:** Google Gemini, Anthropic Claude, or Groq (for routing)
- **Database/Tools:** 
  - **MCP:** External tools for Redmine (@chspower1/mcp-for-redmine) and Memory.
  - **RAG:** Qdrant Vector DB for historical context.
  - **DB:** SQLAlchemy (Job storage for scheduling).
- **Extensibility:** YAML-based "Skills" for business logic.

---

## 🏗 Architecture & Logic Flow

The agent operates in `src/agent.py` using a structured workflow:
1.  **Skill Selector (`src/nodes/skill_selector.py`)**: Cheap LLM call — classifies intent and selects relevant skills from `skills/*.yaml`. Routes `check_unassigned` directly to Alert.
2.  **MCP Loader (`src/nodes/mcp_loader.py`)**: Discovers all available tools from `.mcp.json` or `config/mcp.json` (cached per process).
3.  **Tool Selector (`src/nodes/tool_selector.py`)**: Cheap LLM call — filters the full tool list down to the subset relevant to the current intent.
4.  **LLM (`src/nodes/llm.py`)**: Full LLM call — generates tool calls or the final answer using only the selected tools.
5.  **Tool Executor (`src/nodes/tool_executor.py`)**: Executes built-in tools (`src/tools/`) and MCP tools. Loops back to LLM until no more tool calls.
6.  **Alert (`src/nodes/alert.py`)**: Handles `check_unassigned` proactive tasks; terminates without going through LLM.

---

## 🛠 Development Guidelines

### 1. Adding Features
- **Nodes:** New logic steps should be added as nodes in `src/nodes/` and wired into the graph in `src/agent.py`.
- **Tools:** 
  - Built-in tools go in `src/tools/`.
  - External capabilities should be added via MCP in `.mcp.json`.
- **Skills:** Define high-level business rules in `skills/` using the YAML format.

### 2. State Management
- All data must persist in the `AgentState` defined in `src/state.py`.
- Use the `messages` list for conversation history (managed by `add_messages`).

### 3. Database Access
- **Redmine:** Primarily managed via **MCP** (`redmine-mcp`). 
- **Direct DB:** Although `docs/PROJECT_GUIDE.md` mentions `src/db.py` for direct SQL access, the current implementation prioritizes MCP. Use direct DB access (SQLAlchemy) only if specifically requested or for scheduling tasks in `src/scheduler.py`.

---

## 🚀 Key Commands

### Setup & Installation
```bash
pip install -r requirements.txt
cp .env.example .env  # Fill in API keys and Redmine credentials
```

### Running the Agent
- **CLI Mode (Default):** `python3 app.py`
- **Server Mode (FastAPI):** `python3 app.py --mode server`
- **Setup Mode:** `python3 app.py --mode setup` (interactive configuration)

### Testing
- **Run all tests:** `pytest`
- **Integration tests:** `pytest tests/test_integration.py`

---

## 📁 Directory Structure Highlights
- `src/nodes/`: individual logic components of the agent graph.
- `src/tools/`: built-in tool implementations.
- `src/factory/`: factory for instantiating LLM providers.
- `skills/`: logic extension files (YAML).
- `config/`: configuration for system prompts and MCP.
- `docs/`: project guide and product requirements.
