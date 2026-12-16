from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "veritasdoc",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    worker_prefetch_multiplier=1,
)


@celery_app.task(name="process_document_task", bind=True, max_retries=2)
def process_document_celery(self, document_id: str, job_id: str):
    from app.workers.task_runner import execute_document_pipeline
    try:
        execute_document_pipeline(document_id=document_id, job_id=job_id)
    except Exception as exc:
        raise self.retry(exc=exc, countdown=2)
