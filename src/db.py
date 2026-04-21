import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

class RedmineDB:
    def __init__(self):
        db_type = os.getenv("REDMINE_DB_TYPE", "postgresql")
        host = os.getenv("REDMINE_DB_HOST", "localhost")
        port = os.getenv("REDMINE_DB_PORT", "5432")
        name = os.getenv("REDMINE_DB_NAME", "redmine")
        user = os.getenv("REDMINE_DB_USER", "redmine")
        password = os.getenv("REDMINE_DB_PASSWORD", "redmine_password")

        if db_type == "postgresql":
            url = f"postgresql://{user}:{password}@{host}:{port}/{name}"
        elif db_type == "mysql":
            url = f"mysql+mysqlconnector://{user}:{password}@{host}:{port}/{name}"
        else:
            raise ValueError(f"Unsupported DB type: {db_type}")

        self.engine = create_engine(url)
        self.Session = sessionmaker(bind=self.engine)

    def execute_query(self, query: str, params: dict = None):
        with self.Session() as session:
            result = session.execute(text(query), params or {})
            session.commit()
            if result.returns_rows:
                return [dict(row._mapping) for row in result]
            return None

    def create_issue(self, project_id: int, subject: str, description: str, assigned_to_id: int = None, status_id: int = 1, priority_id: int = 1):
        query = """
        INSERT INTO issues (project_id, subject, description, assigned_to_id, status_id, priority_id, tracker_id, author_id, created_on, updated_on)
        VALUES (:project_id, :subject, :description, :assigned_to_id, :status_id, :priority_id, 1, :author_id, NOW(), NOW())
        RETURNING id;
        """
        # Note: tracker_id and author_id might need to be dynamic. 
        # For MVP, using defaults or parameters.
        params = {
            "project_id": project_id,
            "subject": subject,
            "description": description,
            "assigned_to_id": assigned_to_id,
            "status_id": status_id,
            "priority_id": priority_id,
            "author_id": assigned_to_id or 1 # Fallback
        }
        result = self.execute_query(query, params)
        return result[0]['id'] if result else None

    def get_issues(self, assigned_to_id: int = None, status_id: int = None):
        query = "SELECT * FROM issues WHERE 1=1"
        params = {}
        if assigned_to_id:
            query += " AND assigned_to_id = :assigned_to_id"
            params["assigned_to_id"] = assigned_to_id
        if status_id:
            query += " AND status_id = :status_id"
            params["status_id"] = status_id
        
        return self.execute_query(query, params)

    def update_issue_status(self, issue_id: int, status_id: int):
        query = "UPDATE issues SET status_id = :status_id, updated_on = NOW() WHERE id = :issue_id"
        params = {"status_id": status_id, "issue_id": issue_id}
        self.execute_query(query, params)

    def get_unassigned_issues(self):
        query = "SELECT * FROM issues WHERE assigned_to_id IS NULL OR status_id = 1" # Assuming 1 is NEW
        return self.execute_query(query)
