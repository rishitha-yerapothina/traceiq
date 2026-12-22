import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Upload, Link, FileText, ArrowRight, CheckCircle } from "lucide-react";
import { createProject } from "../api";

export default function Import({ onProjectCreated }) {
  const [name, setName] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [pdf, setPdf] = useState(null);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function handleSubmit(event) {
    event.preventDefault();
    if (!name.trim() || !repoUrl.trim() || !pdf) { setError("Fill in all fields."); return; }
    if (!/^https?:\/\/(www\.)?github\.com\/[^/]+\/[^/]+/i.test(repoUrl.trim())) { setError("Enter a valid GitHub repository URL."); return; }
    if (!pdf.name.toLowerCase().endsWith(".pdf")) { setError("Upload a PDF requirements document."); return; }
    setError(""); setLoading(true);
    try {
      const form = new FormData();
      form.append("name", name.trim()); form.append("repo_url", repoUrl.trim()); form.append("pdf", pdf);
      const response = await createProject(form);
      onProjectCreated({ id: response.data.project_id, name: name.trim(), repo_url: repoUrl.trim(), analysis_status: response.data.status });
      setDone(true);
      setTimeout(() => navigate("/"), 1200);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not start analysis. Check the backend and try again.");
    } finally { setLoading(false); }
  }

  if (done) return <div className="flex flex-col items-center justify-center h-full gap-4"><CheckCircle size={52} className="text-emerald-500" /><div className="text-2xl font-bold text-gray-900">Analysis queued</div><div className="text-gray-500 text-sm">The dashboard will show whether analysis completes or fails.</div></div>;

  return (
    <div className="max-w-2xl mx-auto">
      <div className="mb-8"><h1 className="text-3xl font-bold text-gray-900">Import Project</h1><p className="text-gray-500 text-sm mt-2">Upload a requirements PDF and connect a GitHub repository.</p></div>
      <div className="flex items-center gap-2 mb-8">{["Upload PDF", "Connect Repo", "Analyze"].map((step, index) => <div key={step} className="flex items-center gap-2"><div className="flex items-center gap-2.5"><div className="w-7 h-7 rounded-full bg-indigo-600 flex items-center justify-center text-xs font-bold text-white">{index + 1}</div><span className="text-sm text-gray-600 font-medium">{step}</span></div>{index < 2 && <div className="w-8 h-px bg-gray-200 mx-1" />}</div>)}</div>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm"><label className="block text-xs font-semibold text-gray-500 uppercase tracking-widest mb-3">Project Name</label><input value={name} onChange={event => setName(event.target.value)} placeholder="e.g. StyleNest E-Commerce" className="w-full bg-gray-50 border border-gray-200 rounded-xl px-4 py-3 text-sm text-gray-800 placeholder-gray-400 focus:outline-none focus:border-indigo-400 focus:bg-white transition" /></div>
        <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm"><label className="block text-xs font-semibold text-gray-500 uppercase tracking-widest mb-3"><span className="flex items-center gap-2"><Link size={13} /> GitHub Repository URL</span></label><input value={repoUrl} onChange={event => setRepoUrl(event.target.value)} placeholder="https://github.com/username/repo" className="w-full bg-gray-50 border border-gray-200 rounded-xl px-4 py-3 text-sm text-gray-800 placeholder-gray-400 focus:outline-none focus:border-indigo-400 focus:bg-white transition" /><p className="text-xs text-indigo-500 mt-2 font-medium">Public repos work without a token. Private repos require GITHUB_TOKEN and appropriate permissions.</p></div>
        <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm"><label className="block text-xs font-semibold text-gray-500 uppercase tracking-widest mb-3"><span className="flex items-center gap-2"><FileText size={13} /> Requirements PDF</span></label><label className="flex flex-col items-center justify-center w-full h-36 border-2 border-dashed border-gray-200 rounded-xl cursor-pointer hover:border-indigo-400 hover:bg-indigo-50/50 transition"><input type="file" accept=".pdf,application/pdf" className="hidden" onChange={event => setPdf(event.target.files?.[0] || null)} />{pdf ? <div className="flex items-center gap-2.5 text-emerald-600"><CheckCircle size={20} /><span className="text-sm font-semibold">{pdf.name}</span></div> : <div className="flex flex-col items-center gap-2 text-gray-400"><Upload size={26} /><span className="text-sm font-medium text-gray-500">Choose a requirements PDF</span><span className="text-xs text-gray-400">PDF format only</span></div>}</label></div>
        {error && <div className="bg-red-50 border border-red-200 text-red-600 text-sm rounded-xl px-4 py-3 font-medium">{error}</div>}
        <button type="submit" disabled={loading} className="w-full flex items-center justify-center gap-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white font-semibold py-3.5 rounded-xl transition text-sm shadow-sm">{loading ? "Queueing analysis…" : <><span>Start Analysis</span><ArrowRight size={16} /></>}</button>
      </form>
      <div className="mt-6 bg-white border border-gray-200 rounded-2xl p-6 shadow-sm"><div className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-4">What happens next</div><div className="space-y-4">{[["🤖", "Requirement Extractor", "Extract requirements from your PDF."], ["🔗", "Semantic Linker", "Match requirement descriptions to repository file names."], ["🧪", "GitHub Actions", "Fetch actual workflow runs and job outcomes. ML failure-risk estimates are kept separate."]].map(([icon, title, description]) => <div key={title} className="flex gap-3 p-3 bg-gray-50 border border-gray-100 rounded-xl"><span className="text-lg mt-0.5">{icon}</span><div><div className="text-sm font-semibold text-gray-800">{title}</div><div className="text-xs text-gray-500 mt-0.5">{description}</div></div></div>)}</div></div>
    </div>
  );
}
