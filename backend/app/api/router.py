from fastapi import APIRouter
from app.api import (
    analytics,
    chat,
    collections,
    contradictions,
    documents,
    facts,
    jobs,
    search,
    summaries,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(collections.router)
api_router.include_router(documents.router)
api_router.include_router(jobs.router)
api_router.include_router(search.router)
api_router.include_router(summaries.router)
api_router.include_router(chat.router)
api_router.include_router(contradictions.router)
api_router.include_router(facts.router)
api_router.include_router(analytics.router)
