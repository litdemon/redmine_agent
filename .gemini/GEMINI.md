# Gemini CLI Mandates - Redmine Task Management Agent

This file contains project-specific instructions and references.

## 📖 Project Documentation
For a comprehensive understanding of the project architecture, features, and structure, always refer to:
- [Project Overview & Guide](../docs/PROJECT_GUIDE.md)
- [Product Requirements Document (PRD)](../docs/langgraph_agent_prd.docx.md)

## 🛠 Development Guidelines
- **LangGraph State**: Always ensure the `AgentState` is correctly updated across nodes in `src/nodes/`.
- **Database Access**: Prefer direct SQL/ORM operations in `src/db.py` for Redmine data. Do not use Redmine REST API unless explicitly requested.
- **Skills**: When adding business rules, create a new YAML in `skills/` instead of hardcoding logic into nodes.
- **Security**: Never commit `.env` files or expose DB credentials.

## 🧪 Testing
- Existing tests are located in `tests/`.
- Always verify changes by running the CLI via `python3 src/main.py` or executing unit tests.
