import logging
from fastapi import FastAPI
from celery.result import AsyncResult
from celery_app import app as celery_app

# Configure basic logging so every log line is timestamped and readable
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

app = FastAPI()


@app.get("/")
def health_check():
    """Simple health check endpoint to confirm the service is running."""
    return {"status": "Results Service is alive"}


@app.get("/results/{job_id}")
def get_result(job_id: str):
    """
    Looks up the status/result of a job by its job_id (Celery task ID).
    Reflects real task state from Redis: PENDING, completed, or failed.
    """
    task_result = AsyncResult(job_id, app=celery_app)

    logger.info(f"[job_id={job_id}] Status check. Celery state={task_result.state}")

    if task_result.state == "PENDING":
        # Either still running, or an unknown job_id
        return {"job_id": job_id, "status": "pending"}

    if task_result.state == "SUCCESS":
        # The task finished — this could be a "completed" or "failed" result,
        # since our worker returns a dict with status either way instead of raising
        return task_result.result

    # Any other Celery state (e.g. RETRY, FAILURE at the Celery level)
    return {"job_id": job_id, "status": task_result.state}