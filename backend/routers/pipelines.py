from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db

router = APIRouter(prefix="/api/pipelines", tags=["pipelines"])


@router.get("/{project_id}")
def list_pipelines(project_id: str, db: Session = Depends(get_db)):
    commits = db.execute(text("""
        SELECT id, sha, message, author, commit_date,
               pipeline_status, fail_probability, actual_ci_status
        FROM commits WHERE project_id=:pid ORDER BY commit_date DESC
    """), {"pid": project_id}).fetchall()

    results = []
    for commit in commits:
        runs = db.execute(text("""
            SELECT id, github_run_id, workflow_name, event, branch, head_sha,
                   status, conclusion, html_url, run_attempt, created_at,
                   run_started_at, run_completed_at, duration_s
            FROM workflow_runs WHERE commit_id=:cid
            ORDER BY run_attempt DESC, created_at DESC
        """), {"cid": commit[0]}).fetchall()
        run_results = []
        for run in runs:
            jobs = db.execute(text("""
                SELECT github_job_id, name, status, conclusion, started_at,
                       completed_at, duration_s, html_url
                FROM workflow_jobs WHERE workflow_run_id=:rid ORDER BY name
            """), {"rid": run[0]}).fetchall()
            run_results.append({
                "id": run[0], "github_run_id": run[1], "workflow_name": run[2],
                "event": run[3], "branch": run[4], "head_sha": run[5],
                "status": run[6], "conclusion": run[7], "url": run[8],
                "attempt": run[9], "created_at": run[10], "started_at": run[11],
                "completed_at": run[12], "duration_s": run[13],
                "jobs": [{
                    "id": job[0], "name": job[1], "status": job[2],
                    "conclusion": job[3], "started_at": job[4],
                    "completed_at": job[5], "duration_s": job[6], "url": job[7],
                } for job in jobs],
            })
        results.append({
            "id": commit[0], "sha": commit[1], "message": commit[2],
            "author": commit[3], "date": commit[4],
            "predicted_status": commit[5],
            "predicted_fail_probability": commit[6],
            "actual_ci_status": commit[7],
            "workflow_runs": run_results,
        })
    return results


@router.get("/{project_id}/stats")
def pipeline_stats(project_id: str, db: Session = Depends(get_db)):
    totals = db.execute(text("""
        SELECT COUNT(*) FROM workflow_runs WHERE project_id=:pid
    """), {"pid": project_id}).scalar() or 0
    by_conclusion = db.execute(text("""
        SELECT COALESCE(conclusion, status, 'unknown'), COUNT(*)
        FROM workflow_runs WHERE project_id=:pid
        GROUP BY COALESCE(conclusion, status, 'unknown')
    """), {"pid": project_id}).fetchall()
    jobs_failed = db.execute(text("""
        SELECT name, COUNT(*) FROM workflow_jobs
        WHERE workflow_run_id IN (SELECT id FROM workflow_runs WHERE project_id=:pid)
          AND conclusion='failure'
        GROUP BY name ORDER BY COUNT(*) DESC
    """), {"pid": project_id}).fetchall()
    known_completed = db.execute(text("""
        SELECT COUNT(*) FROM workflow_runs
        WHERE project_id=:pid AND status='completed' AND conclusion IS NOT NULL
    """), {"pid": project_id}).scalar() or 0
    succeeded = db.execute(text("""
        SELECT COUNT(*) FROM workflow_runs
        WHERE project_id=:pid AND status='completed' AND conclusion='success'
    """), {"pid": project_id}).scalar() or 0
    return {
        "total": totals,
        "by_conclusion": [{"conclusion": row[0], "count": row[1]} for row in by_conclusion],
        "completed": known_completed,
        "succeeded": succeeded,
        "success_rate": round(succeeded / known_completed * 100, 1) if known_completed else None,
        "failed_jobs": [{"job": row[0], "count": row[1]} for row in jobs_failed],
    }
