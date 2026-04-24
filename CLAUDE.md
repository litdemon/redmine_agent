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
1.  **Router (`src/nodes/router.py`)**: Classifies user messages into intents (e.g., `create_issue`, `query_issue`).
2.  **RAG (`src/nodes/rag.py`)**: Fetches relevant context from Qdrant.
3.  **Skill Loader (`src/nodes/skill_loader.py`)**: Loads custom rules from `skills/*.yaml`.
4.  **MCP Loader (`src/nodes/mcp_loader.py`)**: Dynamically discovers tools from `.mcp.json`.
5.  **LLM (`src/nodes/llm.py`)**: Generates tool calls or final answers based on filtered tools per intent.
6.  **Tool Executor (`src/nodes/tool_executor.py`)**: Executes both built-in (`src/tools/`) and MCP tools.
7.  **Alert (`src/nodes/alert.py`)**: Specifically handles proactive tasks like checking unassigned issues.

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
- **Core logic tests:** `pytest tests/test_core.py`

---

## 📁 Directory Structure Highlights
- `src/nodes/`: individual logic components of the agent graph.
- `src/tools/`: built-in tool implementations.
- `src/factory/`: factory for instantiating LLM providers.
- `skills/`: logic extension files (YAML).
- `config/`: configuration for system prompts and MCP.
- `docs/`: project guide and product requirements.
