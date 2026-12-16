from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.security import compute_sha256, validate_upload_file
from app.database.session import get_db
from app.models.models import Collection, Document, DocumentPage, ProcessingJob
from app.schemas.schemas import DocumentDetailOut, DocumentOut, DocumentPageOut
from app.services.ingestion.storage import get_storage_backend
from app.services.retrieval.hybrid_search import hybrid_search_service
from app.workers.task_runner import task_orchestrator

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload")
async def upload_documents(
    collection_id: str = Form(...),
    files: List[UploadFile] = File(...),
    auto_process: bool = Form(True),
    db: Session = Depends(get_db),
):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail=f"Collection '{collection_id}' not found.")

    storage = get_storage_backend()
    uploaded_docs: List[DocumentOut] = []
    jobs: List[dict] = []

    for f in files:
        content = await f.read()
        safe_name = validate_upload_file(f, content)
        file_hash = compute_sha256(content)
        ext = Path(safe_name).suffix.lower()

        # Check duplicate document inside this collection
        dup = (
            db.query(Document)
            .filter(Document.collection_id == collection_id, Document.file_hash == file_hash)
            .first()
        )
        storage_path = storage.save_bytes(collection_id, safe_name, content)

        doc = Document(
            collection_id=collection_id,
            filename=Path(storage_path).name,
            original_filename=safe_name,
            file_type=ext,
            file_size_bytes=len(content),
            file_hash=file_hash,
            storage_path=storage_path,
            status="Uploaded",
            progress_pct=0.0,
            duplicate_of_id=dup.id if dup else None,
        )
        db.add(doc)
        db.flush()

        job = ProcessingJob(
            document_id=doc.id,
            collection_id=collection_id,
            job_type="document_pipeline",
            status="queued",
            stage="Uploaded" if auto_process else "Awaiting Process",
            progress_pct=0.0,
        )
        db.add(job)
        db.commit()
        db.refresh(doc)
        db.refresh(job)

        if auto_process:
            task_orchestrator.enqueue_document_processing(doc.id, job.id)

        uploaded_docs.append(DocumentOut.model_validate(doc, from_attributes=True))
        jobs.append({"job_id": job.id, "document_id": doc.id, "status": job.status})

    return {"uploaded": uploaded_docs, "jobs": jobs}


@router.get("", response_model=List[DocumentOut])
def list_documents(
    collection_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Document)
    if collection_id:
        query = query.filter(Document.collection_id == collection_id)
    if status:
        query = query.filter(Document.status == status)
    if q:
        query = query.filter(Document.original_filename.ilike(f"%{q}%"))
    docs = query.order_by(Document.created_at.desc()).all()
    return [DocumentOut.model_validate(d, from_attributes=True) for d in docs]


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(document_id: str, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    out = DocumentDetailOut.model_validate(doc, from_attributes=True)
    out.pages = [DocumentPageOut.model_validate(p, from_attributes=True) for p in pages]
    return out


@router.get("/{document_id}/file")
def download_document_file(document_id: str, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = Path(doc.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found on disk.")
    media_map = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".txt": "text/plain",
        ".csv": "text/csv",
    }
    return FileResponse(
        path=str(path),
        media_type=media_map.get(doc.file_type.lower(), "application/octet-stream"),
        filename=doc.original_filename,
        headers={"Content-Disposition": f'inline; filename="{doc.original_filename}"'},
    )


@router.post("/{document_id}/process")
def process_document(document_id: str, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc.status = "Uploaded"
    doc.progress_pct = 0.0
    doc.error_message = None

    job = ProcessingJob(
        document_id=doc.id,
        collection_id=doc.collection_id,
        job_type="document_pipeline",
        status="queued",
        stage="Queued for Reprocessing",
        progress_pct=0.0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    task_orchestrator.enqueue_document_processing(doc.id, job.id)
    return {"job_id": job.id, "document_id": doc.id, "status": "queued"}


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: str, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    col_id = doc.collection_id
    storage_path = doc.storage_path
    db.delete(doc)
    db.commit()
    get_storage_backend().delete(storage_path)
    hybrid_search_service.invalidate(col_id)
