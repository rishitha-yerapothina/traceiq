import { useEffect, useState } from "react";
import { getCommits, getCommitStats } from "../api";
import StatusBadge from "../components/StatusBadge";
import { GitCommit, User, Calendar, FileDiff, ExternalLink } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";

export default function Commits({ project }) {
  const [commits, setCommits] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!project) return;
    setLoading(true); setError("");
    Promise.all([
      getCommits(project.id).then(response => setCommits(response.data)),
      getCommitStats(project.id).then(response => setStats(response.data)),
    ]).catch(() => setError("Could not load commit data. Check the API and try again."))
      .finally(() => setLoading(false));
  }, [project?.id]);

  if (!project) return <div className="text-gray-500 text-sm">No project loaded.</div>;
  const chartData = (stats?.by_day || []).slice().reverse().map(day => ({ date: day.date?.slice(5) || "", commits: day.count }));

  return (
    <div>
      <div className="mb-6"><h1 className="text-2xl font-bold text-white">Commits</h1><p className="text-gray-400 text-sm mt-1">GitHub commit history, observed CI outcomes, and separate ML risk estimates.</p></div>
      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-panel border border-white/5 rounded-xl p-4"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-2">Total Commits</div><div className="text-3xl font-bold text-white">{stats?.total ?? 0}</div></div>
        <div className="col-span-2 bg-panel border border-white/5 rounded-xl p-5"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-3">Top Contributors</div><div className="flex flex-wrap gap-2">{(stats?.by_author || []).slice(0, 6).map(author => <div key={author.author} className="flex items-center gap-2 bg-white/5 rounded-lg px-3 py-1.5"><User size={11} className="text-gray-500" /><span className="text-xs text-gray-300 font-medium">{author.author}</span><span className="text-xs text-gray-600">{author.count}</span></div>)}</div></div>
      </div>
      <div className="bg-panel border border-white/5 rounded-xl p-5 mb-6"><div className="text-xs text-gray-500 font-semibold uppercase tracking-wider mb-4">Commits Over Time</div>{chartData.length ? <ResponsiveContainer width="100%" height={160}><BarChart data={chartData}><CartesianGrid strokeDasharray="3 3" stroke="#ffffff08" /><XAxis dataKey="date" tick={{ fill: "#6b7280", fontSize: 11 }} axisLine={false} tickLine={false} /><YAxis tick={{ fill: "#6b7280", fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} /><Tooltip contentStyle={{ background: "#1a1d27", border: "1px solid #ffffff10", borderRadius: 8, fontSize: 12 }} /><Bar dataKey="commits" fill="#6366f1" radius={[4,4,0,0]} /></BarChart></ResponsiveContainer> : <div className="flex items-center justify-center h-40 text-gray-600 text-sm">No commit history available</div>}</div>
      {error && <div className="mb-4 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">{error}</div>}
      {loading ? <div className="text-gray-500 text-sm">Loading commits…</div> : <div className="bg-panel border border-white/5 rounded-xl overflow-x-auto"><table className="w-full min-w-[900px]"><thead><tr className="border-b border-white/5">{["Commit", "Author", "Date", "Changes", "Observed GitHub CI", "ML prediction"].map(heading => <th key={heading} className="text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider px-5 py-3">{heading}</th>)}</tr></thead><tbody>{commits.map(commit => <tr key={commit.id} className="border-b border-white/5 hover:bg-white/2">
        <td className="px-5 py-3.5"><div className="flex items-start gap-2"><GitCommit size={13} className="text-gray-600 mt-0.5 shrink-0" /><div><div className="text-sm text-gray-200 leading-snug line-clamp-1 max-w-xs">{commit.message}</div><div className="text-xs text-gray-600 font-mono mt-0.5">{commit.sha?.slice(0, 10)}</div></div></div></td>
        <td className="px-5 py-3.5 text-sm text-gray-400">{commit.author}</td>
        <td className="px-5 py-3.5"><div className="flex items-center gap-1.5"><Calendar size={12} className="text-gray-600" /><span className="text-xs text-gray-500">{commit.date?.slice(0,10)}</span></div></td>
        <td className="px-5 py-3.5"><div className="flex items-center gap-1.5"><FileDiff size={12} className="text-gray-600" /><span className="text-xs text-gray-400">{commit.files_changed} files</span><span className="text-xs text-emerald-500">+{commit.lines_added}</span><span className="text-xs text-red-500">-{commit.lines_deleted}</span></div></td>
        <td className="px-5 py-3.5"><div className="flex flex-col items-start gap-1"><StatusBadge status={commit.actual_ci_status} />{commit.actual_ci_workflow_name && <span className="text-xs text-gray-500">{commit.actual_ci_workflow_name}</span>}{commit.actual_ci_run_url && <a href={commit.actual_ci_run_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-indigo-400 hover:text-indigo-300">View run <ExternalLink size={11} /></a>}</div></td>
        <td className="px-5 py-3.5"><div className="flex flex-col items-start gap-1"><StatusBadge status={commit.predicted_pipeline_status} /><span className="text-xs text-gray-500">{commit.predicted_fail_probability == null ? "No model prediction" : `Estimated fail risk: ${(commit.predicted_fail_probability * 100).toFixed(0)}%`}</span></div></td>
      </tr>)}{!commits.length && <tr><td colSpan="6" className="px-5 py-10 text-center text-sm text-gray-500">No commits found.</td></tr>}</tbody></table></div>}
    </div>
  );
}
