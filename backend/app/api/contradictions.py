from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Collection, Contradiction
from app.schemas.schemas import ContradictionOut, ContradictionReviewUpdate
from app.services.contradiction_detection.detector import contradiction_detector

router = APIRouter(prefix="/contradictions", tags=["Contradictions"])


@router.get("", response_model=List[ContradictionOut])
def list_contradictions(
    collection_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Contradiction)
    if collection_id:
        q = q.filter(Contradiction.collection_id == collection_id)
    if category:
        q = q.filter(Contradiction.category == category)
    if review_status:
        q = q.filter(Contradiction.review_status == review_status)
    rows = q.order_by(Contradiction.created_at.desc()).all()
    return [ContradictionOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("/scan/{collection_id}", response_model=List[ContradictionOut])
def scan_contradictions(collection_id: str, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    rows = contradiction_detector.detect_for_collection(db, collection_id)
    return [ContradictionOut.model_validate(r, from_attributes=True) for r in rows]


@router.patch("/{contradiction_id}/review", response_model=ContradictionOut)
def update_review_status(
    contradiction_id: str,
    payload: ContradictionReviewUpdate,
    db: Session = Depends(get_db),
):
    row = db.query(Contradiction).filter(Contradiction.id == contradiction_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Contradiction record not found.")
    row.review_status = payload.review_status
    row.review_notes = payload.review_notes
    db.commit()
    db.refresh(row)
    return ContradictionOut.model_validate(row, from_attributes=True)
