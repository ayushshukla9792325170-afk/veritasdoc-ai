import React, { useEffect, useState } from "react";
import { ExternalLink, ScanText, Search } from "lucide-react";
import { api } from "../services/api";
import type { DocumentItem, SearchResponse, ViewerTarget } from "../types";

interface SearchExplorerPageProps {
  selectedCollectionId: string;
  onOpenViewer: (target: ViewerTarget) => void;
}

export const SearchExplorerPage: React.FC<SearchExplorerPageProps> = ({
  selectedCollectionId,
  onOpenViewer,
}) => {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"hybrid" | "keyword" | "semantic">("hybrid");
  const [documentId, setDocumentId] = useState("");
  const [pageFilter, setPageFilter] = useState("");
  const [dateFilter, setDateFilter] = useState("");
  const [exactPhrase, setExactPhrase] = useState(false);
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [response, setResponse] = useState<SearchResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listDocuments({ collection_id: selectedCollectionId || undefined })
      .then(setDocs)
      .catch(() => setDocs([]));
  }, [selectedCollectionId]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    try {
      setSearching(true);
      setError(null);
      const res = await api.search({
        query: query.trim(),
        collection_id: selectedCollectionId || undefined,
        mode,
        document_id: documentId || undefined,
        page_number: pageFilter ? Number(pageFilter) : undefined,
        date_filter: dateFilter || undefined,
        exact_phrase: exactPhrase,
        top_k: 15,
      });
      setResponse(res);
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setSearching(false);
    }
  };

  const highlightText = (text: string, terms: string[]) => {
    if (!terms.length) return text;
    const escaped = terms
      .filter((t) => t.length > 1)
      .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    if (!escaped.length) return text;
    const regex = new RegExp(`(${escaped.join("|")})`, "gi");
    const parts = text.split(regex);
    return parts.map((part, i) =>
      regex.test(part) ? (
        <mark key={i} className="rounded bg-amber-200 px-0.5 text-slate-900">
          {part}
        </mark>
      ) : (
        part
      )
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Hybrid Search Explorer</h1>
        <p className="mt-1 text-sm text-slate-600">
          Compare BM25 keyword search, dense vector semantic retrieval, and Reciprocal Rank Fusion (RRF).
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <search className="block rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
        <form onSubmit={handleSearch} className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <div className="relative min-w-[260px] flex-1">
              <label htmlFor="search-explorer-q" className="visually-hidden">
                Search query
              </label>
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                id="search-explorer-q"
                type="search"
                required
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search amounts (₹50 lakh), dates, clause IDs, or natural-language concepts..."
                className="w-full rounded-lg border border-slate-300 py-2.5 pl-9 pr-3 text-sm text-slate-900"
              />
            </div>
            <button
              type="submit"
              disabled={searching}
              className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {searching ? "Searching..." : "Search"}
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <fieldset>
              <legend className="text-xs font-semibold text-slate-600">Retrieval Mode</legend>
              <div className="mt-1.5 flex gap-3">
                {(["hybrid", "keyword", "semantic"] as const).map((m) => (
                  <label key={m} className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
                    <input
                      type="radio"
                      name="search_mode"
                      value={m}
                      checked={mode === m}
                      onChange={() => setMode(m)}
                      className="accent-slate-900"
                    />
                    <span className="capitalize">{m}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            <div>
              <label htmlFor="search-doc-filter" className="block text-xs font-semibold text-slate-600">
                Document Filter
              </label>
              <select
                id="search-doc-filter"
                value={documentId}
                onChange={(e) => setDocumentId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-800"
              >
                <option value="">All Documents</option>
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.original_filename}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="search-page-filter" className="block text-xs font-semibold text-slate-600">
                Page Number
              </label>
              <input
                id="search-page-filter"
                type="text"
                inputMode="numeric"
                value={pageFilter}
                onChange={(e) => setPageFilter(e.target.value.replace(/\D/g, ""))}
                placeholder="Any page"
                className="mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800"
              />
            </div>

            <div>
              <label htmlFor="search-date-filter" className="block text-xs font-semibold text-slate-600">
                Date / Year Filter
              </label>
              <input
                id="search-date-filter"
                type="text"
                value={dateFilter}
                onChange={(e) => setDateFilter(e.target.value)}
                placeholder="e.g., 2025 or March"
                className="mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800"
              />
            </div>
          </div>

          <div className="flex items-center gap-2">
            <input
              id="exact-phrase-chk"
              type="checkbox"
              checked={exactPhrase}
              onChange={(e) => setExactPhrase(e.target.checked)}
              className="accent-slate-900"
            />
            <label htmlFor="exact-phrase-chk" className="text-xs font-medium text-slate-700">
              Require exact phrase match
            </label>
          </div>
        </form>
      </search>

      {response && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>
              <strong>{response.total_hits}</strong> ranked passages in{" "}
              <span className="font-mono font-semibold text-slate-900">{response.retrieval_time_ms} ms</span> (mode:{" "}
              <span className="font-semibold uppercase">{response.mode}</span>)
            </span>
          </div>

          {response.results.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No matching passages found for this query and filter combination.
            </div>
          ) : (
            response.results.map((r, i) => (
              <article key={i} className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-400">#{i + 1}</span>
                    <span className="text-sm font-semibold text-slate-900">{r.document_name}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
                      Page {r.page_number}
                    </span>
                    {r.used_ocr && (
                      <span className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                        <ScanText className="h-3 w-3" aria-hidden="true" />
                        OCR
                      </span>
                    )}
                    {r.match_reasons.map((reason) => (
                      <span
                        key={reason}
                        className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-medium text-blue-800"
                      >
                        {reason}
                      </span>
                    ))}
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs text-slate-500">
                      Score: <strong className="text-slate-900">{r.hybrid_score}</strong> (KW {r.keyword_score} / Sem{" "}
                      {r.semantic_score})
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        onOpenViewer({
                          documentId: r.document_id,
                          documentName: r.document_name,
                          pageNumber: r.page_number,
                          highlightPassage: r.passage,
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-blue-700"
                    >
                      Open Source
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </div>
                </div>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-700">
                  {highlightText(r.passage, r.highlights)}
                </p>
              </article>
            ))
          )}
        </div>
      )}
    </div>
  );
};
