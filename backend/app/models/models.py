import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Collection(Base):
    __tablename__ = "collections"

    id = Column(String(64), primary_key=True, default=new_id)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    documents = relationship("Document", back_populates="collection", cascade="all, delete-orphan")
    facts = relationship("ExtractedFact", back_populates="collection", cascade="all, delete-orphan")
    contradictions = relationship("Contradiction", back_populates="collection", cascade="all, delete-orphan")
    summaries = relationship("SummaryRecord", back_populates="collection", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(64), primary_key=True, default=new_id)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(512), nullable=False)
    original_filename = Column(String(512), nullable=False)
    file_type = Column(String(32), nullable=False)
    file_size_bytes = Column(Integer, default=0)
    file_hash = Column(String(128), nullable=False, index=True)
    storage_path = Column(String(1024), nullable=False)

    # Statuses: Uploaded, Extracting, OCR Processing, Indexing, Summarizing, Completed, Failed
    status = Column(String(64), default="Uploaded", index=True)
    progress_pct = Column(Float, default=0.0)
    page_count = Column(Integer, default=0)
    ocr_pages_count = Column(Integer, default=0)
    duplicate_of_id = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    doc_metadata = Column(JSON, default=dict)

    processing_time_ms = Column(Float, default=0.0)
    ocr_time_ms = Column(Float, default=0.0)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    collection = relationship("Collection", back_populates="documents")
    pages = relationship("DocumentPage", back_populates="document", cascade="all, delete-orphan")
    facts = relationship("ExtractedFact", back_populates="document", cascade="all, delete-orphan")


class DocumentPage(Base):
    __tablename__ = "document_pages"

    id = Column(String(64), primary_key=True, default=new_id)
    document_id = Column(String(64), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False, index=True)
    section_title = Column(String(512), default="")
    raw_text = Column(Text, default="")
    ocr_text = Column(Text, default="")
    text_content = Column(Text, default="")
    tables_json = Column(JSON, default=list)
    entities_json = Column(JSON, default=dict)
    page_hash = Column(String(128), default="", index=True)
    is_duplicate_page = Column(Boolean, default=False)
    used_ocr = Column(Boolean, default=False)
    ocr_confidence = Column(Float, default=0.0)
    char_count = Column(Integer, default=0)
    page_summary = Column(Text, default="")

    document = relationship("Document", back_populates="pages")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(String(64), primary_key=True, default=new_id)
    document_id = Column(String(64), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=True, index=True)
    job_type = Column(String(64), nullable=False)
    status = Column(String(32), default="queued", index=True)
    stage = Column(String(128), default="Queued")
    progress_pct = Column(Float, default=0.0)
    retries = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    duration_ms = Column(Float, default=0.0)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ExtractedFact(Base):
    __tablename__ = "extracted_facts"

    id = Column(String(64), primary_key=True, default=new_id)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(String(64), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    document_name = Column(String(512), nullable=False)
    page_number = Column(Integer, nullable=False, index=True)

    # monetary, date, percentage, numerical_limit, obligation, exception, condition, entity, statement
    fact_type = Column(String(64), nullable=False, index=True)
    subject = Column(String(255), default="")
    metric_key = Column(String(255), default="", index=True)
    value_text = Column(String(512), nullable=False)
    normalized_value = Column(Float, nullable=True)
    unit = Column(String(64), default="")
    context_period = Column(String(128), default="")
    version_label = Column(String(128), default="")
    source_passage = Column(Text, nullable=False)
    confidence = Column(Float, default=0.85)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    collection = relationship("Collection", back_populates="facts")
    document = relationship("Document", back_populates="facts")


class Contradiction(Base):
    __tablename__ = "contradictions"

    id = Column(String(64), primary_key=True, default=new_id)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(128), nullable=False)
    severity = Column(String(32), default="medium")
    topic = Column(String(255), nullable=False)
    statement_summary = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)

    doc_a_id = Column(String(64), nullable=False)
    doc_a_name = Column(String(512), nullable=False)
    doc_a_page = Column(Integer, nullable=False)
    doc_a_value = Column(String(512), nullable=False)
    doc_a_passage = Column(Text, nullable=False)

    doc_b_id = Column(String(64), nullable=False)
    doc_b_name = Column(String(512), nullable=False)
    doc_b_page = Column(Integer, nullable=False)
    doc_b_value = Column(String(512), nullable=False)
    doc_b_passage = Column(Text, nullable=False)

    review_status = Column(String(64), default="Needs Review")
    review_notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    collection = relationship("Collection", back_populates="contradictions")


class SummaryRecord(Base):
    __tablename__ = "summary_records"

    id = Column(String(64), primary_key=True, default=new_id)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(String(64), nullable=True, index=True)
    summary_type = Column(String(64), nullable=False, index=True)
    content_json = Column(JSON, default=list)
    markdown_content = Column(Text, default="")
    generation_time_ms = Column(Float, default=0.0)
    provider_used = Column(String(64), default="local-synthesizer")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    collection = relationship("Collection", back_populates="summaries")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String(64), primary_key=True, default=new_id)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), default="New Investigation")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String(64), primary_key=True, default=new_id)
    session_id = Column(String(64), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    collection_id = Column(String(64), ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(32), nullable=False)
    content = Column(Text, nullable=False)
    citations_json = Column(JSON, default=list)
    evidence_passages_json = Column(JSON, default=list)
    response_time_ms = Column(Float, default=0.0)
    retrieval_time_ms = Column(Float, default=0.0)
    insufficient_evidence = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    session = relationship("ChatSession", back_populates="messages")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id = Column(String(64), primary_key=True, default=new_id)
    collection_id = Column(String(64), nullable=False, index=True)
    dataset_name = Column(String(255), default="Demo Benchmark")
    total_pages = Column(Integer, default=0)
    baseline_metrics_json = Column(JSON, default=dict)
    proposed_metrics_json = Column(JSON, default=dict)
    per_question_results_json = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)
