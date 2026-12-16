from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Collection
from app.schemas.schemas import CollectionSummariesOut, SummaryGenerateRequest
from app.services.contradiction_detection.detector import contradiction_detector
from app.services.summarization.summarizer import hierarchical_summarizer

router = APIRouter(prefix="/summaries", tags=["Summaries"])


@router.post("/generate", response_model=CollectionSummariesOut)
def generate_summaries(payload: SummaryGenerateRequest, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == payload.collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    contradiction_detector.detect_for_collection(db, payload.collection_id)
    res = hierarchical_summarizer.generate_collection_summaries(
        db=db,
        collection_id=payload.collection_id,
        force_regenerate=payload.force_regenerate,
    )
    return res


@router.get("/{collection_id}", response_model=CollectionSummariesOut)
def get_summaries(collection_id: str, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return hierarchical_summarizer.generate_collection_summaries(
        db=db,
        collection_id=collection_id,
        force_regenerate=False,
    )
