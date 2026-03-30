from celery import Celery
from .core.config import settings

celery_app = Celery(
    "clinical_agent",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)

@celery_app.task(name="process_clinical_job", bind=True)
def run_process_clinical_job(self, request_payload: dict):
    """
    Celery task wrapper for processing clinical requests.
    In a real system, the logic from tasks/process_task.py would be called here.
    """
    from .tasks.process_task import process_clinical_request
    import asyncio
    
    # Run the async orchestration task
    loop = asyncio.get_event_loop()
    result = loop.run_until_complete(process_clinical_request(**request_payload))
    
    return result.dict()
