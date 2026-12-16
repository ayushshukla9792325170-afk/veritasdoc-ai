import React from "react";

const STATUS_STYLES: Record<string, string> = {
  Uploaded: "bg-slate-100 text-slate-700 border-slate-200",
  Extracting: "bg-sky-50 text-sky-800 border-sky-200",
  "OCR Processing": "bg-amber-50 text-amber-800 border-amber-200",
  Indexing: "bg-indigo-50 text-indigo-800 border-indigo-200",
  Summarizing: "bg-violet-50 text-violet-800 border-violet-200",
  Completed: "bg-emerald-50 text-emerald-800 border-emerald-200",
  Failed: "bg-rose-50 text-rose-800 border-rose-200",
  "Needs Review": "bg-amber-50 text-amber-800 border-amber-200",
  Confirmed: "bg-rose-50 text-rose-800 border-rose-200",
  Dismissed: "bg-slate-100 text-slate-600 border-slate-200",
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const cls = STATUS_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      {status}
    </span>
  );
};
