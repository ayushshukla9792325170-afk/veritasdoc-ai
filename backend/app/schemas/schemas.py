from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CollectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)


class CollectionOut(BaseModel):
    id: str
    name: str
    description: str
    document_count: int = 0
    total_pages: int = 0
    completed_documents: int = 0
    created_at: datetime
    updated_at: datetime


class DocumentPageOut(BaseModel):
    id: str
    document_id: str
    page_number: int
    section_title: str
    text_content: str
    tables_json: List[Any] = []
    entities_json: Dict[str, Any] = {}
    is_duplicate_page: bool = False
    used_ocr: bool = False
    ocr_confidence: float = 0.0
    char_count: int = 0
    page_summary: str = ""


class DocumentOut(BaseModel):
    id: str
    collection_id: str
    filename: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    file_hash: str
    status: str
    progress_pct: float
    page_count: int
    ocr_pages_count: int
    duplicate_of_id: Optional[str] = None
    error_message: Optional[str] = None
    doc_metadata: Dict[str, Any] = {}
    processing_time_ms: float = 0.0
    ocr_time_ms: float = 0.0
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    pages: List[DocumentPageOut] = []


class JobOut(BaseModel):
    id: str
    document_id: Optional[str] = None
    collection_id: Optional[str] = None
    job_type: str
    status: str
    stage: str
    progress_pct: float
    retries: int
    error_message: Optional[str] = None
    duration_ms: float
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class CitationRef(BaseModel):
    document_id: str
    document_name: str
    page_number: int
    passage: str
    score: Optional[float] = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    collection_id: Optional[str] = None
    mode: str = Field(default="hybrid", pattern="^(keyword|semantic|hybrid)$")
    document_id: Optional[str] = None
    page_number: Optional[int] = Field(default=None, ge=1)
    date_filter: Optional[str] = None
    top_k: int = Field(default=10, ge=1, le=50)
    exact_phrase: bool = False


class SearchResultItem(BaseModel):
    document_id: str
    document_name: str
    page_number: int
    section_title: str = ""
    passage: str
    highlights: List[str] = []
    hybrid_score: float
    keyword_score: float
    semantic_score: float
    keyword_rank: Optional[int] = None
    semantic_rank: Optional[int] = None
    match_reasons: List[str] = []
    used_ocr: bool = False


class SearchResponse(BaseModel):
    query: str
    mode: str
    total_hits: int
    retrieval_time_ms: float
    results: List[SearchResultItem]


class SummaryGenerateRequest(BaseModel):
    collection_id: str
    force_regenerate: bool = False


class SummaryClaim(BaseModel):
    text: str
    claim_type: str = "fact"  # fact | interpretation | assumption | missing_info
    category: str = ""
    citations: List[CitationRef] = []


class SummaryViewOut(BaseModel):
    summary_type: str
    title: str
    claims: List[SummaryClaim]
    markdown_content: str
    generation_time_ms: float
    provider_used: str


class CollectionSummariesOut(BaseModel):
    collection_id: str
    views: Dict[str, SummaryViewOut]
    document_summaries: List[Dict[str, Any]] = []
    total_generation_time_ms: float = 0.0


class ChatAskRequest(BaseModel):
    collection_id: str
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    top_k: int = Field(default=8, ge=1, le=20)
    response_time_target_seconds: Optional[float] = Field(default=None, ge=1.0, le=120.0)


class ChatAskResponse(BaseModel):
    session_id: str
    message_id: str
    question: str
    answer: str
    citations: List[CitationRef]
    evidence_passages: List[SearchResultItem]
    response_time_ms: float
    retrieval_time_ms: float
    target_seconds: float
    within_target: bool
    insufficient_evidence: bool
    provider_used: str


class ChatMessageOut(BaseModel):
    id: str
    session_id: str
    collection_id: str
    role: str
    content: str
    citations_json: List[Dict[str, Any]] = []
    evidence_passages_json: List[Dict[str, Any]] = []
    response_time_ms: float = 0.0
    retrieval_time_ms: float = 0.0
    insufficient_evidence: bool = False
    created_at: datetime


class ContradictionOut(BaseModel):
    id: str
    collection_id: str
    category: str
    severity: str
    topic: str
    statement_summary: str
    explanation: str
    doc_a_id: str
    doc_a_name: str
    doc_a_page: int
    doc_a_value: str
    doc_a_passage: str
    doc_b_id: str
    doc_b_name: str
    doc_b_page: int
    doc_b_value: str
    doc_b_passage: str
    review_status: str
    review_notes: str
    created_at: datetime
    updated_at: datetime


class ContradictionReviewUpdate(BaseModel):
    review_status: str = Field(..., pattern="^(Needs Review|Confirmed|Dismissed)$")
    review_notes: str = Field(default="", max_length=2000)


class FactOut(BaseModel):
    id: str
    collection_id: str
    document_id: str
    document_name: str
    page_number: int
    fact_type: str
    subject: str
    metric_key: str
    value_text: str
    normalized_value: Optional[float] = None
    unit: str
    context_period: str
    version_label: str
    source_passage: str
    confidence: float
    created_at: datetime


class EvaluationRunRequest(BaseModel):
    collection_id: str
    dataset_name: str = "Collection Evaluation Benchmark"


class EvaluationRunOut(BaseModel):
    id: str
    collection_id: str
    dataset_name: str
    total_pages: int
    baseline_metrics: Dict[str, Any]
    proposed_metrics: Dict[str, Any]
    per_question_results: List[Dict[str, Any]]
    created_at: datetime


class AnalyticsOut(BaseModel):
    total_collections: int
    total_documents: int
    indexed_documents: int
    failed_documents: int
    total_pages: int
    total_ocr_pages: int
    total_facts: int
    total_contradictions: int
    active_jobs: int
    completed_jobs: int
    failed_jobs: int
    avg_processing_time_ms: float
    avg_ocr_time_ms: float
    avg_query_response_ms: float
    avg_retrieval_latency_ms: float
    citation_coverage_pct: float
    qa_target_seconds: float
    llm_provider: str
    recent_activity: List[Dict[str, Any]]
    latest_evaluation: Optional[EvaluationRunOut] = None
