const LABELS = {
  in_progress: "In progress", success: "Success", failure: "Failure",
  cancelled: "Cancelled", timed_out: "Timed out", action_required: "Action required",
  neutral: "Neutral", stale: "Stale", skipped: "Skipped", unknown: "No CI data",
  unavailable: "Prediction unavailable", completed: "Completed",
  processing: "Processing", failed: "Analysis failed",
};

export default function StatusBadge({ status }) {
  const value = (status || "unknown").toLowerCase();
  const map = {
    implemented: "bg-emerald-50 text-emerald-700 border-emerald-200",
    missing: "bg-red-50 text-red-700 border-red-200",
    partial: "bg-yellow-50 text-yellow-700 border-yellow-200",
    pass: "bg-emerald-50 text-emerald-700 border-emerald-200",
    success: "bg-emerald-50 text-emerald-700 border-emerald-200",
    fail: "bg-red-50 text-red-700 border-red-200",
    failure: "bg-red-50 text-red-700 border-red-200",
    running: "bg-blue-50 text-blue-700 border-blue-200",
    in_progress: "bg-blue-50 text-blue-700 border-blue-200",
    queued: "bg-yellow-50 text-yellow-700 border-yellow-200",
    processing: "bg-blue-50 text-blue-700 border-blue-200",
    completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    cancelled: "bg-gray-100 text-gray-600 border-gray-200",
    timed_out: "bg-red-50 text-red-700 border-red-200",
    action_required: "bg-yellow-50 text-yellow-700 border-yellow-200",
    neutral: "bg-gray-100 text-gray-600 border-gray-200",
    stale: "bg-gray-100 text-gray-600 border-gray-200",
    skipped: "bg-gray-100 text-gray-600 border-gray-200",
    unknown: "bg-gray-100 text-gray-600 border-gray-200",
    unavailable: "bg-gray-100 text-gray-600 border-gray-200",
    failed: "bg-red-50 text-red-700 border-red-200",
  };
  const dots = {
    implemented: "bg-emerald-500", missing: "bg-red-500", partial: "bg-yellow-500",
    pass: "bg-emerald-500", success: "bg-emerald-500",
    fail: "bg-red-500", failure: "bg-red-500",
    running: "bg-blue-500", in_progress: "bg-blue-500", processing: "bg-blue-500",
    queued: "bg-yellow-500", action_required: "bg-yellow-500",
    completed: "bg-emerald-500", cancelled: "bg-gray-400",
    timed_out: "bg-red-500", failed: "bg-red-500",
  };
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${map[value] || map.unknown}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dots[value] || "bg-gray-400"}`} />
      {LABELS[value] || value.replaceAll("_", " ").replace(/^./, char => char.toUpperCase())}
    </span>
  );
}
