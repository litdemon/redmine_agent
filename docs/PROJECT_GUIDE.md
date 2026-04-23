# Project Overview: Redmine Task Management Agent

This project is an AI-powered agent designed to manage Redmine tasks through natural language, built using **LangGraph**. It bridges the gap between manual UI operations and automated task management.

## 🏗 Architecture
The agent is implemented as a state machine using `LangGraph`.

### Core Flow
1. **Router (`router_node`)**: Classifies user intent and identifies the required path.
2. **RAG (`rag_node`)**: Retrieves relevant context from Qdrant Vector DB (past issues, docs).
3. **Skill Loader (`skill_loader_node`)**: Loads custom business logic from `skills/*.yaml`.
4. **MCP Loader (`mcp_loader_node`)**: Dynamically loads external tools via `config/mcp_config.yaml`.
5. **LLM (`llm_node`)**: Processed by the configured LLM (Google Gemini or Anthropic Claude) to generate tool calls or final answers.
6. **Tool Executor (`tool_executor_node`)**: Executes DB operations or other tools.
7. **Alert (`alert_node`)**: Specifically handles unassigned or overdue issue detection.

## 🛠 Key Components

### 1. LangGraph State Machine
Defined in `src/agent.py`, managing the `AgentState` which tracks conversation history, intent, tools, and context.

### 2. Redmine Integration
Located in `src/db.py` and `src/tools/redmine_tools.py`. It uses direct database access (PostgreSQL/MySQL) for high-performance CRUD operations instead of the REST API.

### 3. Skills System
Extend the agent's behavior without changing code by adding YAML files to the `skills/` directory. These define triggers and actions (e.g., "All bug tickets must be Critical").

### 4. MCP (Model Context Protocol)
Supports dynamic tool expansion. Configuration is managed in `config/mcp_config.yaml`.

### 5. RAG (Retrieval-Augmented Generation)
Uses **Qdrant** to store and retrieve knowledge, helping the agent provide smarter responses based on historical data.

## 🚀 Getting Started
- **Entry Point**: `app.py` (CLI / Server / Setup modes)
- **Configuration**: `.env` for API keys and DB credentials.
- **Dependencies**: `requirements.txt` includes LangGraph, LangChain, Qdrant, SQLAlchemy.

```bash
python3 app.py              # CLI mode (default)
python3 app.py --mode server  # Server mode
python3 app.py --mode setup   # Setup guide
```

## 📁 Directory Structure
- `src/nodes/`: individual logic steps of the LangGraph.
- `src/tools/`: implementation of specific actions (Redmine DB access, etc.).
- `skills/`: YAML logic extensions.
- `config/`: System and MCP configurations.
- `docs/`: PRD and detailed documentation.
