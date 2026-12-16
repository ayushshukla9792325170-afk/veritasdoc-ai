import React, { useEffect, useState } from "react";
import { BookOpenCheck, FileText, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { CitationRef, Collection, CollectionSummaries, DocumentItem, ViewerTarget } from "../types";
import { CitationChip } from "../components/CitationChip";

interface SummaryWorkspacePageProps {
  collections: Collection[];
  selectedCollectionId: string;
  onSelectCollection: (id: string) => void;
  onOpenViewer: (target: ViewerTarget) => void;
}

const VIEW_ORDER = [
  { key: "executive", label: "Executive Summary" },
  { key: "detailed", label: "Detailed Summary" },
  { key: "document_wise", label: "Document-wise Summary" },
  { key: "key_facts", label: "Key Facts & Figures" },
  { key: "dates_deadlines", label: "Important Dates & Deadlines" },
  { key: "exceptions_conditions", label: "Exceptions & Conditions" },
  { key: "risks_obligations", label: "Risks & Obligations" },
  { key: "conflicting_info", label: "Conflicting Information" },
  { key: "unanswered_questions", label: "Unanswered Questions" },
];

const CLAIM_BADGE: Record<string, string> = {
  fact: "bg-emerald-50 text-emerald-800 border-emerald-200",
  interpretation: "bg-blue-50 text-blue-800 border-blue-200",
  assumption: "bg-amber-50 text-amber-800 border-amber-200",
  missing_info: "bg-rose-50 text-rose-800 border-rose-200",
};

export const SummaryWorkspacePage: React.FC<SummaryWorkspacePageProps> = ({
  collections,
  selectedCollectionId,
  onSelectCollection,
  onOpenViewer,
}) => {
  const [summaries, setSummaries] = useState<CollectionSummaries | null>(null);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [activeView, setActiveView] = useState<string>("executive");
  const [selectedCitations, setSelectedCitations] = useState<CitationRef[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (force = false) => {
    if (!selectedCollectionId) return;
    try {
      setLoading(true);
      setError(null);
      const [docList, sumData] = await Promise.all([
        api.listDocuments({ collection_id: selectedCollectionId }),
        force ? api.generateSummaries(selectedCollectionId, true) : api.getSummaries(selectedCollectionId),
      ]);
      setDocs(docList);
      setSummaries(sumData);

      // Populate right panel citations from current view
      const v = sumData.views[activeView] || sumData.views["executive"];
      if (v) {
        const cites = v.claims.flatMap((c) => c.citations || []);
        setSelectedCitations(cites.slice(0, 12));
      }
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(false);
  }, [selectedCollectionId]);

  useEffect(() => {
    const v = summaries?.views[activeView];
    if (v) {
      setSelectedCitations(v.claims.flatMap((c) => c.citations || []).slice(0, 15));
    }
  }, [activeView, summaries]);

  const currentView = summaries?.views[activeView];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">AI Summary Workspace</h1>
          <p className="mt-1 text-sm text-slate-600">
            Hierarchical map-reduce summaries across all uploaded pages with verified page-level citations.
          </p>
        </div>
        <button
          type="button"
          disabled={loading || !selectedCollectionId}
          onClick={() => loadData(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          {loading ? "Synthesizing..." : "Regenerate Hierarchical Summaries"}
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {!selectedCollectionId ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Select or create a collection first to view summaries.
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Left Panel: Collections, Docs & View Navigation */}
          <aside className="space-y-4 lg:col-span-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Summary Views</h2>
              <nav aria-label="Summary view sections" className="mt-2.5 space-y-1">
                {VIEW_ORDER.map((item) => {
                  const active = activeView === item.key;
                  const count = summaries?.views[item.key]?.claims?.length ?? 0;
                  return (
                    <button
                      key={item.key}
                      type="button"
                      onClick={() => setActiveView(item.key)}
                      aria-current={active ? "page" : undefined}
                      className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                        active ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      <span className="truncate">{item.label}</span>
                      <span
                        className={`ml-2 rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                          active ? "bg-slate-700 text-slate-100" : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {count}
                      </span>
                    </button>
                  );
                })}
              </nav>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Collections ({collections.length})
              </h2>
              <ul className="mt-2 space-y-1">
                {collections.map((col) => (
                  <li key={col.id}>
                    <button
                      type="button"
                      onClick={() => onSelectCollection(col.id)}
                      className={`w-full rounded-md px-2.5 py-1.5 text-left text-xs ${
                        col.id === selectedCollectionId
                          ? "bg-blue-50 font-semibold text-blue-800"
                          : "text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      {col.name} ({col.total_pages}p)
                    </button>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Uploaded Documents ({docs.length})
              </h2>
              <ul className="mt-2 space-y-1.5">
                {docs.map((d) => (
                  <li key={d.id}>
                    <button
                      type="button"
                      onClick={() =>
                        onOpenViewer({
                          documentId: d.id,
                          documentName: d.original_filename,
                          pageNumber: 1,
                        })
                      }
                      className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs text-slate-700 hover:bg-slate-50"
                    >
                      <span className="flex items-center gap-1.5 truncate">
                        <FileText className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                        <span className="truncate">{d.original_filename}</span>
                      </span>
                      <span className="ml-2 font-mono text-[10px] text-slate-400">{d.page_count}p</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </aside>

          {/* Main Panel */}
          <section className="rounded-xl border border-slate-200 bg-white p-6 lg:col-span-6">
            {currentView ? (
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
                  <div className="flex items-center gap-2">
                    <BookOpenCheck className="h-5 w-5 text-blue-700" aria-hidden="true" />
                    <h2 className="text-lg font-bold text-slate-900">{currentView.title}</h2>
                  </div>
                  <span className="font-mono text-xs text-slate-500">
                    {currentView.provider_used} • {Math.round(currentView.generation_time_ms)} ms
                  </span>
                </div>

                {currentView.claims.length === 0 ? (
                  <p className="mt-6 text-sm text-slate-500">
                    No claims extracted for this category in the current documents.
                  </p>
                ) : (
                  <ul className="mt-5 space-y-4">
                    {currentView.claims.map((claim, idx) => (
                      <li
                        key={idx}
                        onClick={() => {
                          if (claim.citations?.length) setSelectedCitations(claim.citations);
                        }}
                        className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 transition hover:border-slate-300"
                      >
                        <div className="mb-2 flex flex-wrap items-center gap-2">
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                              CLAIM_BADGE[claim.claim_type] || CLAIM_BADGE.fact
                            }`}
                          >
                            {claim.claim_type.replace("_", " ")}
                          </span>
                          {claim.category && (
                            <span className="text-xs font-medium text-slate-500">{claim.category}</span>
                          )}
                        </div>
                        <p className="text-sm leading-relaxed text-slate-800">{claim.text}</p>
                        {claim.citations?.length > 0 && (
                          <div className="mt-3 flex flex-wrap items-center gap-1.5">
                            {claim.citations.map((c, cIdx) => (
                              <CitationChip
                                key={cIdx}
                                documentId={c.document_id}
                                documentName={c.document_name}
                                pageNumber={c.page_number}
                                passage={c.passage}
                                onOpen={(documentId, documentName, pageNumber, passage) =>
                                  onOpenViewer({ documentId, documentName, pageNumber, highlightPassage: passage })
                                }
                              />
                            ))}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ) : (
              <div className="py-12 text-center text-sm text-slate-500">
                {loading ? "Generating hierarchical summaries..." : "Upload and process documents to generate summaries."}
              </div>
            )}
          </section>

          {/* Right Panel: Citations & Supporting Passages */}
          <aside className="rounded-xl border border-slate-200 bg-white p-5 lg:col-span-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Source Citations &amp; Passages
            </h2>
            <p className="mt-1 text-xs text-slate-500">Click any reference to open the exact page in the PDF viewer.</p>

            {selectedCitations.length === 0 ? (
              <p className="mt-6 text-xs text-slate-400">No citations selected.</p>
            ) : (
              <ul className="mt-4 space-y-3">
                {selectedCitations.map((c, i) => (
                  <li key={i} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-semibold text-slate-900">{c.document_name}</span>
                      <button
                        type="button"
                        onClick={() =>
                          onOpenViewer({
                            documentId: c.document_id,
                            documentName: c.document_name,
                            pageNumber: c.page_number,
                            highlightPassage: c.passage,
                          })
                        }
                        className="shrink-0 rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] font-medium text-white hover:bg-blue-700"
                      >
                        Page {c.page_number}
                      </button>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-slate-600">{c.passage}</p>
                  </li>
                ))}
              </ul>
            )}
          </aside>
        </div>
      )}
    </div>
  );
};
