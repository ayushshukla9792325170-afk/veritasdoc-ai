import React, { useEffect, useRef, useState } from "react";
import {
  Eye,
  FolderPlus,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { api } from "../services/api";
import type { Collection, DocumentItem, ViewerTarget } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface DocumentsPageProps {
  collections: Collection[];
  selectedCollectionId: string;
  onSelectCollection: (id: string) => void;
  onCollectionsChanged: () => void;
  onOpenViewer: (target: ViewerTarget) => void;
}

export const DocumentsPage: React.FC<DocumentsPageProps> = ({
  collections,
  selectedCollectionId,
  onSelectCollection,
  onCollectionsChanged,
  onOpenViewer,
}) => {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [newColName, setNewColName] = useState("");
  const [newColDesc, setNewColDesc] = useState("");

  const fileInputRef = useRef<HTMLInputElement>(null);
  const createDialogRef = useRef<HTMLDialogElement>(null);

  const loadDocs = async () => {
    try {
      const list = await api.listDocuments({
        collection_id: selectedCollectionId || undefined,
        status: statusFilter || undefined,
        q: searchTerm || undefined,
      });
      setDocs(list);
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  useEffect(() => {
    loadDocs();
  }, [selectedCollectionId, statusFilter, searchTerm]);

  // Poll while any document is actively processing
  useEffect(() => {
    const hasActive = docs.some((d) => !["Completed", "Failed"].includes(d.status));
    if (!hasActive) return;
    const t = setInterval(() => {
      loadDocs();
      onCollectionsChanged();
    }, 1500);
    return () => clearInterval(t);
  }, [docs]);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setError(null);
    let targetColId = selectedCollectionId;

    try {
      setUploading(true);
      if (!targetColId) {
        const created = await api.createCollection("Default Analysis Collection", "Auto-created document workspace");
        targetColId = created.id;
        onCollectionsChanged();
        onSelectCollection(created.id);
      }
      await api.uploadDocuments(targetColId, Array.from(fileList));
      await loadDocs();
      onCollectionsChanged();
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleCreateCollection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newColName.trim()) return;
    try {
      const col = await api.createCollection(newColName.trim(), newColDesc.trim());
      setNewColName("");
      setNewColDesc("");
      createDialogRef.current?.close();
      onCollectionsChanged();
      onSelectCollection(col.id);
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const handleReprocess = async (id: string) => {
    try {
      await api.reprocessDocument(id);
      await loadDocs();
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteDocument(id);
      await loadDocs();
      onCollectionsChanged();
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const totalPages = docs.reduce((acc, d) => acc + (d.page_count || 0), 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Document Management</h1>
          <p className="mt-1 text-sm text-slate-600">
            Ingest PDFs (digital &amp; scanned), DOCX, TXT, and CSV files in parallel with page-level tracking.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => createDialogRef.current?.showModal()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
          >
            <FolderPlus className="h-4 w-4" aria-hidden="true" />
            New Collection
          </button>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800"
          >
            <UploadCloud className="h-4 w-4" aria-hidden="true" />
            Upload Files
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Drag and Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
          dragActive ? "border-blue-600 bg-blue-50/70" : "border-slate-300 bg-white"
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt,.csv"
          onChange={(e) => handleFiles(e.target.files)}
          className="visually-hidden"
          id="doc-upload-input"
        />
        <UploadCloud className="mx-auto h-9 w-9 text-slate-400" aria-hidden="true" />
        <p className="mt-3 text-sm font-medium text-slate-800">
          {uploading ? "Uploading & queuing parallel workers..." : "Drag and drop multiple documents here"}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Supports PDF (text &amp; scanned OCR), DOCX, TXT, and CSV • Active collection:{" "}
          <span className="font-semibold text-slate-700">
            {collections.find((c) => c.id === selectedCollectionId)?.name || "Auto-create"}
          </span>
        </p>
        <label
          htmlFor="doc-upload-input"
          className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
        >
          Browse Files
        </label>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <search className="flex flex-1 flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] flex-1">
            <label htmlFor="doc-search" className="visually-hidden">
              Filter documents by filename
            </label>
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden="true" />
            <input
              id="doc-search"
              type="search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search uploaded filenames..."
              className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm text-slate-800"
            />
          </div>
          <div>
            <label htmlFor="doc-status-filter" className="visually-hidden">
              Filter by processing status
            </label>
            <select
              id="doc-status-filter"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
            >
              <option value="">All Statuses</option>
              <option value="Uploaded">Uploaded</option>
              <option value="Extracting">Extracting</option>
              <option value="OCR Processing">OCR Processing</option>
              <option value="Indexing">Indexing</option>
              <option value="Summarizing">Summarizing</option>
              <option value="Completed">Completed</option>
              <option value="Failed">Failed</option>
            </select>
          </div>
        </search>
        <div className="font-mono text-xs text-slate-600">
          {docs.length} docs • {totalPages.toLocaleString()} total pages
        </div>
      </div>

      {/* Responsive Semantic Table */}
      <div
        tabIndex={0}
        role="region"
        aria-label="Uploaded documents table"
        className="table-wrapper rounded-xl border border-slate-200 bg-white shadow-2xs"
      >
        <table className="w-full border-collapse text-left text-sm">
          <caption className="visually-hidden">Documents in selected collection with processing status and page count</caption>
          <thead className="sticky top-0 z-10 border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th scope="col" className="px-4 py-3">Document</th>
              <th scope="col" className="px-4 py-3">Status</th>
              <th scope="col" className="px-4 py-3">Progress</th>
              <th scope="col" className="px-4 py-3">Pages</th>
              <th scope="col" className="px-4 py-3">OCR</th>
              <th scope="col" className="px-4 py-3">Time</th>
              <th scope="col" className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {docs.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-500">
                  No documents found in this collection. Upload files above or run the demo dataset loader.
                </td>
              </tr>
            ) : (
              docs.map((doc) => (
                <tr key={doc.id} className="hover:bg-slate-50/80">
                  <th scope="row" className="px-4 py-3 font-medium text-slate-900">
                    <div className="flex items-center gap-2">
                      <span className="max-w-[260px] truncate">{doc.original_filename}</span>
                      {doc.duplicate_of_id && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                          Duplicate
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] font-normal text-slate-400">
                      {doc.file_type.toUpperCase()} • {(doc.file_size_bytes / 1024).toFixed(1)} KB
                    </div>
                    {doc.error_message && (
                      <p className="mt-1 text-xs font-normal text-rose-700">{doc.error_message}</p>
                    )}
                  </th>
                  <td className="px-4 py-3">
                    <StatusBadge status={doc.status} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={`h-full transition-all ${
                            doc.status === "Failed" ? "bg-rose-500" : "bg-slate-900"
                          }`}
                          style={{ width: `${Math.min(100, Math.round(doc.progress_pct || 0))}%` }}
                        />
                      </div>
                      <span className="font-mono text-xs text-slate-600">{Math.round(doc.progress_pct || 0)}%</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-700">{doc.page_count}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-700">{doc.ocr_pages_count}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">
                    {doc.processing_time_ms ? `${Math.round(doc.processing_time_ms)} ms` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          onOpenViewer({
                            documentId: doc.id,
                            documentName: doc.original_filename,
                            pageNumber: 1,
                          })
                        }
                        aria-label={`View ${doc.original_filename}`}
                        className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      >
                        <Eye className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReprocess(doc.id)}
                        aria-label={`Reprocess ${doc.original_filename}`}
                        className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      >
                        <RefreshCw className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(doc.id)}
                        aria-label={`Delete ${doc.original_filename}`}
                        className="rounded-lg border border-slate-200 p-1.5 text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Native Modal <dialog> for New Collection */}
      <dialog
        ref={createDialogRef}
        aria-labelledby="new-col-title"
        className="m-auto w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl"
      >
        <h1 id="new-col-title" className="text-lg font-bold text-slate-900">
          Create Document Collection
        </h1>
        <form onSubmit={handleCreateCollection} className="mt-4 space-y-4">
          <div>
            <label htmlFor="col-name-input" className="block text-xs font-semibold text-slate-700">
              Collection Name *
            </label>
            <input
              id="col-name-input"
              type="text"
              required
              autoFocus
              value={newColName}
              onChange={(e) => setNewColName(e.target.value)}
              placeholder="e.g., FY2025 Audit & Regulatory Filings"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="col-desc-input" className="block text-xs font-semibold text-slate-700">
              Description
            </label>
            <textarea
              id="col-desc-input"
              rows={3}
              value={newColDesc}
              onChange={(e) => setNewColDesc(e.target.value)}
              placeholder="Optional scope notes for cross-document analysis..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => createDialogRef.current?.close()}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Create Collection
            </button>
          </div>
        </form>
      </dialog>
    </div>
  );
};
