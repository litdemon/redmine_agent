# Redmine Task Management Agent

A LangGraph-based AI agent that manages Redmine tasks using natural language.

## Features
- **Natural Language Interaction:** Manage Redmine issues via CLI.
- **Dynamic Skills:** Extend agent logic using YAML-based skills in `skills/`.
- **MCP Integration:** Dynamically load tools via Model Context Protocol.
- **RAG Capability:** Context-aware responses using Qdrant Vector DB.
- **Direct DB Access:** High-performance CRUD operations for Redmine (PostgreSQL/MySQL).

## Requirements
- Python 3.10+
- Node.js 18+ (MCP 서버 실행용)

## Setup
1. **Clone the repository.**
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure Environment:**
   - Copy `.env.example` to `.env`.
   - Fill in your `GEMINI_API_KEY` (or `ANTHROPIC_API_KEY`) and Redmine credentials.
4. **Run Qdrant (Optional for RAG):**
   ```bash
   docker-compose up -d
   ```
5. **Start the Agent:**
   ```bash
   # CLI mode (default)
   python3 app.py

   # Server mode
   python3 app.py --mode server

   # Setup guide
   python3 app.py --mode setup
   ```

## Project Structure
- `src/`: Core logic (Agent, Nodes, Tools, DB).
- `skills/`: YAML-based skill definitions.
- `config/`: Configuration files (MCP, etc.).
- `docs/`: Documentation and PRD.
- `tests/`: Unit and integration tests.

## Adding Skills
Create a YAML file in `skills/`:
```yaml
name: "Bug Priority Rule"
description: "Always set priority to Critical for bug tickets."
actions: "IF issue_type == 'bug' THEN priority = 'Critical'"
```
