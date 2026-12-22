from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db

router = APIRouter(prefix="/api/commits", tags=["commits"])


@router.get("/{project_id}")
def list_commits(project_id: str, db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT id, sha, message, author, commit_date,
               files_changed, lines_added, lines_deleted,
               pipeline_status, fail_probability,
               actual_ci_status, actual_ci_conclusion, actual_ci_run_id,
               actual_ci_run_url, actual_ci_workflow_name,
               actual_ci_started_at, actual_ci_completed_at,
               actual_ci_duration_s
        FROM commits WHERE project_id=:pid ORDER BY commit_date DESC
    """), {"pid": project_id}).fetchall()

    return [{
        "id": row[0], "sha": row[1], "message": row[2], "author": row[3],
        "date": row[4], "files_changed": row[5], "lines_added": row[6],
        "lines_deleted": row[7], "predicted_pipeline_status": row[8],
        "predicted_fail_probability": row[9],
        "actual_ci_status": row[10], "actual_ci_conclusion": row[11],
        "actual_ci_run_id": row[12], "actual_ci_run_url": row[13],
        "actual_ci_workflow_name": row[14], "actual_ci_started_at": row[15],
        "actual_ci_completed_at": row[16], "actual_ci_duration_s": row[17],
    } for row in rows]


@router.get("/{project_id}/stats")
def commit_stats(project_id: str, db: Session = Depends(get_db)):
    total = db.execute(text(
        "SELECT COUNT(*) FROM commits WHERE project_id=:pid"
    ), {"pid": project_id}).scalar() or 0
    by_author = db.execute(text("""
        SELECT author, COUNT(*) AS cnt FROM commits
        WHERE project_id=:pid GROUP BY author ORDER BY cnt DESC LIMIT 10
    """), {"pid": project_id}).fetchall()
    by_day = db.execute(text("""
        SELECT substr(commit_date, 1, 10) AS day, COUNT(*) AS cnt
        FROM commits WHERE project_id=:pid GROUP BY day ORDER BY day DESC LIMIT 30
    """), {"pid": project_id}).fetchall()
    return {
        "total": total,
        "by_author": [{"author": row[0], "count": row[1]} for row in by_author],
        "by_day": [{"date": row[0], "count": row[1]} for row in by_day],
    }
