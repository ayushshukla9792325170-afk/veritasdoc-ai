from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import ProcessingJob
from app.schemas.schemas import JobOut

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=List[JobOut])
def list_jobs(
    collection_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(ProcessingJob)
    if collection_id:
        q = q.filter(ProcessingJob.collection_id == collection_id)
    if status:
        q = q.filter(ProcessingJob.status == status)
    jobs = q.order_by(ProcessingJob.created_at.desc()).limit(limit).all()
    return [JobOut.model_validate(j, from_attributes=True) for j in jobs]


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return JobOut.model_validate(job, from_attributes=True)
