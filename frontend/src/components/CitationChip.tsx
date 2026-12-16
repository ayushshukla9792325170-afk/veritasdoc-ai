import React from "react";
import { FileText } from "lucide-react";

interface CitationChipProps {
  documentId: string;
  documentName: string;
  pageNumber: number;
  passage?: string;
  onOpen: (docId: string, docName: string, pageNum: number, passage?: string) => void;
}

export const CitationChip: React.FC<CitationChipProps> = ({
  documentId,
  documentName,
  pageNumber,
  passage,
  onOpen,
}) => {
  return (
    <button
      type="button"
      onClick={() => onOpen(documentId, documentName, pageNumber, passage)}
      className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800"
    >
      <FileText className="h-3 w-3 text-blue-700" aria-hidden="true" />
      <span className="max-w-[180px] truncate">{documentName}</span>
      <span className="font-mono text-[11px] font-semibold text-blue-800">p.{pageNumber}</span>
    </button>
  );
};
