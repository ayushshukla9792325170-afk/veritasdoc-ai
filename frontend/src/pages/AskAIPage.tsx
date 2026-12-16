import React, { useState } from "react";
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Clock,
  Copy,
  Send,
  Sparkles,
} from "lucide-react";
import { api } from "../services/api";
import type { ChatAskResponse, ViewerTarget } from "../types";
import { CitationChip } from "../components/CitationChip";

interface AskAIPageProps {
  selectedCollectionId: string;
  onOpenViewer: (target: ViewerTarget) => void;
}

const SUGGESTED_QUESTIONS = [
  "What are the major findings across all uploaded reports?",
  "What is the total budget mentioned in the documents?",
  "Identify all important deadlines.",
  "Which documents mention financial irregularities?",
  "Are there contradictions between the reports?",
  "Compare the policies mentioned in different documents.",
  "What exceptions are mentioned in the contracts?",
  "List all numerical values related to project expenditure.",
];

interface ConversationTurn {
  id: string;
  question: string;
  response?: ChatAskResponse;
  streamingText?: string;
}

export const AskAIPage: React.FC<AskAIPageProps> = ({ selectedCollectionId, onOpenViewer }) => {
  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [asking, setAsking] = useState(false);
  const [expandedEvidence, setExpandedEvidence] = useState<Record<string, boolean>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [targetSeconds, setTargetSeconds] = useState(30);
  const [error, setError] = useState<string | null>(null);

  const submitQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed || !selectedCollectionId || asking) return;
    setError(null);
    setQuestion("");
    setAsking(true);

    const turnId = `${Date.now()}`;
    setTurns((prev) => [...prev, { id: turnId, question: trimmed, streamingText: "" }]);

    try {
      const res = await api.askQuestionStream(
        {
          collection_id: selectedCollectionId,
          question: trimmed,
          session_id: sessionId,
          response_time_target_seconds: targetSeconds,
        },
        (token) => {
          setTurns((prev) =>
            prev.map((t) => (t.id === turnId ? { ...t, streamingText: (t.streamingText || "") + token } : t))
          );
        }
      );
      setSessionId(res.session_id);
      setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, response: res } : t)));
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setAsking(false);
    }
  };

  const handleCopy = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Ask AI — Evidence-Grounded QA</h1>
          <p className="mt-1 text-sm text-slate-600">
            Ask cross-document questions with hybrid retrieval, follow-up support, and clickable page citations.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs">
          <Clock className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
          <label htmlFor="target-sec-input" className="text-slate-600">
            Demo Target (s):
          </label>
          <input
            id="target-sec-input"
            type="number"
            min={1}
            max={120}
            value={targetSeconds}
            onChange={(e) => setTargetSeconds(Number(e.target.value) || 30)}
            className="w-14 rounded border border-slate-200 px-1.5 py-0.5 font-mono text-xs text-slate-900"
          />
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Suggested Questions */}
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
          <Sparkles className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
          Suggested Investigation Questions
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {SUGGESTED_QUESTIONS.map((sq) => (
            <button
              key={sq}
              type="button"
              disabled={!selectedCollectionId || asking}
              onClick={() => submitQuestion(sq)}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-left text-xs font-medium text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800 disabled:opacity-50"
            >
              {sq}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation History */}
      <div className="space-y-4">
        {turns.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
            Ask a question below or pick a suggested query above. If evidence is missing, the system explicitly reports
            insufficient evidence instead of fabricating answers.
          </div>
        ) : (
          turns.map((turn) => {
            const resp = turn.response;
            const displayAnswer = resp?.answer || turn.streamingText || "Searching hybrid index...";
            const isExpanded = !!expandedEvidence[turn.id];

            return (
              <article key={turn.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
                <div className="border-b border-slate-100 pb-3">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-blue-700">Question</span>
                  <p className="mt-1 text-sm font-semibold text-slate-900">{turn.question}</p>
                </div>

                <div className="mt-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Grounded Answer
                    </span>
                    {resp && (
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium ${
                            resp.within_target
                              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                              : "border-amber-200 bg-amber-50 text-amber-800"
                          }`}
                        >
                          {resp.response_time_ms.toFixed(0)} ms (retrieval {resp.retrieval_time_ms.toFixed(0)} ms) • Target ≤{" "}
                          {resp.target_seconds}s
                        </span>
                        <button
                          type="button"
                          onClick={() => handleCopy(turn.id, displayAnswer)}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-600 hover:bg-slate-50"
                        >
                          {copiedId === turn.id ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
                          {copiedId === turn.id ? "Copied" : "Copy"}
                        </button>
                      </div>
                    )}
                  </div>

                  {resp?.insufficient_evidence && (
                    <div className="mt-3 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
                      <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                      No fabricating fallback: evidence threshold not met in uploaded collection.
                    </div>
                  )}

                  <div className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-slate-800">{displayAnswer}</div>

                  {/* Citations */}
                  {resp && resp.citations.length > 0 && (
                    <div className="mt-4 border-t border-slate-100 pt-3">
                      <p className="text-xs font-semibold text-slate-600">Source Citations ({resp.citations.length})</p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {resp.citations.map((c, idx) => (
                          <CitationChip
                            key={idx}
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
                    </div>
                  )}

                  {/* Expandable Evidence Passages */}
                  {resp && resp.evidence_passages.length > 0 && (
                    <div className="mt-3">
                      <button
                        type="button"
                        aria-expanded={isExpanded}
                        onClick={() => setExpandedEvidence((p) => ({ ...p, [turn.id]: !p[turn.id] }))}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-700 hover:underline"
                      >
                        {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                        {isExpanded ? "Hide" : "Inspect"} Supporting Evidence Passages ({resp.evidence_passages.length})
                      </button>

                      {isExpanded && (
                        <ul className="mt-3 space-y-2.5">
                          {resp.evidence_passages.map((ep, i) => (
                            <li key={i} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-semibold text-slate-800">
                                  {ep.document_name} — Page {ep.page_number}
                                </span>
                                <span className="font-mono text-[11px] text-slate-500">
                                  RRF {ep.hybrid_score} • BM25 {ep.keyword_score} • Sem {ep.semantic_score}
                                </span>
                              </div>
                              <p className="mt-1.5 leading-relaxed text-slate-600">{ep.passage}</p>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              </article>
            );
          })
        )}
      </div>

      {/* Input Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion(question);
        }}
        className="sticky bottom-4 rounded-xl border border-slate-300 bg-white p-3 shadow-lg"
      >
        <label htmlFor="ask-ai-input" className="visually-hidden">
          Ask a question across the document collection
        </label>
        <div className="flex items-center gap-3">
          <input
            id="ask-ai-input"
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing && !e.shiftKey) {
                e.preventDefault();
                submitQuestion(question);
              }
            }}
            placeholder={
              selectedCollectionId
                ? "Ask a question or follow-up across all uploaded documents..."
                : "Select a collection first..."
            }
            disabled={!selectedCollectionId || asking}
            className="flex-1 rounded-lg border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900"
          />
          <button
            type="submit"
            disabled={!selectedCollectionId || asking || !question.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            {asking ? "Analyzing..." : "Ask AI"}
          </button>
        </div>
      </form>
    </div>
  );
};
