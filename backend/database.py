import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./traceiq.db")
engine_options = {"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, **engine_options)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    repo_url TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    analysis_status TEXT NOT NULL DEFAULT 'queued',
    analysis_error TEXT,
    analysis_updated_at TEXT
);

CREATE TABLE IF NOT EXISTS requirements (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    text TEXT NOT NULL,
    type TEXT DEFAULT 'F',
    status TEXT DEFAULT 'missing',
    confidence REAL DEFAULT 0.0,
    linked_function TEXT,
    linked_file TEXT,
    is_tested INTEGER DEFAULT 0,
    risk_level TEXT DEFAULT 'LOW'
);

CREATE TABLE IF NOT EXISTS commits (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    sha TEXT NOT NULL,
    message TEXT,
    author TEXT,
    commit_date TEXT,
    files_changed INTEGER DEFAULT 0,
    lines_added INTEGER DEFAULT 0,
    lines_deleted INTEGER DEFAULT 0,
    pipeline_status TEXT DEFAULT 'unknown',
    fail_probability REAL,
    actual_ci_status TEXT NOT NULL DEFAULT 'unknown',
    actual_ci_conclusion TEXT,
    actual_ci_run_id INTEGER,
    actual_ci_run_url TEXT,
    actual_ci_workflow_name TEXT,
    actual_ci_started_at TEXT,
    actual_ci_completed_at TEXT,
    actual_ci_duration_s REAL,
    ci_checked_at TEXT
);

CREATE TABLE IF NOT EXISTS workflow_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    commit_id TEXT NOT NULL,
    github_run_id INTEGER NOT NULL,
    workflow_id INTEGER,
    workflow_name TEXT,
    event TEXT,
    branch TEXT,
    head_sha TEXT NOT NULL,
    status TEXT,
    conclusion TEXT,
    html_url TEXT,
    run_attempt INTEGER DEFAULT 1,
    created_at TEXT,
    updated_at TEXT,
    run_started_at TEXT,
    run_completed_at TEXT,
    duration_s REAL,
    UNIQUE(project_id, github_run_id, run_attempt)
);

CREATE TABLE IF NOT EXISTS workflow_jobs (
    id TEXT PRIMARY KEY,
    workflow_run_id TEXT NOT NULL,
    github_job_id INTEGER NOT NULL,
    name TEXT,
    status TEXT,
    conclusion TEXT,
    started_at TEXT,
    completed_at TEXT,
    duration_s REAL,
    html_url TEXT,
    UNIQUE(workflow_run_id, github_job_id)
);

CREATE TABLE IF NOT EXISTS pipeline_stages (
    id TEXT PRIMARY KEY,
    commit_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    stage_name TEXT NOT NULL,
    status TEXT DEFAULT 'unknown',
    duration_s REAL DEFAULT 0.0,
    stage_order INTEGER DEFAULT 0
);
"""


def _ensure_columns(conn, table: str, columns: dict[str, str]):
    existing = {
        row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    }
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {definition}"))


def init_db():
    with engine.begin() as conn:
        for statement in SCHEMA.strip().split(";"):
            statement = statement.strip()
            if statement:
                conn.execute(text(statement))

        # Safe, additive migration for databases created by earlier TraceIQ versions.
        _ensure_columns(conn, "projects", {
            "analysis_status": "TEXT NOT NULL DEFAULT 'queued'",
            "analysis_error": "TEXT",
            "analysis_updated_at": "TEXT",
        })
        _ensure_columns(conn, "commits", {
            "actual_ci_status": "TEXT NOT NULL DEFAULT 'unknown'",
            "actual_ci_conclusion": "TEXT",
            "actual_ci_run_id": "INTEGER",
            "actual_ci_run_url": "TEXT",
            "actual_ci_workflow_name": "TEXT",
            "actual_ci_started_at": "TEXT",
            "actual_ci_completed_at": "TEXT",
            "actual_ci_duration_s": "REAL",
            "ci_checked_at": "TEXT",
        })

        # Existing projects predate analysis lifecycle tracking. Do not leave them
        # permanently polling as if a new background task were running.
        conn.execute(text("""
            UPDATE projects
            SET analysis_status='legacy'
            WHERE analysis_status='queued' AND analysis_updated_at IS NULL
        """))
        # Existing pipeline_status values were model predictions, not CI outcomes.
        # Preserve them as predictions and explicitly mark actual CI as unknown.
        conn.execute(text("""
            UPDATE commits
            SET actual_ci_status='unknown'
            WHERE actual_ci_status IS NULL OR actual_ci_status=''
        """))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
