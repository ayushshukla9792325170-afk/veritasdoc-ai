from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

from generate_test_dataset import generate_dataset
from app.core.security import compute_sha256
from app.models.models import Collection, Document, ProcessingJob
from app.services.contradiction_detection.detector import contradiction_detector
from app.services.evaluation.evaluator import evaluation_service
from app.services.ingestion.storage import get_storage_backend
from app.workers.task_runner import execute_document_pipeline


def test_1000_plus_pages_and_baseline_comparison(db_session, tmp_path):
    dataset_dir = tmp_path / "demo_1020"
    manifest = generate_dataset(dataset_dir, total_target_pages=1020)
    assert manifest["pdf_pages"] >= 1000

    col = Collection(name="1020+ Page Scale Benchmark", description="Large-scale test")
    db_session.add(col)
    db_session.commit()
    db_session.refresh(col)

    storage = get_storage_backend()
    doc_jobs = []
    for fpath in sorted(dataset_dir.iterdir()):
        if not fpath.is_file():
            continue
        b = fpath.read_bytes()
        sp = storage.save_bytes(col.id, fpath.name, b)
        doc = Document(
            collection_id=col.id,
            filename=Path(sp).name,
            original_filename=fpath.name,
            file_type=fpath.suffix.lower(),
            file_size_bytes=len(b),
            file_hash=compute_sha256(b),
            storage_path=sp,
            status="Uploaded",
        )
        db_session.add(doc)
        db_session.flush()
        job = ProcessingJob(document_id=doc.id, collection_id=col.id, job_type="document_pipeline", status="queued")
        db_session.add(job)
        db_session.commit()
        doc_jobs.append((doc.id, job.id))

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(execute_document_pipeline, d_id, j_id) for d_id, j_id in doc_jobs]
        for f in futs:
            f.result()
    elapsed_s = time.perf_counter() - t0

    db_session.expire_all()
    docs = db_session.query(Document).filter(Document.collection_id == col.id).all()
    total_pages = sum(d.page_count for d in docs)
    ocr_pages = sum(d.ocr_pages_count for d in docs)

    assert total_pages >= 1000
    assert ocr_pages >= 4
    assert all(d.status == "Completed" for d in docs)
    assert elapsed_s < 180.0

    contras = contradiction_detector.detect_for_collection(db_session, col.id)
    assert len(contras) >= 1

    ev = evaluation_service.run_evaluation(db_session, col.id, "1020-Page Scale Benchmark")
    assert ev.total_pages >= 1000
    assert ev.proposed_metrics_json["citation_coverage"] > ev.baseline_metrics_json["citation_coverage"]
    assert ev.proposed_metrics_json["numerical_fact_retention"] >= ev.baseline_metrics_json["numerical_fact_retention"]
