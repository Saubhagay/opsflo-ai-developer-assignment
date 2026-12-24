import sqlite3
from contextlib import closing
from pathlib import Path

from models import MaintenanceRecord

DEFAULT_DB = Path(__file__).parent / "maintenance.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS maintenance_complaints (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint     TEXT NOT NULL,
    category      TEXT NOT NULL CHECK (category IN ('Electrical', 'Mechanical', 'Sensor', 'Unknown')),
    priority      TEXT NOT NULL CHECK (priority IN ('Low', 'Medium', 'High')),
    reason        TEXT NOT NULL,
    classified_by TEXT NOT NULL CHECK (classified_by IN ('llm', 'rules')),
    created_at    TEXT NOT NULL
)
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def save(record: MaintenanceRecord, db_path: Path = DEFAULT_DB) -> MaintenanceRecord:
    # closing() closes the connection; "with conn" only handles commit/rollback
    with closing(_connect(db_path)) as conn, conn:
        cursor = conn.execute(
            """INSERT INTO maintenance_complaints
               (complaint, category, priority, reason, classified_by, created_at)
               VALUES (:complaint, :category, :priority, :reason, :classified_by, :created_at)""",
            record.model_dump(exclude={"id"}),
        )
        return record.model_copy(update={"id": cursor.lastrowid})


def fetch(priority: str | None = None, db_path: Path = DEFAULT_DB) -> list[MaintenanceRecord]:
    query, params = "SELECT * FROM maintenance_complaints", ()
    if priority:
        query, params = query + " WHERE priority = ?", (priority,)
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(query + " ORDER BY id", params).fetchall()
    return [MaintenanceRecord(**dict(row)) for row in rows]
