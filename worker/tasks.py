import logging
from celery_app import app
from scoring import score_resume

# Configure basic logging so every log line is timestamped and readable
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


@app.task(bind=True, max_retries=3, default_retry_delay=5)
def score_resume_task(self, job_id: str, resume_text: str, job_description: str):
    """
    Scores a resume against a job description.
    Retries up to 3 times on failure (e.g. corrupt file / parsing error),
    then marks the job as failed without crashing the worker.
    """
    # The Celery-assigned task ID is the real job_id.
    # It matches the task.id the Upload Service already returned to the user.
    job_id = self.request.id

    logger.info(f"[job_id={job_id}] Starting scoring task")

    try:
        score = score_resume(resume_text, job_description)
        logger.info(f"[job_id={job_id}] Scoring succeeded. Score={score}")
        return {"job_id": job_id, "status": "completed", "score": score}

    except Exception as exc:
        logger.warning(
            f"[job_id={job_id}] Scoring failed on attempt "
            f"{self.request.retries + 1}/3. Error: {exc}"
        )

        if self.request.retries >= self.max_retries:
            logger.error(f"[job_id={job_id}] Giving up after 3 attempts. Marking as failed.")
            return {"job_id": job_id, "status": "failed", "error": str(exc)}

        raise self.retry(exc=exc)