import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, FileText, GitCompareArrows, RefreshCw, XCircle } from "lucide-react";
import { api } from "../services/api";
import type { Contradiction, ViewerTarget } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface ContradictionsPageProps {
  selectedCollectionId: string;
  onOpenViewer: (target: ViewerTarget) => void;
}

export const ContradictionsPage: React.FC<ContradictionsPageProps> = ({
  selectedCollectionId,
  onOpenViewer,
}) => {
  const [items, setItems] = useState<Contradiction[]>([]);
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const list = await api.listContradictions({
        collection_id: selectedCollectionId || undefined,
        category: categoryFilter || undefined,
        review_status: statusFilter || undefined,
      });
      setItems(list);
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  useEffect(() => {
    load();
  }, [selectedCollectionId, categoryFilter, statusFilter]);

  const handleScan = async () => {
    if (!selectedCollectionId) return;
    try {
      setScanning(true);
      await api.scanContradictions(selectedCollectionId);
      await load();
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setScanning(false);
    }
  };

  const handleReview = async (id: string, reviewStatus: "Needs Review" | "Confirmed" | "Dismissed") => {
    try {
      const updated = await api.reviewContradiction(id, reviewStatus);
      setItems((prev) => prev.map((it) => (it.id === id ? updated : it)));
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const highCount = items.filter((i) => i.severity === "high").length;
  const confirmedCount = items.filter((i) => i.review_status === "Confirmed").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Cross-Document Contradiction Detection</h1>
          <p className="mt-1 text-sm text-slate-600">
            Side-by-side discrepancy verification across documents. The system flags conflicts without assuming which
            source is authoritative.
          </p>
        </div>
        <button
          type="button"
          disabled={!selectedCollectionId || scanning}
          onClick={handleScan}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${scanning ? "animate-spin" : ""}`} aria-hidden="true" />
          {scanning ? "Scanning Facts..." : "Re-Scan Collection"}
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Summary Strip */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">Detected Inconsistencies</p>
          <p className="mt-1.5 font-mono text-2xl font-bold text-slate-900">{items.length}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">High Priority</p>
          <p className="mt-1.5 font-mono text-2xl font-bold text-rose-700">{highCount}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">Human Confirmed</p>
          <p className="mt-1.5 font-mono text-2xl font-bold text-slate-900">{confirmedCount}</p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div>
          <label htmlFor="contra-cat-filter" className="block text-xs font-semibold text-slate-600">
            Category
          </label>
          <select
            id="contra-cat-filter"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="mt-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-800"
          >
            <option value="">All Categories</option>
            <option value="Direct contradiction">Direct contradiction</option>
            <option value="Numerical discrepancy">Numerical discrepancy</option>
            <option value="Date inconsistency">Date inconsistency</option>
            <option value="Different versions of information">Different versions of information</option>
            <option value="Potential inconsistency requiring human review">
              Potential inconsistency requiring human review
            </option>
          </select>
        </div>

        <div>
          <label htmlFor="contra-status-filter" className="block text-xs font-semibold text-slate-600">
            Review Status
          </label>
          <select
            id="contra-status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="mt-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-800"
          >
            <option value="">All Statuses</option>
            <option value="Needs Review">Needs Review</option>
            <option value="Confirmed">Confirmed</option>
            <option value="Dismissed">Dismissed</option>
          </select>
        </div>
      </div>

      {/* Findings List */}
      {items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No inconsistencies matched the current filters. Upload multiple related documents and run a scan.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((c) => (
            <article key={c.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2.5 py-0.5 text-xs font-semibold text-white">
                      <GitCompareArrows className="h-3 w-3" aria-hidden="true" />
                      {c.category}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                        c.severity === "high"
                          ? "bg-rose-100 text-rose-800"
                          : c.severity === "medium"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {c.severity} severity
                    </span>
                    <StatusBadge status={c.review_status} />
                  </div>
                  <h2 className="mt-2 text-base font-bold text-slate-900">{c.statement_summary}</h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{c.explanation}</p>
                </div>

                {/* Human Review Controls */}
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleReview(c.id, "Confirmed")}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                      c.review_status === "Confirmed"
                        ? "border-rose-300 bg-rose-50 text-rose-800"
                        : "border-slate-200 text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Confirm
                  </button>
                  <button
                    type="button"
                    onClick={() => handleReview(c.id, "Needs Review")}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                      c.review_status === "Needs Review"
                        ? "border-amber-300 bg-amber-50 text-amber-800"
                        : "border-slate-200 text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                    Needs Review
                  </button>
                  <button
                    type="button"
                    onClick={() => handleReview(c.id, "Dismissed")}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                      c.review_status === "Dismissed"
                        ? "border-slate-300 bg-slate-100 text-slate-800"
                        : "border-slate-200 text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Dismiss
                  </button>
                </div>
              </div>

              {/* Side-by-Side Comparison */}
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                      <FileText className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                      Document A: {c.doc_a_name}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        onOpenViewer({
                          documentId: c.doc_a_id,
                          documentName: c.doc_a_name,
                          pageNumber: c.doc_a_page,
                          highlightPassage: c.doc_a_passage,
                        })
                      }
                      className="rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] font-medium text-white hover:bg-blue-700"
                    >
                      Open Page {c.doc_a_page}
                    </button>
                  </div>
                  <p className="mt-2 inline-block rounded bg-amber-100 px-2 py-0.5 font-mono text-xs font-bold text-amber-900">
                    {c.doc_a_value}
                  </p>
                  <p className="mt-2 text-xs leading-relaxed text-slate-700">{c.doc_a_passage}</p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                      <FileText className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                      Document B: {c.doc_b_name}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        onOpenViewer({
                          documentId: c.doc_b_id,
                          documentName: c.doc_b_name,
                          pageNumber: c.doc_b_page,
                          highlightPassage: c.doc_b_passage,
                        })
                      }
                      className="rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] font-medium text-white hover:bg-blue-700"
                    >
                      Open Page {c.doc_b_page}
                    </button>
                  </div>
                  <p className="mt-2 inline-block rounded bg-rose-100 px-2 py-0.5 font-mono text-xs font-bold text-rose-900">
                    {c.doc_b_value}
                  </p>
                  <p className="mt-2 text-xs leading-relaxed text-slate-700">{c.doc_b_passage}</p>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
};
