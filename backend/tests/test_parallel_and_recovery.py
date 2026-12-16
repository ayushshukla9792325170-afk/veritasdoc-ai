from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from reportlab.pdfgen import canvas

from app.core.security import compute_sha256
from app.models.models import Collection, Document, ProcessingJob
from app.services.ingestion.storage import get_storage_backend
from app.workers.task_runner import _run_with_retries, execute_document_pipeline


def _make_txt_pdf(path: Path, text: str) -> None:
    c = canvas.Canvas(str(path))
    c.drawString(60, 720, text)
    c.showPage()
    c.save()


def test_parallel_processing_and_corrupted_recovery(db_session, tmp_path):
    col = Collection(name="Parallel & Recovery Test", description="test")
    db_session.add(col)
    db_session.commit()
    db_session.refresh(col)

    storage = get_storage_backend()
    jobs = []
    for i in range(3):
        p = tmp_path / f"doc_{i}.pdf"
        _make_txt_pdf(p, f"Parallel document {i} budget is ₹{10 + i} lakh due May 15, 2025.")
        b = p.read_bytes()
        sp = storage.save_bytes(col.id, p.name, b)
        doc = Document(
            collection_id=col.id,
            filename=Path(sp).name,
            original_filename=p.name,
            file_type=".pdf",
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
        jobs.append((doc.id, job.id))

    # Add corrupted PDF to test graceful failure + retry tracking
    bad_bytes = b"%PDF-1.4\nCORRUPTED_GARBAGE_BYTES"
    bad_sp = storage.save_bytes(col.id, "corrupted.pdf", bad_bytes)
    bad_doc = Document(
        collection_id=col.id,
        filename=Path(bad_sp).name,
        original_filename="corrupted.pdf",
        file_type=".pdf",
        file_size_bytes=len(bad_bytes),
        file_hash=compute_sha256(bad_bytes),
        storage_path=bad_sp,
        status="Uploaded",
    )
    db_session.add(bad_doc)
    db_session.flush()
    bad_job = ProcessingJob(document_id=bad_doc.id, collection_id=col.id, job_type="document_pipeline", status="queued")
    db_session.add(bad_job)
    db_session.commit()

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(execute_document_pipeline, d_id, j_id) for d_id, j_id in jobs]
        futs.append(pool.submit(_run_with_retries, bad_doc.id, bad_job.id))
        for fut in futs:
            fut.result()

    db_session.expire_all()
    for d_id, _ in jobs:
        d = db_session.query(Document).filter(Document.id == d_id).first()
        assert d.status == "Completed"
        assert d.page_count == 1

    bd = db_session.query(Document).filter(Document.id == bad_doc.id).first()
    bj = db_session.query(ProcessingJob).filter(ProcessingJob.id == bad_job.id).first()
    assert bd.status == "Failed"
    assert bd.error_message is not None
    assert bj.status == "failed"
    assert bj.retries >= 1
