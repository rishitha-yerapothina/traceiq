"""GitHub REST API client used by TraceIQ.

All returned commit and CI fields come from GitHub. API failures raise
GitHubAPIError; callers must never substitute fabricated values.
"""
import os
import re
from urllib.parse import urlparse

import httpx

BASE = "https://api.github.com"
TOKEN = os.getenv("GITHUB_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


class GitHubAPIError(RuntimeError):
    """An explicit GitHub API failure with its HTTP status when available."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _request(path: str, *, params: dict | None = None, timeout: float = 20):
    try:
        response = httpx.get(
            f"{BASE}{path}", params=params, headers=HEADERS, timeout=timeout
        )
    except httpx.HTTPError as exc:
        raise GitHubAPIError(f"GitHub request failed: {exc}") from exc

    if response.status_code >= 400:
        try:
            detail = response.json().get("message", response.text)
        except ValueError:
            detail = response.text
        raise GitHubAPIError(
            f"GitHub API returned {response.status_code}: {detail}",
            response.status_code,
        )
    try:
        return response.json()
    except ValueError as exc:
        raise GitHubAPIError("GitHub API returned invalid JSON") from exc


def _parse_owner_repo(url: str) -> tuple[str, str]:
    value = (url or "").strip()
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or parsed.netloc.lower() not in {
        "github.com", "www.github.com"
    }:
        raise ValueError("Enter a valid https://github.com/owner/repository URL.")
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) < 2:
        raise ValueError("GitHub URL must include both owner and repository.")
    owner, repo = parts[0], re.sub(r"\.git$", "", parts[1])
    if not owner or not repo:
        raise ValueError("GitHub URL must include both owner and repository.")
    return owner, repo


def get_commits(repo_url: str, max_pages: int = 3) -> list:
    owner, repo = _parse_owner_repo(repo_url)
    commits = []
    for page in range(1, max_pages + 1):
        data = _request(
            f"/repos/{owner}/{repo}/commits",
            params={"per_page": 100, "page": page},
        )
        if not data:
            break
        for item in data:
            commit = item.get("commit", {})
            author = commit.get("author") or {}
            commits.append({
                "sha": item.get("sha", ""),
                "message": (commit.get("message") or "").split("\n")[0][:120],
                "author": author.get("name") or "unknown",
                "date": author.get("date") or "",
            })
        if len(data) < 100:
            break
    return commits


def get_commit_detail(repo_url: str, sha: str) -> dict:
    owner, repo = _parse_owner_repo(repo_url)
    data = _request(f"/repos/{owner}/{repo}/commits/{sha}")
    stats = data.get("stats") or {}
    files = data.get("files") or []
    return {
        "files_changed": len(files),
        "lines_added": int(stats.get("additions") or 0),
        "lines_deleted": int(stats.get("deletions") or 0),
        "filenames": [item.get("filename", "") for item in files],
    }


def get_workflow_runs(repo_url: str, commit_sha: str) -> list:
    """Return real GitHub Actions workflow runs associated with a commit."""
    owner, repo = _parse_owner_repo(repo_url)
    data = _request(
        f"/repos/{owner}/{repo}/actions/runs",
        params={"head_sha": commit_sha, "per_page": 100},
    )
    return data.get("workflow_runs") or []


def get_recent_workflow_runs(repo_url: str, max_pages: int = 3) -> list:
    """Fetch recent Actions runs in bounded repository-level requests."""
    owner, repo = _parse_owner_repo(repo_url)
    runs = []
    for page in range(1, max_pages + 1):
        data = _request(
            f"/repos/{owner}/{repo}/actions/runs",
            params={"per_page": 100, "page": page},
        )
        page_runs = data.get("workflow_runs") or []
        runs.extend(page_runs)
        if len(page_runs) < 100:
            break
    return runs


def get_workflow_jobs(repo_url: str, run_id: int) -> list:
    """Return actual job results for one GitHub Actions workflow run."""
    owner, repo = _parse_owner_repo(repo_url)
    data = _request(
        f"/repos/{owner}/{repo}/actions/runs/{run_id}/jobs",
        params={"per_page": 100},
    )
    return data.get("jobs") or []


def get_repo_tree(repo_url: str) -> list:
    """Return file paths from the repository's default branch."""
    owner, repo = _parse_owner_repo(repo_url)
    info = _request(f"/repos/{owner}/{repo}")
    branch = info.get("default_branch") or "main"
    tree_data = _request(
        f"/repos/{owner}/{repo}/git/trees/{branch}",
        params={"recursive": "1"},
        timeout=30,
    )
    if tree_data.get("truncated"):
        raise GitHubAPIError(
            "GitHub repository tree is truncated; analysis cannot claim complete coverage."
        )
    return [
        item["path"] for item in tree_data.get("tree", [])
        if item.get("type") == "blob" and item.get("path")
    ]


def get_repo_info(repo_url: str) -> dict:
    owner, repo = _parse_owner_repo(repo_url)
    data = _request(f"/repos/{owner}/{repo}")
    return {
        "name": data.get("name", repo),
        "description": data.get("description") or "",
        "language": data.get("language") or "",
        "stars": data.get("stargazers_count", 0),
        "forks": data.get("forks_count", 0),
        "open_issues": data.get("open_issues_count", 0),
        "default_branch": data.get("default_branch") or "main",
    }
