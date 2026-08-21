import logging
import redis
from fastapi import FastAPI, UploadFile, File, Form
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
    return {"status": "Upload Service is alive"}


@app.post("/upload")
def upload_resume(resume: UploadFile = File(...), job_description: str = Form(...)):
    """
    Accepts a resume file and job description.
    Reads the file content, sends a scoring task to the worker via Redis,
    and immediately returns a job_id without waiting for scoring to finish.
    Returns a clear error (instead of hanging or crashing) if Redis is unreachable.
    """
    try:
        file_bytes = resume.file.read()
        resume_text = file_bytes.decode("utf-8", errors="ignore")
    except Exception as exc:
        logger.error(f"Failed to read uploaded file: {exc}")
        return {"error": "Could not read the uploaded file"}

    # Quick, hard-timeout Redis reachability check before touching Celery.
    # This avoids hanging when Redis is stopped, since raw TCP connections
    # to a stopped container can otherwise take a long time to time out.
    try:
        redis_client = redis.Redis.from_url(
            "redis://redis:6379/0",
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        redis_client.ping()
    except redis.exceptions.RedisError as exc:
        logger.error(f"Redis is unreachable: {exc}")
        return {"error": "Service temporarily unavailable. Please try again shortly."}

    try:
        # send_task dispatches the task by name only — the worker container
        # has the actual task code, this service just needs to enqueue it.
        task = celery_app.send_task(
            "tasks.score_resume_task",
            args=[None, resume_text, job_description],
        )
    except Exception as exc:
        logger.error(f"Could not reach Redis to queue the job: {exc}")
        return {"error": "Service temporarily unavailable. Please try again shortly."}

    job_id = task.id
    logger.info(f"[job_id={job_id}] Upload received. Task dispatched to worker.")

    return {"job_id": job_id, "status": "queued"}