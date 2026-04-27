import os


def get_db_path() -> str:
    return os.getenv("CHECKPOINT_DB_PATH", "checkpoints.db")
