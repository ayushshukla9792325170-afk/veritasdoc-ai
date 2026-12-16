from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import threading
import time
from typing import Dict, Set

from app.core.config import settings
from app.core.logging import logger
from app.database.session import db_session_scope
from app.models.models import Document, DocumentPage, ExtractedFact, ProcessingJob
from app.services.contradiction_detection.detector import contradiction_detector
from app.services.extraction.extractor import document_extractor
from app.services.fact_extraction.extractor import fact_extractor
from app.services.retrieval.hybrid_search import hybrid_search_service
from app.services.summarization.summarizer import hierarchical_summarizer, summarize_page_text

_collection_locks_guard = threading.Lock()
_collection_locks: Dict[str, threading.Lock] = {}


def _get_collection_lock(collection_id: str) -> threading.Lock:
    with _collection_locks_guard:
        if collection_id not in _collection_locks:
            _collection_locks[collection_id] = threading.Lock()
        return _collection_locks[collection_id]


def _utcnow():
    return datetime.now(timezone.utc)


class ParallelTaskOrchestrator:
    """
    Parallel background job orchestrator using ThreadPoolExecutor (or Celery when USE_CELERY=true).
    Processes multiple documents concurrently with stage tracking, retries, and non-blocking execution.
    """

    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=settings.MAX_PARALLEL_WORKERS, thread_name_prefix="doc_worker")

    def enqueue_document_processing(self, document_id: str, job_id: str) -> None:
        if settings.USE_CELERY:
            try:
                from app.workers.celery_app import process_document_celery
                process_document_celery.delay(document_id, job_id)
                return
            except Exception as exc:
                logger.warning("Celery dispatch failed (%s); falling back to local parallel pool.", exc)
        self._executor.submit(_run_with_retries, document_id, job_id)

    def enqueue_collection_postprocess(self, collection_id: str, job_id: str) -> None:
        self._executor.submit(_run_collection_postprocess, collection_id, job_id)


task_orchestrator = ParallelTaskOrchestrator()


def _update_progress(document_id: str, job_id: str, status: str, stage: str, pct: float) -> None:
    with db_session_scope() as db:
        doc = db.query(Document).filter(Document.id == document_id).first()
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if doc:
            doc.status = status
            doc.progress_pct = pct
        if job:
            job.status = "running"
            job.stage = stage
            job.progress_pct = pct


def _run_with_retries(document_id: str, job_id: str) -> None:
    max_retries = settings.JOB_MAX_RETRIES
    for attempt in range(max_retries + 1):
        try:
            execute_document_pipeline(document_id, job_id)
            return
        except Exception as exc:
            logger.error("Document %s failed on attempt %d: %s", document_id, attempt + 1, exc)
            is_last = attempt >= max_retries
            with db_session_scope() as db:
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                doc = db.query(Document).filter(Document.id == document_id).first()
                if job:
                    job.retries = attempt + 1
                    job.error_message = str(exc)
                    if is_last:
                        job.status = "failed"
                        job.stage = "Failed"
                        job.completed_at = _utcnow()
                    else:
                        job.status = "retrying"
                        job.stage = f"Retrying ({attempt + 1}/{max_retries})"
                if doc and is_last:
                    doc.status = "Failed"
                    doc.error_message = str(exc)
            if not is_last:
                time.sleep(0.35)


