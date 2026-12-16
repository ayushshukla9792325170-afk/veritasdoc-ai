from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Collection, Document
from app.schemas.schemas import CollectionCreate, CollectionOut

router = APIRouter(prefix="/collections", tags=["Collections"])


@router.get("", response_model=List[CollectionOut])
def list_collections(db: Session = Depends(get_db)):
    cols = db.query(Collection).order_by(Collection.created_at.desc()).all()
    out: List[CollectionOut] = []
    for c in cols:
        stats = (
            db.query(
                func.count(Document.id),
                func.coalesce(func.sum(Document.page_count), 0),
            )
            .filter(Document.collection_id == c.id)
            .first()
        )
        completed = (
            db.query(func.count(Document.id))
            .filter(Document.collection_id == c.id, Document.status == "Completed")
            .scalar()
        )
        out.append(
            CollectionOut(
                id=c.id,
                name=c.name,
                description=c.description or "",
                document_count=int(stats[0] or 0),
                total_pages=int(stats[1] or 0),
                completed_documents=int(completed or 0),
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
        )
    return out


@router.post("", response_model=CollectionOut, status_code=201)
def create_collection(payload: CollectionCreate, db: Session = Depends(get_db)):
    col = Collection(name=payload.name.strip(), description=payload.description.strip())
    db.add(col)
    db.commit()
    db.refresh(col)
    return CollectionOut(
        id=col.id,
        name=col.name,
        description=col.description or "",
        document_count=0,
        total_pages=0,
        completed_documents=0,
        created_at=col.created_at,
        updated_at=col.updated_at,
    )


@router.delete("/{collection_id}", status_code=204)
def delete_collection(collection_id: str, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    db.delete(col)
    db.commit()
