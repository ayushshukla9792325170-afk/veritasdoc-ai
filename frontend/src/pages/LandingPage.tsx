import React from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileSearch,
  GitCompareArrows,
  Layers,
  ScanText,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Top Bar */}
      <header className="border-b border-slate-200 bg-white/95 backdrop-blur-xs">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <ShieldCheck className="h-5 w-5 text-blue-300" aria-hidden="true" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-slate-900">VeritasDoc AI</span>
              <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                PS3 Platform
              </span>
            </div>
          </div>
          <nav aria-label="Landing navigation" className="flex items-center gap-4">
            <Link to="/dashboard" className="text-sm font-medium text-slate-600 hover:text-slate-900">
              Dashboard
            </Link>
            <Link
              to="/documents"
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-slate-800"
            >
              Get Started
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </nav>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="border-b border-slate-200 bg-slate-50/70">
          <div className="mx-auto max-w-6xl px-6 py-20 lg:py-24">
            <div className="max-w-3xl">
              <div className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Evidence-Grounded Document Intelligence • 1,000+ Page Scale
              </div>
              <h1 className="mt-6 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
                Understand Thousands of Pages. Miss Nothing Important.
              </h1>
              <p className="mt-5 text-lg leading-relaxed text-slate-600">
                VeritasDoc AI ingests massive collections of contracts, financial audits, regulatory filings, and scanned
                reports—extracting structured facts, detecting cross-document contradictions, and generating traceable
                summaries where <strong>every statement links back to its exact document and page number</strong>.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-4">
                <Link
                  to="/documents"
                  className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-6 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
                >
                  Open Live Dashboard
                </Link>
              </div>
            </div>

            <div className="mt-14 grid gap-4 sm:grid-cols-3">
              {[
                { label: "Scale Tested", val: "1,000+ Pages", desc: "Parallel page-aware extraction & indexing" },
                { label: "Zero Fabrication", val: "100% Page Cited", desc: "Clickable PDF.js page provenance on claims" },
                { label: "Scanned Docs", val: "Built-in OCR", desc: "Automatic ONNX/Tesseract OCR on image pages" },
              ].map((item) => (
                <div key={item.label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{item.label}</p>
                  <p className="mt-1.5 font-mono text-xl font-bold text-slate-900">{item.val}</p>
                  <p className="mt-1 text-xs text-slate-600">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Key Features */}
        <section className="mx-auto max-w-6xl px-6 py-16">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">Built for High-Stakes Review</h2>
          <p className="mt-2 text-sm text-slate-600">
            Unlike naive chunk-and-summarize RAG tools that drop numbers, dates, and exceptions, VeritasDoc AI preserves
            complete documentary evidence.
          </p>

          <div className="mt-8 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {[
              {
                icon: Layers,
                title: "Hierarchical Map-Reduce Summarization",
                desc: "Summarizes individual pages, rolls up into document summaries, and synthesizes 9 collection views without losing facts.",
              },
              {
                icon: GitCompareArrows,
                title: "Cross-Document Contradiction Detection",
                desc: "Aligns budgets, dates, limits, and obligations across documents—flagging numerical discrepancies and direct contradictions.",
              },
              {
                icon: FileSearch,
                title: "Hybrid BM25 + Semantic Search",
                desc: "Combines exact keyword/ID matching with dense vector similarity via Reciprocal Rank Fusion and transparent match reasons.",
              },
              {
                icon: ScanText,
                title: "Page-Aware Extraction & OCR",
                desc: "Extracts text, tables, headings, and runs automatic OCR on scanned PDFs while preserving exact page provenance.",
              },
              {
                icon: CheckCircle2,
                title: "Clickable Source Citations",
                desc: "Click any citation chip to open the source document directly at the referenced page with passage highlighting.",
              },
              {
                icon: Cpu,
                title: "Measurable Baseline Comparison",
                desc: "Benchmarks fact retention, date/number preservation, and citation correctness against basic chunk-and-summarize.",
              },
            ].map(({ icon: Icon, title, desc }) => (
              <div key={title} className="rounded-xl border border-slate-200 bg-white p-6 shadow-2xs">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-900 text-blue-300">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-slate-900">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* How It Works */}
        <section className="border-t border-slate-200 bg-slate-50/70">
          <div className="mx-auto max-w-6xl px-6 py-16">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900">How the Pipeline Works</h2>
            <div className="mt-8 grid gap-4 md:grid-cols-4">
              {[
                { step: "01", title: "Parallel Ingestion", desc: "Upload PDFs (digital & scanned), DOCX, TXT, CSV into isolated collections." },
                { step: "02", title: "Extraction & OCR", desc: "Page-aware text, table parsing, and automatic OCR preserve page boundaries." },
                { step: "03", title: "Fact & Hybrid Index", desc: "Structured facts, BM25 full-text, and vector embeddings are indexed together." },
                { step: "04", title: "Verify & Interrogate", desc: "Review 9 summary views, inspect contradictions, and ask cited questions." },
              ].map((s) => (
                <div key={s.step} className="rounded-xl border border-slate-200 bg-white p-5">
                  <span className="font-mono text-xs font-bold text-blue-700">STEP {s.step}</span>
                  <h3 className="mt-2 text-sm font-semibold text-slate-900">{s.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{s.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};
