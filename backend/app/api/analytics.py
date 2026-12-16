from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.models.models import (
    ChatMessage,
    Collection,
    Contradiction,
    Document,
    EvaluationRun,
    ExtractedFact,
    ProcessingJob,
    SummaryRecord,
)
from app.schemas.schemas import AnalyticsOut, EvaluationRunOut, EvaluationRunRequest
from app.services.evaluation.evaluator import evaluation_service
from app.services.llm.gateway import llm_gateway

router = APIRouter(prefix="/analytics", tags=["Analytics & Evaluation"])


@router.get("", response_model=AnalyticsOut)
def get_analytics(collection_id: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    doc_q = db.query(Document)
    fact_q = db.query(ExtractedFact)
    contra_q = db.query(Contradiction)
    job_q = db.query(ProcessingJob)
    chat_q = db.query(ChatMessage).filter(ChatMessage.role == "assistant")
    sum_q = db.query(SummaryRecord).filter(SummaryRecord.document_id.is_(None))
    eval_q = db.query(EvaluationRun)

    if collection_id:
        doc_q = doc_q.filter(Document.collection_id == collection_id)
        fact_q = fact_q.filter(ExtractedFact.collection_id == collection_id)
        contra_q = contra_q.filter(Contradiction.collection_id == collection_id)
        job_q = job_q.filter(ProcessingJob.collection_id == collection_id)
        chat_q = chat_q.filter(ChatMessage.collection_id == collection_id)
        sum_q = sum_q.filter(SummaryRecord.collection_id == collection_id)
        eval_q = eval_q.filter(EvaluationRun.collection_id == collection_id)

    total_collections = db.query(func.count(Collection.id)).scalar() or 0
    docs = doc_q.all()
    total_documents = len(docs)
    indexed_documents = sum(1 for d in docs if d.status == "Completed")
    failed_documents = sum(1 for d in docs if d.status == "Failed")
    total_pages = sum(d.page_count or 0 for d in docs)
    total_ocr_pages = sum(d.ocr_pages_count or 0 for d in docs)

    proc_times = [d.processing_time_ms for d in docs if d.processing_time_ms and d.processing_time_ms > 0]
    ocr_times = [d.ocr_time_ms for d in docs if d.ocr_time_ms and d.ocr_time_ms > 0]
    avg_processing_ms = round(sum(proc_times) / len(proc_times), 2) if proc_times else 0.0
    avg_ocr_ms = round(sum(ocr_times) / len(ocr_times), 2) if ocr_times else 0.0

    total_facts = fact_q.count()
    total_contradictions = contra_q.count()

    jobs = job_q.order_by(ProcessingJob.created_at.desc()).all()
    active_jobs = sum(1 for j in jobs if j.status in ("queued", "running", "retrying"))
    completed_jobs = sum(1 for j in jobs if j.status == "completed")
    failed_jobs = sum(1 for j in jobs if j.status == "failed")

    chats = chat_q.all()
    q_times = [c.response_time_ms for c in chats if c.response_time_ms and c.response_time_ms > 0]
    r_times = [c.retrieval_time_ms for c in chats if c.retrieval_time_ms and c.retrieval_time_ms > 0]
    avg_q_ms = round(sum(q_times) / len(q_times), 2) if q_times else 0.0
    avg_r_ms = round(sum(r_times) / len(r_times), 2) if r_times else 0.0

    # Calculate real citation coverage from generated summary records & chat responses
    total_claims = 0
    cited_claims = 0
    for sr in sum_q.all():
        for cl in sr.content_json or []:
            if cl.get("claim_type") == "fact":
                total_claims += 1
                if cl.get("citations"):
                    cited_claims += 1
    for cm in chats:
        if not cm.insufficient_evidence:
            total_claims += 1
            if cm.citations_json:
                cited_claims += 1
    citation_coverage = round((cited_claims / total_claims) * 100.0, 1) if total_claims else 0.0

    recent_activity = []
    for j in jobs[:10]:
        recent_activity.append({
            "id": j.id,
            "job_type": j.job_type,
            "status": j.status,
            "stage": j.stage,
            "progress_pct": j.progress_pct,
            "duration_ms": j.duration_ms,
            "created_at": j.created_at.isoformat() if j.created_at else None,
        })

    latest_eval = eval_q.order_by(EvaluationRun.created_at.desc()).first()
    latest_eval_out = None
    if latest_eval:
        latest_eval_out = EvaluationRunOut(
            id=latest_eval.id,
            collection_id=latest_eval.collection_id,
            dataset_name=latest_eval.dataset_name,
            total_pages=latest_eval.total_pages,
            baseline_metrics=latest_eval.baseline_metrics_json or {},
            proposed_metrics=latest_eval.proposed_metrics_json or {},
            per_question_results=latest_eval.per_question_results_json or [],
            created_at=latest_eval.created_at,
        )

    return AnalyticsOut(
        total_collections=int(total_collections),
        total_documents=total_documents,
        indexed_documents=indexed_documents,
        failed_documents=failed_documents,
        total_pages=total_pages,
        total_ocr_pages=total_ocr_pages,
        total_facts=total_facts,
        total_contradictions=total_contradictions,
        active_jobs=active_jobs,
        completed_jobs=completed_jobs,
        failed_jobs=failed_jobs,
        avg_processing_time_ms=avg_processing_ms,
        avg_ocr_time_ms=avg_ocr_ms,
        avg_query_response_ms=avg_q_ms,
        avg_retrieval_latency_ms=avg_r_ms,
        citation_coverage_pct=citation_coverage,
        qa_target_seconds=settings.QA_RESPONSE_TIME_TARGET_SECONDS,
        llm_provider=llm_gateway.active_provider(),
        recent_activity=recent_activity,
        latest_evaluation=latest_eval_out,
    )


@router.post("/evaluate", response_model=EvaluationRunOut)
def run_baseline_evaluation(payload: EvaluationRunRequest, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == payload.collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    try:
        run = evaluation_service.run_evaluation(db, payload.collection_id, payload.dataset_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return EvaluationRunOut(
        id=run.id,
        collection_id=run.collection_id,
        dataset_name=run.dataset_name,
        total_pages=run.total_pages,
        baseline_metrics=run.baseline_metrics_json or {},
        proposed_metrics=run.proposed_metrics_json or {},
        per_question_results=run.per_question_results_json or [],
        created_at=run.created_at,
    )


@router.get("/evaluations", response_model=List[EvaluationRunOut])
def list_evaluations(collection_id: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(EvaluationRun)
    if collection_id:
        q = q.filter(EvaluationRun.collection_id == collection_id)
    runs = q.order_by(EvaluationRun.created_at.desc()).limit(20).all()
    return [
        EvaluationRunOut(
            id=r.id,
            collection_id=r.collection_id,
            dataset_name=r.dataset_name,
            total_pages=r.total_pages,
            baseline_metrics=r.baseline_metrics_json or {},
            proposed_metrics=r.proposed_metrics_json or {},
            per_question_results=r.per_question_results_json or [],
            created_at=r.created_at,
        )
        for r in runs
    ]
