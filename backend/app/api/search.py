from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.schemas import SearchRequest, SearchResponse, SearchResultItem
from app.services.retrieval.hybrid_search import hybrid_search_service

router = APIRouter(prefix="/search", tags=["Search"])


@router.post("", response_model=SearchResponse)
def search_documents(payload: SearchRequest, db: Session = Depends(get_db)):
    results, elapsed_ms = hybrid_search_service.search(
        db=db,
        query=payload.query,
        collection_id=payload.collection_id,
        mode=payload.mode,
        document_id=payload.document_id,
        page_number=payload.page_number,
        date_filter=payload.date_filter,
        top_k=payload.top_k,
        exact_phrase=payload.exact_phrase,
    )
    items = [SearchResultItem(**{k: v for k, v in r.items() if k != "full_text"}) for r in results]
    return SearchResponse(
        query=payload.query,
        mode=payload.mode,
        total_hits=len(items),
        retrieval_time_ms=elapsed_ms,
        results=items,
    )
