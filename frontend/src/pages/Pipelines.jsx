import { useEffect, useState } from "react";
import { getPipelines, getPipelineStats } from "../api";
import StatusBadge from "../components/StatusBadge";
import { GitBranch, ExternalLink } from "lucide-react";

function formatDuration(seconds) {
  if (seconds == null) return "Duration unavailable";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
}

export default function Pipelines({ project }) {
  const [pipelines, setPipelines] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!project) return;
    setLoading(true); setError("");
    Promise.all([
      getPipelines(project.id).then(response => setPipelines(response.data)),
      getPipelineStats(project.id).then(response => setStats(response.data)),
    ]).catch(() => setError("Could not load GitHub Actions data. Check the API and try again."))
      .finally(() => setLoading(false));
  }, [project?.id]);

  if (!project) return <div className="text-gray-500 text-sm">No project loaded.</div>;
  return (
    <div>
      <div className="mb-6"><h1 className="text-2xl font-bold text-white">Pipelines</h1><p className="text-gray-400 text-sm mt-1">Actual GitHub Actions workflow runs and jobs. ML estimates are displayed separately.</p></div>
      {stats && <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-panel border border-white/5 rounded-xl p-4"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-2">Workflow runs</div><div className="text-2xl font-bold text-white">{stats.total}</div></div>
        <div className="bg-panel border border-white/5 rounded-xl p-4"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-2">Completed runs</div><div className="text-2xl font-bold text-white">{stats.completed}</div></div>
        <div className="bg-panel border border-white/5 rounded-xl p-4"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-2">Actual success rate</div><div className="text-2xl font-bold text-emerald-400">{stats.success_rate == null ? "—" : `${stats.success_rate}%`}</div></div>
      </div>}
      {stats?.by_conclusion?.length > 0 && <div className="bg-panel border border-white/5 rounded-xl p-5 mb-6"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-3">Observed run outcomes</div><div className="flex flex-wrap gap-3">{stats.by_conclusion.map(item => <div key={item.conclusion} className="flex items-center gap-2 text-sm text-gray-300"><StatusBadge status={item.conclusion} /><span>{item.count}</span></div>)}</div></div>}
      {error && <div className="mb-4 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">{error}</div>}
      {loading ? <div className="text-gray-500 text-sm">Loading workflow runs…</div> : !pipelines.length ? <div className="text-gray-500 text-sm py-12 text-center">No commits found for this project.</div> : <div className="space-y-3">{pipelines.map(commit => <div key={commit.id} className="bg-panel border border-white/5 rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4"><div className="flex items-center gap-3 min-w-0"><GitBranch size={14} className="text-gray-500 shrink-0" /><div className="min-w-0"><div className="text-sm font-semibold text-white truncate">{commit.message}</div><div className="text-xs text-gray-500 mt-0.5">{commit.sha?.slice(0,10)} · {commit.author} · {commit.date?.slice(0,10)}</div></div></div><div className="flex flex-wrap items-center gap-3"><div className="text-xs text-gray-500">Actual CI</div><StatusBadge status={commit.actual_ci_status} /><div className="text-xs text-gray-500">ML risk</div>{commit.predicted_fail_probability == null ? <StatusBadge status="unavailable" /> : <span className="text-xs text-gray-300">{(commit.predicted_fail_probability * 100).toFixed(0)}% fail probability</span>}</div></div>
        {!commit.workflow_runs.length ? <div className="rounded-lg bg-white/[0.03] border border-white/5 px-4 py-3 text-sm text-gray-500">No GitHub Actions run was found for this commit. This is not a pass.</div> : <div className="space-y-3">{commit.workflow_runs.map(run => <div key={run.id} className="rounded-lg border border-white/5 bg-white/[0.02] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3"><div><div className="text-sm font-semibold text-gray-200">{run.workflow_name || "GitHub Actions workflow"}</div><div className="text-xs text-gray-500 mt-1">{run.event || "event unknown"} · {run.branch || "branch unknown"} · Attempt {run.attempt}</div></div><div className="flex items-center gap-3"><StatusBadge status={run.conclusion || run.status} />{run.url && <a href={run.url} target="_blank" rel="noreferrer" className="text-xs text-indigo-400 inline-flex items-center gap-1">GitHub <ExternalLink size={11} /></a>}</div></div>
          <div className="text-xs text-gray-500 mb-3">{formatDuration(run.duration_s)}</div>
          {run.jobs.length ? <div className="space-y-2">{run.jobs.map(job => <div key={job.id} className="flex items-center justify-between gap-3 border-t border-white/5 pt-2"><div className="text-sm text-gray-300">{job.name}</div><div className="flex items-center gap-3"><span className="text-xs text-gray-600">{formatDuration(job.duration_s)}</span><StatusBadge status={job.conclusion || job.status} /></div></div>)}</div> : <div className="text-xs text-gray-500">No job details returned yet.</div>}
        </div>)}</div>}
      </div>)}</div>}
    </div>
  );
}
