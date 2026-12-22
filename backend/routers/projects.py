import os
import shutil
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, UploadFile, File, Form, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text

from database import get_db

router = APIRouter(prefix="/api/projects", tags=["projects"])
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _now():
    return datetime.now(timezone.utc).isoformat()


@router.post("/")
async def create_project(
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    repo_url: str = Form(...),
    pdf: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not pdf.filename or not pdf.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Upload a PDF requirements document.")
    project_id = str(uuid.uuid4())
    pdf_path = os.path.join(UPLOAD_DIR, f"{project_id}.pdf")
    try:
        with open(pdf_path, "wb") as output:
            shutil.copyfileobj(pdf.file, output)
        db.execute(text("""
            INSERT INTO projects (id, name, repo_url, analysis_status, analysis_updated_at)
            VALUES (:id, :name, :url, 'queued', :updated)
        """), {"id": project_id, "name": name, "url": repo_url, "updated": _now()})
        db.commit()
    except Exception:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        db.rollback()
        raise
    background_tasks.add_task(_run_analysis, project_id, repo_url, pdf_path)
    return {"project_id": project_id, "name": name, "status": "queued"}


def _run_analysis(project_id: str, repo_url: str, pdf_path: str):
    from database import SessionLocal
    from services.analyzer import run_analysis

    db = SessionLocal()
    try:
        db.execute(text("""
            UPDATE projects SET analysis_status='processing',
                analysis_error=NULL, analysis_updated_at=:updated WHERE id=:id
        """), {"updated": _now(), "id": project_id})
        db.commit()
        run_analysis(db, project_id, repo_url, pdf_path)
        db.execute(text("""
            UPDATE projects SET analysis_status='completed',
                analysis_error=NULL, analysis_updated_at=:updated WHERE id=:id
        """), {"updated": _now(), "id": project_id})
        db.commit()
    except Exception as exc:
        db.rollback()
        message = f"{type(exc).__name__}: {exc}"[:1000]
        db.execute(text("""
            UPDATE projects SET analysis_status='failed',
                analysis_error=:error, analysis_updated_at=:updated WHERE id=:id
        """), {"error": message, "updated": _now(), "id": project_id})
        db.commit()
    finally:
        db.close()


@router.post("/{project_id}/analyze")
async def reanalyze_project(
    project_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    row = db.execute(text(
        "SELECT repo_url FROM projects WHERE id=:id"
    ), {"id": project_id}).fetchone()
    if not row:
        raise HTTPException(404, "Project not found")

    pdf_path = os.path.join(UPLOAD_DIR, f"{project_id}.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(400, "Original PDF not found — cannot re-analyze")

    db.execute(text("""
        UPDATE projects SET analysis_status='queued',
            analysis_error=NULL, analysis_updated_at=:updated WHERE id=:id
    """), {"updated": _now(), "id": project_id})
    db.commit()
    background_tasks.add_task(_run_analysis, project_id, row[0], pdf_path)
    return {"status": "queued", "project_id": project_id}


@router.get("/")
def list_projects(db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT id, name, repo_url, created_at, analysis_status,
               analysis_error, analysis_updated_at
        FROM projects ORDER BY created_at DESC
    """)).fetchall()
    return [{
        "id": row[0], "name": row[1], "repo_url": row[2], "created_at": row[3],
        "analysis_status": row[4], "analysis_error": row[5],
        "analysis_updated_at": row[6],
    } for row in rows]


@router.get("/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db)):
    row = db.execute(text("""
        SELECT id, name, repo_url, created_at, analysis_status,
               analysis_error, analysis_updated_at
        FROM projects WHERE id=:id
    """), {"id": project_id}).fetchone()
    if not row:
        raise HTTPException(404, "Project not found")
    return {
        "id": row[0], "name": row[1], "repo_url": row[2], "created_at": row[3],
        "analysis_status": row[4], "analysis_error": row[5],
        "analysis_updated_at": row[6],
    }


@router.get("/{project_id}/summary")
def get_summary(project_id: str, db: Session = Depends(get_db)):
    project = db.execute(text(
        "SELECT analysis_status, analysis_error FROM projects WHERE id=:pid"
    ), {"pid": project_id}).fetchone()
    if not project:
        raise HTTPException(404, "Project not found")

    total_reqs = db.execute(text(
        "SELECT COUNT(*) FROM requirements WHERE project_id=:pid"
    ), {"pid": project_id}).scalar() or 0
    implemented = db.execute(text(
        "SELECT COUNT(*) FROM requirements WHERE project_id=:pid AND status='implemented'"
    ), {"pid": project_id}).scalar() or 0
    total_commits = db.execute(text(
        "SELECT COUNT(*) FROM commits WHERE project_id=:pid"
    ), {"pid": project_id}).scalar() or 0
    known_ci = db.execute(text("""
        SELECT COUNT(*) FROM commits
        WHERE project_id=:pid AND actual_ci_status IN ('success','failure','cancelled','timed_out','action_required','neutral','stale','skipped')
    """), {"pid": project_id}).scalar() or 0
    successful_ci = db.execute(text("""
        SELECT COUNT(*) FROM commits
        WHERE project_id=:pid AND actual_ci_status='success'
    """), {"pid": project_id}).scalar() or 0

    return {
        "analysis_status": project[0],
        "analysis_error": project[1],
        "total_requirements": total_reqs,
        "implemented": implemented,
        "missing": total_reqs - implemented,
        "impl_pct": round(implemented / total_reqs * 100, 1) if total_reqs else 0,
        "total_commits": total_commits,
        "ci_runs_known": known_ci,
        "ci_runs_successful": successful_ci,
        "ci_success_rate": round(successful_ci / known_ci * 100, 1) if known_ci else None,
    }
