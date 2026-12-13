
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from contextlib import contextmanager

# Store the database inside the CodePilot project.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_DIR = PROJECT_ROOT / "data"
DATABASE_PATH = DATABASE_DIR / "codepilot.db"


# def get_connection():
#     DATABASE_DIR.mkdir(parents=True, exist_ok=True)

#     connection = sqlite3.connect(DATABASE_PATH, timeout=30)
#     connection.row_factory = sqlite3.Row

#     return connection

@contextmanager
def get_connection():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    """Create the task table if it does not already exist."""

    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                task_json TEXT NOT NULL,
                context_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def save_task(task: dict, context: dict):
    """Insert or update a task and its repository context."""

    now = datetime.now(timezone.utc).isoformat()

    task_id = task["task_id"]

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT created_at FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()

        created_at = existing["created_at"] if existing else now

        connection.execute(
            """
            INSERT INTO tasks (
                task_id,
                status,
                task_json,
                context_json,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(task_id) DO UPDATE SET
                status = excluded.status,
                task_json = excluded.task_json,
                context_json = excluded.context_json,
                updated_at = excluded.updated_at
            """,
            (
                task_id,
                task.get("status", "unknown"),
                json.dumps(task),
                json.dumps(context),
                created_at,
                now,
            ),
        )


def get_task(task_id: str) -> dict | None:
    """Retrieve one task."""

    with get_connection() as connection:
        row = connection.execute(
            "SELECT task_json FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()

    if row is None:
        return None

    return json.loads(row["task_json"])


def get_task_context(task_id: str) -> dict | None:
    """Retrieve the repository context associated with a task."""

    with get_connection() as connection:
        row = connection.execute(
            "SELECT context_json FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()

    if row is None:
        return None

    return json.loads(row["context_json"])


def list_tasks(status: str | None = None) -> list[dict]:
    """Return all tasks, optionally filtered by status."""

    with get_connection() as connection:
        if status:
            rows = connection.execute(
                """
                SELECT task_json FROM tasks
                WHERE status = ?
                ORDER BY created_at DESC
                """,
                (status,),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT task_json FROM tasks
                ORDER BY created_at DESC
                """
            ).fetchall()

    return [json.loads(row["task_json"]) for row in rows]


def update_task(task: dict):
    """Update a task while preserving its existing repository context."""

    task_id = task["task_id"]
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        result = connection.execute(
            """
            UPDATE tasks
            SET status = ?, task_json = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (
                task.get("status", "unknown"),
                json.dumps(task),
                now,
                task_id,
            ),
        )

        if result.rowcount == 0:
            raise ValueError(f"Task not found in database: {task_id}")
