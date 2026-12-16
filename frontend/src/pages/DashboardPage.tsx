import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileCheck2,
  FileStack,
  Layers,
  ScanText,
  Sparkles,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import type { AnalyticsData } from "../types";
import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";

interface DashboardPageProps {
  selectedCollectionId: string;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ selectedCollectionId }) => {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await api.getAnalytics(selectedCollectionId || undefined);
      setData(res);
      setError(null);
    } catch (err) {
      setError(String((err as Error).message));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [selectedCollectionId]);

  const perfChartData = data
    ? [
        { metric: "Avg Doc Process (ms)", value: Math.round(data.avg_processing_time_ms) },
        { metric: "Avg OCR (ms)", value: Math.round(data.avg_ocr_time_ms) },
        { metric: "Avg QA Response (ms)", value: Math.round(data.avg_query_response_ms) },
        { metric: "Hybrid Retrieval (ms)", value: Math.round(data.avg_retrieval_latency_ms) },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Intelligence Dashboard</h1>
          <p className="mt-1 text-sm text-slate-600">
            Live database telemetry across ingested documents, extracted facts, and contradiction checks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-mono text-xs text-slate-700">
            LLM: {data?.llm_provider || "loading..."}
          </span>
          <Link
            to="/documents"
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800"
          >
            Upload Documents
          </Link>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading platform metrics...
        </div>
      ) : data ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <StatCard
              label="Uploaded Docs"
              value={data.total_documents}
              sublabel={`${data.total_collections} collections`}
              icon={<FileStack className="h-5 w-5" />}
              accent="navy"
            />
            <StatCard
              label="Processed Pages"
              value={data.total_pages.toLocaleString()}
              sublabel={`${data.total_ocr_pages} OCR pages`}
              icon={<Layers className="h-5 w-5" />}
              accent="blue"
            />
            <StatCard
              label="Indexed Docs"
              value={data.indexed_documents}
              sublabel={`${data.failed_documents} failed`}
              icon={<FileCheck2 className="h-5 w-5" />}
              accent="emerald"
            />
            <StatCard
              label="Processing Jobs"
              value={data.active_jobs}
              sublabel={`${data.completed_jobs} completed`}
              icon={<Activity className="h-5 w-5" />}
              accent="amber"
            />
            <StatCard
              label="Extracted Facts"
              value={data.total_facts.toLocaleString()}
              sublabel="Page-anchored facts"
              icon={<Sparkles className="h-5 w-5" />}
              accent="blue"
            />
            <StatCard
              label="Contradictions"
              value={data.total_contradictions}
              sublabel={`${data.citation_coverage_pct}% citation coverage`}
              icon={<AlertTriangle className="h-5 w-5" />}
              accent={data.total_contradictions > 0 ? "rose" : "emerald"}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Processing Performance */}
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-7">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Measured Processing &amp; Query Latency</h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Actual measured timings in milliseconds (QA target: ≤ {data.qa_target_seconds}s)
                  </p>
                </div>
                <Clock className="h-4 w-4 text-slate-400" aria-hidden="true" />
              </div>

              <div className="mt-5 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={perfChartData} margin={{ top: 10, right: 16, left: 0, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="metric" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#0f172a" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            {/* Recent Activity */}
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-5">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">Recent Background Jobs</h2>
                <ScanText className="h-4 w-4 text-slate-400" aria-hidden="true" />
              </div>

              {data.recent_activity.length === 0 ? (
                <div className="mt-6 rounded-lg border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                  No jobs recorded yet. Upload documents to start parallel ingestion.
                </div>
              ) : (
                <ul className="mt-4 divide-y divide-slate-100">
                  {data.recent_activity.slice(0, 7).map((job) => (
                    <li key={job.id} className="flex items-center justify-between gap-3 py-3">
                      <div className="min-w-0">
                        <p className="truncate text-xs font-semibold text-slate-800">{job.stage}</p>
                        <p className="font-mono text-[11px] text-slate-500">
                          {job.job_type} • {Math.round(job.duration_ms)} ms
                        </p>
                      </div>
                      <StatusBadge
                        status={
                          job.status === "completed"
                            ? "Completed"
                            : job.status === "failed"
                            ? "Failed"
                            : "Indexing"
                        }
                      />
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          {data.latest_evaluation && (
            <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-2xs">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                  <h2 className="text-base font-semibold text-slate-900">
                    Latest Baseline vs Proposed Evaluation ({data.latest_evaluation.total_pages} pages)
                  </h2>
                </div>
                <Link to="/evaluation" className="text-xs font-semibold text-blue-700 hover:underline">
                  View Full Benchmark →
                </Link>
              </div>
              <div className="mt-4 grid gap-4 sm:grid-cols-4">
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Fact Retention</p>
                  <p className="mt-1 font-mono text-sm font-semibold text-slate-900">
                    {data.latest_evaluation.proposed_metrics.fact_retention_rate}% vs{" "}
                    <span className="text-slate-500">{data.latest_evaluation.baseline_metrics.fact_retention_rate}%</span>
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Numerical Retention</p>
                  <p className="mt-1 font-mono text-sm font-semibold text-slate-900">
                    {data.latest_evaluation.proposed_metrics.numerical_fact_retention}% vs{" "}
                    <span className="text-slate-500">
                      {data.latest_evaluation.baseline_metrics.numerical_fact_retention}%
                    </span>
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Citation Coverage</p>
                  <p className="mt-1 font-mono text-sm font-semibold text-slate-900">
                    {data.latest_evaluation.proposed_metrics.citation_coverage}% vs{" "}
                    <span className="text-slate-500">{data.latest_evaluation.baseline_metrics.citation_coverage}%</span>
                  </p>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <p className="text-xs text-slate-500">Answer Accuracy</p>
                  <p className="mt-1 font-mono text-sm font-semibold text-slate-900">
                    {data.latest_evaluation.proposed_metrics.answer_accuracy}% vs{" "}
                    <span className="text-slate-500">{data.latest_evaluation.baseline_metrics.answer_accuracy}%</span>
                  </p>
                </div>
              </div>
            </section>
          )}
        </>
      ) : null}
    </div>
  );
};
