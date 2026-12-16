import React, { useEffect, useState } from "react";
import { BarChart3, Play } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import type { AnalyticsData, EvaluationRun } from "../types";

interface EvaluationPageProps {
  selectedCollectionId: string;
}

export const EvaluationPage: React.FC<EvaluationPageProps> = ({ selectedCollectionId }) => {
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [evalRun, setEvalRun] = useState<EvaluationRun | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const a = await api.getAnalytics(selectedCollectionId || undefined);
      setAnalytics(a);
      if (a.latest_evaluation) {
        setEvalRun(a.latest_evaluation);
      }
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  useEffect(() => {
    load();
  }, [selectedCollectionId]);

  const handleRunEval = async () => {
    if (!selectedCollectionId) return;
    try {
      setRunning(true);
      setError(null);
      const res = await api.runEvaluation(selectedCollectionId, "Live Collection Benchmark");
      setEvalRun(res);
      await load();
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setRunning(false);
    }
  };

  const chartData = evalRun
    ? [
        {
          metric: "Fact Retention",
          Baseline: Number(evalRun.baseline_metrics.fact_retention_rate || 0),
          Proposed: Number(evalRun.proposed_metrics.fact_retention_rate || 0),
        },
        {
          metric: "Numerical Facts",
          Baseline: Number(evalRun.baseline_metrics.numerical_fact_retention || 0),
          Proposed: Number(evalRun.proposed_metrics.numerical_fact_retention || 0),
        },
        {
          metric: "Dates",
          Baseline: Number(evalRun.baseline_metrics.date_retention || 0),
          Proposed: Number(evalRun.proposed_metrics.date_retention || 0),
        },
        {
          metric: "Exceptions",
          Baseline: Number(evalRun.baseline_metrics.exception_retention || 0),
          Proposed: Number(evalRun.proposed_metrics.exception_retention || 0),
        },
        {
          metric: "Citation Coverage",
          Baseline: Number(evalRun.baseline_metrics.citation_coverage || 0),
          Proposed: Number(evalRun.proposed_metrics.citation_coverage || 0),
        },
        {
          metric: "Citation Accuracy",
          Baseline: Number(evalRun.baseline_metrics.citation_correctness || 0),
          Proposed: Number(evalRun.proposed_metrics.citation_correctness || 0),
        },
        {
          metric: "Answer Accuracy",
          Baseline: Number(evalRun.baseline_metrics.answer_accuracy || 0),
          Proposed: Number(evalRun.proposed_metrics.answer_accuracy || 0),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Performance &amp; Baseline Evaluation</h1>
          <p className="mt-1 text-sm text-slate-600">
            Live comparison between the Basic Chunk-and-Summarize Baseline and the Proposed Page-Aware System.
          </p>
        </div>

        <button
          type="button"
          disabled={!selectedCollectionId || running}
          onClick={handleRunEval}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <Play className="h-4 w-4" aria-hidden="true" />
          {running ? "Running Benchmark..." : "Run Baseline vs Proposed Evaluation"}
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Real System Telemetry */}
      {analytics && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Pages Processed</p>
            <p className="mt-1 font-mono text-xl font-bold text-slate-900">{analytics.total_pages.toLocaleString()}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Avg Doc Processing</p>
            <p className="mt-1 font-mono text-xl font-bold text-slate-900">
              {Math.round(analytics.avg_processing_time_ms)} ms
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Avg OCR Time</p>
            <p className="mt-1 font-mono text-xl font-bold text-slate-900">{Math.round(analytics.avg_ocr_time_ms)} ms</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Avg QA Response</p>
            <p className="mt-1 font-mono text-xl font-bold text-slate-900">
              {Math.round(analytics.avg_query_response_ms)} ms
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Retrieval Latency</p>
            <p className="mt-1 font-mono text-xl font-bold text-slate-900">
              {Math.round(analytics.avg_retrieval_latency_ms)} ms
            </p>
          </div>
        </div>
      )}

      {!evalRun ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          Click <strong>Run Baseline vs Proposed Evaluation</strong> to execute both pipelines on the active collection
          and calculate real retention, citation, contradiction, and accuracy metrics.
        </div>
      ) : (
        <>
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-2xs">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
                  <BarChart3 className="h-5 w-5 text-blue-700" aria-hidden="true" />
                  Baseline vs Proposed Retention &amp; Citation Metrics ({evalRun.total_pages} pages)
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Calculated directly from executed pipeline outputs on {evalRun.dataset_name}.
                </p>
              </div>
            </div>

            <div className="mt-5 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: "#475569" }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Baseline" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Proposed" fill="#0f172a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Metrics Comparison Table */}
          <div tabIndex={0} role="region" aria-label="Evaluation comparison table" className="table-wrapper rounded-xl border border-slate-200 bg-white">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="visually-hidden">Detailed comparison of Baseline and Proposed pipeline metrics</caption>
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th scope="col" className="px-4 py-3">Metric</th>
                  <th scope="col" className="px-4 py-3">Baseline (Chunk &amp; Summarize)</th>
                  <th scope="col" className="px-4 py-3">Proposed (PS3 System)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-xs">
                {[
                  ["Fact Retention Rate", "fact_retention_rate", "%"],
                  ["Numerical Fact Retention", "numerical_fact_retention", "%"],
                  ["Date Retention", "date_retention", "%"],
                  ["Exception Retention", "exception_retention", "%"],
                  ["Citation Coverage", "citation_coverage", "%"],
                  ["Citation Correctness", "citation_correctness", "%"],
                  ["Contradiction Precision", "contradiction_precision", "%"],
                  ["Contradiction Recall", "contradiction_recall", "%"],
                  ["Answer Accuracy", "answer_accuracy", "%"],
                  ["Execution Time", "execution_time_ms", " ms"],
                ].map(([label, key, unit]) => (
                  <tr key={key}>
                    <th scope="row" className="px-4 py-3 font-sans font-medium text-slate-800">
                      {label}
                    </th>
                    <td className="px-4 py-3 text-slate-600">
                      {evalRun.baseline_metrics[key]}
                      {unit}
                    </td>
                    <td className="px-4 py-3 font-bold text-slate-900">
                      {evalRun.proposed_metrics[key]}
                      {unit}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Per-Question Comparison */}
          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <h2 className="text-base font-bold text-slate-900">Per-Question Groundedness Comparison</h2>
            <div className="mt-4 space-y-4">
              {evalRun.per_question_results.map((q, idx) => (
                <div key={idx} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-900">{q.question}</p>
                    <span className="font-mono text-xs text-slate-600">
                      Proposed Hit: <strong>{q.proposed_hit}%</strong> ({q.proposed_citations_count} citations,{" "}
                      {Math.round(q.proposed_latency_ms)} ms) vs Baseline: {q.baseline_hit}%
                    </span>
                  </div>
                  <div className="mt-3 grid gap-3 md:grid-cols-2 text-xs">
                    <div className="rounded bg-slate-50 p-3">
                      <p className="font-semibold text-slate-500">Baseline Answer (No Citations)</p>
                      <p className="mt-1 text-slate-700">{q.baseline_answer}</p>
                    </div>
                    <div className="rounded bg-blue-50/50 p-3">
                      <p className="font-semibold text-blue-800">Proposed Answer (Page Cited)</p>
                      <p className="mt-1 text-slate-800">{q.proposed_answer}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
};
