"""
End-to-end PS3 demonstration & evaluation script.
Creates a collection, ingests all 1,050+ pages from data/sample_dataset/ in parallel,
runs hierarchical summarization, contradiction detection, 5 difficult QA queries,
and runs the Baseline vs Proposed evaluation benchmark with real measured timings.
"""

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import compute_sha256
from app.database.session import SessionLocal, init_db
from app.models.models import Collection, Document, ProcessingJob
from app.services.contradiction_detection.detector import contradiction_detector
from app.services.evaluation.evaluator import evaluation_service
from app.services.ingestion.storage import get_storage_backend
from app.services.question_answering.qa_service import qa_service
from app.services.retrieval.hybrid_search import hybrid_search_service
from app.services.summarization.summarizer import hierarchical_summarizer
from app.workers.task_runner import execute_document_pipeline
from concurrent.futures import ThreadPoolExecutor

from generate_test_dataset import DEFAULT_OUT, generate_dataset


def run_demo():
    init_db()
    if not DEFAULT_OUT.exists() or len(list(DEFAULT_OUT.glob("*.pdf"))) < 5:
        generate_dataset(DEFAULT_OUT, total_target_pages=1060)

    db = SessionLocal()
    try:
        col = Collection(
            name="PS3 1060-Page Demo & Evaluation Collection",
            description="Synthetic multi-format benchmark (1,050+ pages + scanned OCR + contradictions)",
        )
        db.add(col)
        db.commit()
        db.refresh(col)
        col_id = col.id

        storage = get_storage_backend()
        files = sorted([p for p in DEFAULT_OUT.iterdir() if p.is_file()])
        doc_jobs = []
        for fpath in files:
            content = fpath.read_bytes()
            saved = storage.save_bytes(col_id, fpath.name, content)
            doc = Document(
                collection_id=col_id,
                filename=Path(saved).name,
                original_filename=fpath.name,
                file_type=fpath.suffix.lower(),
                file_size_bytes=len(content),
                file_hash=compute_sha256(content),
                storage_path=saved,
                status="Uploaded",
            )
            db.add(doc)
            db.flush()
            job = ProcessingJob(
                document_id=doc.id,
                collection_id=col_id,
                job_type="document_pipeline",
                status="queued",
                stage="Queued",
            )
            db.add(job)
            db.commit()
            doc_jobs.append((doc.id, job.id, fpath.name))
    finally:
        db.close()

    print(f"Processing {len(doc_jobs)} documents in parallel...")
    t_ingest = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(execute_document_pipeline, d_id, j_id) for d_id, j_id, _ in doc_jobs]
        for fut in futures:
            fut.result()
    ingest_s = time.perf_counter() - t_ingest

    db = SessionLocal()
    try:
        docs = db.query(Document).filter(Document.collection_id == col_id).all()
        total_pages = sum(d.page_count for d in docs)
        ocr_pages = sum(d.ocr_pages_count for d in docs)
        print(f"Completed parallel ingestion: {len(docs)} docs, {total_pages} pages ({ocr_pages} OCR pages) in {ingest_s:.2f}s")

        # Summaries & Contradictions
        contras = contradiction_detector.detect_for_collection(db, col_id)
        sums = hierarchical_summarizer.generate_collection_summaries(db, col_id, force_regenerate=True)
        print(f"Generated {len(sums['views'])} summary views; detected {len(contras)} contradictions.")

        # 5 Difficult QA Queries
        questions = [
            "What is the total budget allocated for the Smart Grid Pilot Project Phase-I?",
            "Are there contradictions between the reports?",
            "Identify all important deadlines including the scanned inspection certificate.",
            "Which documents mention financial irregularities or Zone 12 advances?",
            "What exceptions are mentioned in the contracts and addenda?",
        ]
        for q in questions:
            ans = qa_service.ask(db, col_id, q)
            print(f"Q: {q}\n   -> {ans['response_time_ms']:.1f} ms | Citations: {len(ans['citations'])} | Within target: {ans['within_target']}")

        # Baseline vs Proposed Evaluation
        ev = evaluation_service.run_evaluation(db, col_id, "PS3 1060-Page Benchmark")
        print("\n=== BASELINE VS PROPOSED EVALUATION ===")
        print("Baseline:", ev.baseline_metrics_json)
        print("Proposed:", ev.proposed_metrics_json)
    finally:
        db.close()


if __name__ == "__main__":
    run_demo()
