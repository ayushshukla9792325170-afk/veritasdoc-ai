import React, { useEffect, useRef, useState } from "react";
import * as pdfjsLib from "pdfjs-dist";
import { ChevronLeft, ChevronRight, FileText, ScanText, Table as TableIcon, X, ZoomIn, ZoomOut } from "lucide-react";
import { api } from "../services/api";
import type { DocumentDetail, DocumentPage, ViewerTarget } from "../types";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url
).toString();

interface PdfViewerModalProps {
  target: ViewerTarget | null;
  onClose: () => void;
}

export const PdfViewerModal: React.FC<PdfViewerModalProps> = ({ target, onClose }) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [docDetail, setDocDetail] = useState<DocumentDetail | null>(null);
  const [pageNum, setPageNum] = useState(1);
  const [scale, setScale] = useState(1.15);
  const [pdfDoc, setPdfDoc] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (target) {
      if (!dlg.open) dlg.showModal();
      setPageNum(target.pageNumber || 1);
      setPdfError(null);
      setLoading(true);

      api
        .getDocument(target.documentId)
        .then((detail) => {
          setDocDetail(detail);
          if (detail.file_type.toLowerCase() === ".pdf") {
            const url = api.getDocumentFileUrl(target.documentId);
            return pdfjsLib
              .getDocument(url)
              .promise.then((loaded) => {
                setPdfDoc(loaded);
              })
              .catch((err) => {
                setPdfDoc(null);
                setPdfError(String(err?.message || "Unable to render PDF canvas; showing extracted page text."));
              });
          } else {
            setPdfDoc(null);
          }
        })
        .catch((err) => {
          setPdfError(String(err?.message || "Failed to load document."));
        })
        .finally(() => setLoading(false));
    } else if (dlg.open) {
      dlg.close();
      setPdfDoc(null);
      setDocDetail(null);
    }
  }, [target]);

  useEffect(() => {
    if (!pdfDoc || !canvasRef.current) return;
    let cancelled = false;
    const safePage = Math.max(1, Math.min(pageNum, pdfDoc.numPages));

    pdfDoc.getPage(safePage).then((page) => {
      if (cancelled || !canvasRef.current) return;
      const viewport = page.getViewport({ scale });
      const canvas = canvasRef.current;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      canvas.height = viewport.height;
      canvas.width = viewport.width;
      page.render({ canvasContext: ctx, viewport });
    });

    return () => {
      cancelled = true;
    };
  }, [pdfDoc, pageNum, scale]);

  const currentPageObj: DocumentPage | undefined = docDetail?.pages.find((p) => p.page_number === pageNum);
  const totalPages = pdfDoc?.numPages || docDetail?.page_count || 1;

  const renderHighlightedText = (text: string, snippet?: string) => {
    if (!snippet || snippet.length < 12) return text;
    const clean = snippet.replace(/^\.\.\.|\.\.\.$/g, "").trim();
    const probe = clean.slice(0, Math.min(80, clean.length));
    const idx = text.toLowerCase().indexOf(probe.toLowerCase());
    if (idx === -1) return text;
    return (
      <>
        {text.slice(0, idx)}
        <mark className="rounded bg-amber-200 px-0.5 text-slate-900">{text.slice(idx, idx + probe.length)}</mark>
        {text.slice(idx + probe.length)}
      </>
    );
  };

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="source-viewer-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      className="m-auto h-[90vh] w-[95vw] max-w-6xl rounded-2xl border border-slate-200 bg-white p-0 text-slate-900 shadow-2xl"
    >
      {target && (
        <div className="flex h-full flex-col">
          {/* Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-900 px-5 py-3.5 text-white">
            <div className="flex items-center gap-3">
              <FileText className="h-5 w-5 text-blue-300" aria-hidden="true" />
              <div>
                <h1 id="source-viewer-title" className="text-sm font-semibold">
                  {target.documentName}
                </h1>
                <p className="font-mono text-xs text-slate-300">
                  Page {pageNum} of {totalPages}
                  {currentPageObj?.section_title ? ` • ${currentPageObj.section_title}` : ""}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <div className="flex items-center rounded-lg border border-slate-700 bg-slate-800 px-1 py-0.5">
                <button
                  type="button"
                  onClick={() => setPageNum((p) => Math.max(1, p - 1))}
                  disabled={pageNum <= 1}
                  aria-label="Previous page"
                  className="rounded p-1.5 text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <span className="px-2 font-mono text-xs">
                  {pageNum} / {totalPages}
                </span>
                <button
                  type="button"
                  onClick={() => setPageNum((p) => Math.min(totalPages, p + 1))}
                  disabled={pageNum >= totalPages}
                  aria-label="Next page"
                  className="rounded p-1.5 text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>

              {pdfDoc && (
                <div className="flex items-center rounded-lg border border-slate-700 bg-slate-800 px-1 py-0.5">
                  <button
                    type="button"
                    onClick={() => setScale((s) => Math.max(0.6, +(s - 0.15).toFixed(2)))}
                    aria-label="Zoom out"
                    className="rounded p-1.5 text-slate-200 hover:bg-slate-700"
                  >
                    <ZoomOut className="h-4 w-4" />
                  </button>
                  <span className="px-2 font-mono text-xs">{Math.round(scale * 100)}%</span>
                  <button
                    type="button"
                    onClick={() => setScale((s) => Math.min(2.2, +(s + 0.15).toFixed(2)))}
                    aria-label="Zoom in"
                    className="rounded p-1.5 text-slate-200 hover:bg-slate-700"
                  >
                    <ZoomIn className="h-4 w-4" />
                  </button>
                </div>
              )}

              <button
                type="button"
                onClick={onClose}
                autoFocus
                aria-label="Close source viewer"
                className="rounded-lg border border-slate-700 bg-slate-800 p-2 text-slate-200 hover:bg-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Body: Split PDF canvas + Extracted Page Provenance */}
          <div className="grid flex-1 grid-cols-1 overflow-hidden lg:grid-cols-12">
            <div className="overflow-auto border-b border-slate-200 bg-slate-100 p-4 lg:col-span-7 lg:border-b-0 lg:border-r">
              {loading ? (
                <div className="flex h-full items-center justify-center text-sm text-slate-500">
                  Loading source document...
                </div>
              ) : pdfDoc ? (
                <div className="flex justify-center">
                  <canvas ref={canvasRef} className="rounded border border-slate-300 bg-white shadow-sm" />
                </div>
              ) : (
                <div className="rounded-xl border border-slate-200 bg-white p-6">
                  {pdfError && (
                    <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{pdfError}</p>
                  )}
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Page {pageNum} Source Content
                  </h2>
                  <pre className="mt-3 whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">
                    {currentPageObj?.text_content || "No text available on this page."}
                  </pre>
                </div>
              )}
            </div>

            <div className="flex flex-col overflow-auto bg-white p-5 lg:col-span-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Extracted Page Text &amp; Provenance
                </h2>
                <div className="flex items-center gap-2">
                  {currentPageObj?.used_ocr && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 border border-amber-200">
                      <ScanText className="h-3 w-3" aria-hidden="true" />
                      OCR ({Math.round((currentPageObj.ocr_confidence || 0) * 100)}%)
                    </span>
                  )}
                  {currentPageObj && currentPageObj.tables_json?.length > 0 && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-800 border border-blue-200">
                      <TableIcon className="h-3 w-3" aria-hidden="true" />
                      {currentPageObj.tables_json.length} table(s)
                    </span>
                  )}
                </div>
              </div>

              {target.highlightPassage && (
                <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50/70 p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-amber-800">Cited Passage</p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-800">{target.highlightPassage}</p>
                </div>
              )}

              <div className="flex-1 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-800 whitespace-pre-wrap">
                {currentPageObj
                  ? renderHighlightedText(currentPageObj.text_content || "", target.highlightPassage)
                  : "Loading extracted page text..."}
              </div>
            </div>
          </div>
        </div>
      )}
    </dialog>
  );
};
