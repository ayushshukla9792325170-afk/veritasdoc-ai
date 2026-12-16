export interface Collection {
  id: string;
  name: string;
  description: string;
  document_count: number;
  total_pages: number;
  completed_documents: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentPage {
  id: string;
  document_id: string;
  page_number: number;
  section_title: string;
  text_content: string;
  tables_json: Array<{
    table_index: number;
    headers: string[];
    rows: string[][];
    row_count: number;
  }>;
  entities_json: Record<string, string[]>;
  is_duplicate_page: boolean;
  used_ocr: boolean;
  ocr_confidence: number;
  char_count: number;
  page_summary: string;
}

export interface DocumentItem {
  id: string;
  collection_id: string;
  filename: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  file_hash: string;
  status: "Uploaded" | "Extracting" | "OCR Processing" | "Indexing" | "Summarizing" | "Completed" | "Failed" | string;
  progress_pct: number;
  page_count: number;
  ocr_pages_count: number;
  duplicate_of_id: string | null;
  error_message: string | null;
  doc_metadata: Record<string, unknown>;
  processing_time_ms: number;
  ocr_time_ms: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentItem {
  pages: DocumentPage[];
}

export interface CitationRef {
  document_id: string;
  document_name: string;
  page_number: number;
  passage: string;
  score?: number;
}

export interface SearchResultItem {
  document_id: string;
  document_name: string;
  page_number: number;
  section_title: string;
  passage: string;
  highlights: string[];
  hybrid_score: number;
  keyword_score: number;
  semantic_score: number;
  keyword_rank: number | null;
  semantic_rank: number | null;
  match_reasons: string[];
  used_ocr: boolean;
}

export interface SearchResponse {
  query: string;
  mode: string;
  total_hits: number;
  retrieval_time_ms: number;
  results: SearchResultItem[];
}

export interface SummaryClaim {
  text: string;
  claim_type: "fact" | "interpretation" | "assumption" | "missing_info" | string;
  category: string;
  citations: CitationRef[];
}

export interface SummaryView {
  summary_type: string;
  title: string;
  claims: SummaryClaim[];
  markdown_content: string;
  generation_time_ms: number;
  provider_used: string;
}

export interface CollectionSummaries {
  collection_id: string;
  views: Record<string, SummaryView>;
  document_summaries: Array<{
    document_id: string;
    document_name: string;
    page_count: number;
    ocr_pages_count: number;
    claims: SummaryClaim[];
    markdown: string;
  }>;
  total_generation_time_ms: number;
}

export interface ChatAskResponse {
  session_id: string;
  message_id: string;
  question: string;
  answer: string;
  citations: CitationRef[];
  evidence_passages: SearchResultItem[];
  response_time_ms: number;
  retrieval_time_ms: number;
  target_seconds: number;
  within_target: boolean;
  insufficient_evidence: boolean;
  provider_used: string;
}

export interface Contradiction {
  id: string;
  collection_id: string;
  category: string;
  severity: "high" | "medium" | "low" | string;
  topic: string;
  statement_summary: string;
  explanation: string;
  doc_a_id: string;
  doc_a_name: string;
  doc_a_page: number;
  doc_a_value: string;
  doc_a_passage: string;
  doc_b_id: string;
  doc_b_name: string;
  doc_b_page: number;
  doc_b_value: string;
  doc_b_passage: string;
  review_status: "Needs Review" | "Confirmed" | "Dismissed" | string;
  review_notes: string;
  created_at: string;
  updated_at: string;
}

export interface ExtractedFact {
  id: string;
  collection_id: string;
  document_id: string;
  document_name: string;
  page_number: number;
  fact_type: string;
  subject: string;
  metric_key: string;
  value_text: string;
  normalized_value: number | null;
  unit: string;
  context_period: string;
  version_label: string;
  source_passage: string;
  confidence: number;
  created_at: string;
}

export interface EvaluationRun {
  id: string;
  collection_id: string;
  dataset_name: string;
  total_pages: number;
  baseline_metrics: Record<string, number | string>;
  proposed_metrics: Record<string, number | string>;
  per_question_results: Array<{
    question: string;
    expected_keywords: string[];
    baseline_answer: string;
    proposed_answer: string;
    proposed_citations_count: number;
    proposed_latency_ms: number;
    baseline_hit: number;
    proposed_hit: number;
  }>;
  created_at: string;
}

export interface AnalyticsData {
  total_collections: number;
  total_documents: number;
  indexed_documents: number;
  failed_documents: number;
  total_pages: number;
  total_ocr_pages: number;
  total_facts: number;
  total_contradictions: number;
  active_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  avg_processing_time_ms: number;
  avg_ocr_time_ms: number;
  avg_query_response_ms: number;
  avg_retrieval_latency_ms: number;
  citation_coverage_pct: number;
  qa_target_seconds: number;
  llm_provider: string;
  recent_activity: Array<{
    id: string;
    job_type: string;
    status: string;
    stage: string;
    progress_pct: number;
    duration_ms: number;
    created_at: string | null;
  }>;
  latest_evaluation: EvaluationRun | null;
}

export interface ViewerTarget {
  documentId: string;
  documentName: string;
  pageNumber: number;
  highlightPassage?: string;
}
