"""
Project analysis orchestration.

CI results are sourced only from GitHub Actions. ML predictions are stored
separately and are never presented as observed pipeline outcomes.
"""
import datetime
import uuid
import re

from sqlalchemy import text


def _file_to_functions(filepaths: list) -> list:
    results = []
    for filepath in filepaths:
        name = filepath.replace("\\", "/").split("/")[-1]
        for extension in [".jsx", ".tsx", ".js", ".ts", ".py", ".java", ".go", ".cs"]:
            if name.endswith(extension):
                name = name[:-len(extension)]
                break
        words = re.sub(r"([A-Z])", r" \1", name).strip().lower()
        results.append({
            "function_name": name,
            "nl_summary": words,
            "file_path": filepath,
        })
    return results


def _duration_seconds(started_at, completed_at):
    if not started_at or not completed_at:
        return None
    try:
        start = datetime.datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        end = datetime.datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
        return max(0.0, (end - start).total_seconds())
    except (TypeError, ValueError):
        return None


def _run_status(run):
    status = (run.get("status") or "unknown").lower()
    conclusion = run.get("conclusion")
    if status == "completed" and conclusion:
        return conclusion.lower()
    return status


def run_analysis(db, project_id: str, repo_url: str, pdf_path: str):
    from services.pdf_parser import extract_requirements
    from services.github import (
        get_commits, get_commit_detail, get_repo_tree,
        get_recent_workflow_runs, get_workflow_jobs,
    )
    from ml.inference import semantic_similarity, predict_pipeline

    # Fetch source data before replacing the previous successful analysis.
    reqs = extract_requirements(pdf_path)
    file_paths = get_repo_tree(repo_url)
    code_files = [
        path for path in file_paths
        if path.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".cs"))
    ]
    code_entries = _file_to_functions(code_files)
    commit_sources = get_commits(repo_url, max_pages=3)

    # Pull every source record and its CI history. API failures fail the analysis
    # rather than silently creating guessed statistics or CI statuses.
    try:\n        recent_runs = get_recent_workflow_runs(repo_url, max_pages=3)\n    except Exception as exc:\n        # Actions may be disabled for a repository. Permission, rate-limit, and\n        # network failures must remain visible rather than being called "no CI".\n        if getattr(exc, "status_code", None) != 404:\n            raise\n        recent_runs = []
    runs_by_sha = {}
    for run in recent_runs:
        runs_by_sha.setdefault(run.get("head_sha"), []).append(run)

    enriched_commits = []
    for commit in commit_sources:
        detail = get_commit_detail(repo_url, commit["sha"])
        workflow_runs = runs_by_sha.get(commit["sha"], [])
        runs_with_jobs = []
        for run in workflow_runs:
            run_id = run.get("id")
            if run_id is None:
                continue
            runs_with_jobs.append((run, get_workflow_jobs(repo_url, int(run_id))))
        enriched_commits.append((commit, detail, runs_with_jobs))

    # Replace prior analysis data only after source retrieval succeeded.
    db.execute(text("""
        DELETE FROM workflow_jobs WHERE workflow_run_id IN
        (SELECT id FROM workflow_runs WHERE project_id=:pid)
    """), {"pid": project_id})
    db.execute(text("DELETE FROM workflow_runs WHERE project_id=:pid"), {"pid": project_id})
    db.execute(text("DELETE FROM pipeline_stages WHERE project_id=:pid"), {"pid": project_id})
    db.execute(text("DELETE FROM commits WHERE project_id=:pid"), {"pid": project_id})
    db.execute(text("DELETE FROM requirements WHERE project_id=:pid"), {"pid": project_id})

    requirement_ids = []
    for requirement in reqs:
        req_id = str(uuid.uuid4())
        requirement_ids.append(req_id)
        db.execute(text("""
            INSERT INTO requirements (id, project_id, text, type, status, confidence)
            VALUES (:id, :pid, :body, :kind, 'missing', :confidence)
        """), {
            "id": req_id, "pid": project_id, "body": requirement["text"],
            "kind": requirement["type"], "confidence": requirement["confidence"],
        })

    if code_entries and reqs:
        code_texts = [entry["nl_summary"] for entry in code_entries]
        for requirement, req_id in zip(reqs, requirement_ids):
            scores = semantic_similarity(requirement["text"], code_texts)
            if not scores:
                continue
            best_index = max(range(len(scores)), key=lambda index: scores[index])
            best_score = float(scores[best_index])
            best_entry = code_entries[best_index]
            db.execute(text("""
                UPDATE requirements
                SET status=:status, confidence=:confidence,
                    linked_function=:function, linked_file=:filepath
                WHERE id=:req_id
            """), {
                "status": "implemented" if best_score >= 0.25 else "missing",
                "confidence": round(best_score, 3),
                "function": best_entry["function_name"],
                "filepath": best_entry["file_path"],
                "req_id": req_id,
            })

    for commit, detail, runs_with_jobs in enriched_commits:
        commit_date = commit.get("date") or ""
        hour, weekday = 12, 0
        try:
            parsed_date = datetime.datetime.fromisoformat(commit_date.replace("Z", "+00:00"))
            hour, weekday = parsed_date.hour, parsed_date.weekday()
        except ValueError:
            pass

        filenames = detail["filenames"]
        message_lower = commit["message"].lower()
        test_tokens = (".test.", ".spec.", "test_", "_test", "spec_")
        risky_tokens = ("env", "secret", "credential", "password", "token", "key", "config")
        fix_tokens = ("fix", "bug", "hotfix", "error", "revert", "broken", "crash", "issue", "wip")
        metadata = {
            "files_changed": detail["files_changed"],
            "lines_changed": detail["lines_added"] + detail["lines_deleted"],
            "hour_of_day": hour,
            "day_of_week": weekday,
            "has_test_files": int(any(token in path.lower() for path in filenames for token in test_tokens)),
            "has_risky_files": int(any(token in path.lower() for path in filenames for token in risky_tokens)),
            "has_fix_keyword": int(any(token in message_lower for token in fix_tokens)),
            "is_weekend": int(weekday >= 5),
            "message_length": len(commit["message"].split()),
        }
        prediction = predict_pipeline(metadata)
        commit_id = str(uuid.uuid4())

        runs = [run for run, _jobs in runs_with_jobs]
        latest_run = max(
            runs,
            key=lambda item: (
                item.get("run_attempt") or 1,
                item.get("run_started_at") or item.get("created_at") or "",
                item.get("id") or 0,
            ),
            default=None,
        )
        actual_status = _run_status(latest_run) if latest_run else "unknown"
        latest_duration = _duration_seconds(
            latest_run.get("run_started_at"),
            latest_run.get("updated_at") if latest_run.get("status") == "completed" else None,
        ) if latest_run else None

        db.execute(text("""
            INSERT INTO commits (
                id, project_id, sha, message, author, commit_date,
                files_changed, lines_added, lines_deleted, pipeline_status,
                fail_probability, actual_ci_status, actual_ci_conclusion,
                actual_ci_run_id, actual_ci_run_url, actual_ci_workflow_name,
                actual_ci_started_at, actual_ci_completed_at, actual_ci_duration_s,
                ci_checked_at
            ) VALUES (
                :id, :pid, :sha, :message, :author, :date,
                :files, :added, :deleted, :prediction, :risk,
                :ci_status, :ci_conclusion, :run_id, :run_url, :workflow,
                :started, :completed, :duration, :checked
            )
        """), {
            "id": commit_id, "pid": project_id, "sha": commit["sha"],
            "message": commit["message"], "author": commit["author"],
            "date": commit_date, "files": detail["files_changed"],
            "added": detail["lines_added"], "deleted": detail["lines_deleted"],
            "prediction": prediction["status"], "risk": prediction["fail_probability"],
            "ci_status": actual_status,
            "ci_conclusion": latest_run.get("conclusion") if latest_run else None,
            "run_id": latest_run.get("id") if latest_run else None,
            "run_url": latest_run.get("html_url") if latest_run else None,
            "workflow": latest_run.get("name") if latest_run else None,
            "started": latest_run.get("run_started_at") if latest_run else None,
            "completed": latest_run.get("updated_at") if latest_run and latest_run.get("status") == "completed" else None,
            "duration": latest_duration,
            "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        })

        for run, jobs in runs_with_jobs:
            run_id = str(uuid.uuid4())
            duration = _duration_seconds(
                run.get("run_started_at"),
                run.get("updated_at") if run.get("status") == "completed" else None,
            )
            db.execute(text("""
                INSERT INTO workflow_runs (
                    id, project_id, commit_id, github_run_id, workflow_id,
                    workflow_name, event, branch, head_sha, status, conclusion,
                    html_url, run_attempt, created_at, updated_at,
                    run_started_at, run_completed_at, duration_s
                ) VALUES (
                    :id, :pid, :commit_id, :github_id, :workflow_id,
                    :name, :event, :branch, :head_sha, :status, :conclusion,
                    :url, :attempt, :created, :updated, :started, :completed, :duration
                )
            """), {
                "id": run_id, "pid": project_id, "commit_id": commit_id,
                "github_id": int(run["id"]), "workflow_id": run.get("workflow_id"),
                "name": run.get("name"), "event": run.get("event"),
                "branch": run.get("head_branch"), "head_sha": run.get("head_sha") or commit["sha"],
                "status": run.get("status"), "conclusion": run.get("conclusion"),
                "url": run.get("html_url"), "attempt": run.get("run_attempt") or 1,
                "created": run.get("created_at"), "updated": run.get("updated_at"),
                "started": run.get("run_started_at"),
                "completed": run.get("updated_at") if run.get("status") == "completed" else None,
                "duration": duration,
            })
            for job in jobs:
                job_started, job_completed = job.get("started_at"), job.get("completed_at")
                db.execute(text("""
                    INSERT INTO workflow_jobs (
                        id, workflow_run_id, github_job_id, name, status,
                        conclusion, started_at, completed_at, duration_s, html_url
                    ) VALUES (
                        :id, :run_id, :github_id, :name, :status, :conclusion,
                        :started, :completed, :duration, :url
                    )
                """), {
                    "id": str(uuid.uuid4()), "run_id": run_id,
                    "github_id": int(job["id"]), "name": job.get("name"),
                    "status": job.get("status"), "conclusion": job.get("conclusion"),
                    "started": job_started, "completed": job_completed,
                    "duration": _duration_seconds(job_started, job_completed),
                    "url": job.get("html_url"),
                })

    db.commit()
