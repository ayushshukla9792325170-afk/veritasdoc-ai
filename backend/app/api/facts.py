from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import ExtractedFact
from app.schemas.schemas import FactOut

router = APIRouter(prefix="/facts", tags=["Facts"])


@router.get("", response_model=List[FactOut])
def list_facts(
    collection_id: Optional[str] = Query(default=None),
    document_id: Optional[str] = Query(default=None),
    fact_type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    query = db.query(ExtractedFact)
    if collection_id:
        query = query.filter(ExtractedFact.collection_id == collection_id)
    if document_id:
        query = query.filter(ExtractedFact.document_id == document_id)
    if fact_type:
        query = query.filter(ExtractedFact.fact_type == fact_type)
    if q:
        query = query.filter(ExtractedFact.source_passage.ilike(f"%{q}%"))
    rows = query.order_by(ExtractedFact.page_number.asc()).limit(limit).all()
    return [FactOut.model_validate(r, from_attributes=True) for r in rows]
