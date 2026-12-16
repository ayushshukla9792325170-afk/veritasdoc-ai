import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import ChatMessage, Collection
from app.schemas.schemas import ChatAskRequest, ChatAskResponse, ChatMessageOut
from app.services.question_answering.qa_service import qa_service

router = APIRouter(prefix="/chat", tags=["Question Answering"])


@router.post("/ask", response_model=ChatAskResponse)
def ask_question(payload: ChatAskRequest, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == payload.collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return qa_service.ask(
        db=db,
        collection_id=payload.collection_id,
        question=payload.question,
        session_id=payload.session_id,
        top_k=payload.top_k,
        target_seconds=payload.response_time_target_seconds,
    )


@router.post("/ask/stream")
def ask_question_stream(payload: ChatAskRequest, db: Session = Depends(get_db)):
    col = db.query(Collection).filter(Collection.id == payload.collection_id).first()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found.")

    res = qa_service.ask(
        db=db,
        collection_id=payload.collection_id,
        question=payload.question,
        session_id=payload.session_id,
        top_k=payload.top_k,
        target_seconds=payload.response_time_target_seconds,
    )

    def event_gen():
        words = res["answer"].split(" ")
        chunk_size = 6
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i:i + chunk_size])
            if i + chunk_size < len(words):
                piece += " "
            yield f"event: token\ndata: {json.dumps({'text': piece})}\n\n"
        yield f"event: complete\ndata: {json.dumps(res)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/history", response_model=List[ChatMessageOut])
def get_chat_history(
    collection_id: Optional[str] = Query(default=None),
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(ChatMessage)
    if collection_id:
        q = q.filter(ChatMessage.collection_id == collection_id)
    if session_id:
        q = q.filter(ChatMessage.session_id == session_id)
    msgs = q.order_by(ChatMessage.created_at.asc()).limit(limit).all()
    return [ChatMessageOut.model_validate(m, from_attributes=True) for m in msgs]