def execute_document_pipeline(document_id: str, job_id: str) -> None:
    t0 = time.perf_counter()
    with db_session_scope() as db:
        doc = db.query(Document).filter(Document.id == document_id).first()
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not doc:
            return
        collection_id = doc.collection_id
        storage_path = doc.storage_path
        file_type = doc.file_type
        doc_name = doc.original_filename

        doc.status = "Extracting"
        doc.progress_pct = 5.0
        doc.error_message = None
        if job:
            job.status = "running"
            job.stage = "Extracting"
            job.started_at = _utcnow()
            job.progress_pct = 5.0

    # Stage 1 & 2: Page-aware extraction + OCR (CPU-bound, runs completely in parallel across workers)
    def progress_cb(stage: str, pct: float) -> None:
        _update_progress(document_id, job_id, stage, stage, pct)

    extracted = document_extractor.extract(storage_path, file_type, progress_cb=progress_cb)

    # Precompute page summaries & facts outside the DB lock so parallel CPU work stays concurrent
    prepared_pages = []
    prepared_facts = []
    for pdata in extracted.pages:
        p_sum = summarize_page_text(pdata.text_content, max_sentences=2) if pdata.text_content else ""
        prepared_pages.append((pdata, p_sum))
        for f in fact_extractor.extract_from_page(pdata.text_content, pdata.page_number):
            prepared_facts.append(f)

    # Stage 3: Persist pages & facts inside serialized SQLite write scope
    _update_progress(document_id, job_id, "Indexing", "Indexing & Fact Extraction", 65.0)
    with db_session_scope() as db:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return

        db.query(DocumentPage).filter(DocumentPage.document_id == document_id).delete()
        db.query(ExtractedFact).filter(ExtractedFact.document_id == document_id).delete()

        existing_hashes: Set[str] = {
            r[0]
            for r in db.query(DocumentPage.page_hash)
            .join(Document, DocumentPage.document_id == Document.id)
            .filter(Document.collection_id == collection_id, DocumentPage.page_hash != "")
            .all()
        }
        seen_in_doc: Set[str] = set()

        pages_to_insert = []
        for pdata, p_sum in prepared_pages:
            is_dup = bool(pdata.page_hash and (pdata.page_hash in existing_hashes or pdata.page_hash in seen_in_doc))
            if pdata.page_hash:
                seen_in_doc.add(pdata.page_hash)
            pages_to_insert.append(
                DocumentPage(
                    document_id=document_id,
                    page_number=pdata.page_number,
                    section_title=pdata.section_title[:500],
                    raw_text=pdata.raw_text,
                    ocr_text=pdata.ocr_text,
                    text_content=pdata.text_content,
                    tables_json=pdata.tables_json,
                    entities_json=pdata.entities_json,
                    page_hash=pdata.page_hash,
                    is_duplicate_page=is_dup,
                    used_ocr=pdata.used_ocr,
                    ocr_confidence=pdata.ocr_confidence,
                    char_count=len(pdata.text_content),
                    page_summary=p_sum,
                )
            )
        if pages_to_insert:
            db.bulk_save_objects(pages_to_insert)

        facts_to_insert = [
            ExtractedFact(
                collection_id=collection_id,
                document_id=document_id,
                document_name=doc_name,
                page_number=f.page_number,
                fact_type=f.fact_type,
                subject=f.subject[:250],
                metric_key=f.metric_key[:250],
                value_text=f.value_text[:500],
                normalized_value=f.normalized_value,
                unit=f.unit[:60],
                context_period=f.context_period[:120],
                version_label=f.version_label[:120],
                source_passage=f.source_passage,
                confidence=f.confidence,
            )
            for f in prepared_facts
        ]
        if facts_to_insert:
            db.bulk_save_objects(facts_to_insert)

        doc.page_count = extracted.page_count
        doc.ocr_pages_count = extracted.ocr_pages_count
        doc.ocr_time_ms = extracted.total_ocr_time_ms
        doc.doc_metadata = extracted.metadata
        doc.status = "Indexing"
        doc.progress_pct = 82.0

    # Stage 4: Collection-level index & contradiction update under collection lock
    _update_progress(document_id, job_id, "Summarizing", "Building Search Index & Contradictions", 90.0)
    col_lock = _get_collection_lock(collection_id)
    with col_lock:
        with db_session_scope() as db:
            hybrid_search_service.build_collection_index(db, collection_id)
            contradiction_detector.detect_for_collection(db, collection_id)

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            doc = db.query(Document).filter(Document.id == document_id).first()
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if doc:
                doc.status = "Completed"
                doc.progress_pct = 100.0
                doc.processing_time_ms = elapsed_ms
            if job:
                job.status = "completed"
                job.stage = "Completed"
                job.progress_pct = 100.0
                job.duration_ms = elapsed_ms
                job.completed_at = _utcnow()


def _run_collection_postprocess(collection_id: str, job_id: str) -> None:
    t0 = time.perf_counter()
    try:
        with _get_collection_lock(collection_id):
            with db_session_scope() as db:
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if job:
                    job.status = "running"
                    job.stage = "Summarizing & Detecting Contradictions"
                    job.started_at = _utcnow()
                contradiction_detector.detect_for_collection(db, collection_id)
                hierarchical_summarizer.generate_collection_summaries(db, collection_id, force_regenerate=True)
                elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
                if job:
                    job.status = "completed"
                    job.stage = "Completed"
                    job.progress_pct = 100.0
                    job.duration_ms = elapsed
                    job.completed_at = _utcnow()
    except Exception as exc:
        with db_session_scope() as db:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if job:
                job.status = "failed"
                job.error_message = str(exc)
                job.completed_at = _utcnow()
