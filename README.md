# Resume Screening Pipeline

A resume-to-job-description scoring pipeline built as three independent services that
communicate through a message queue (Redis + Celery), instead of a single script.

## Architecture

- **Upload Service** (FastAPI) — accepts a resume file and job description, dispatches a
  scoring job to the queue, and immediately returns a `job_id`. It does not wait for scoring
  to finish.
- **Worker** (Celery) — picks up jobs from the queue one at a time, scores the resume against
  the job description, and saves the result. Retries failed jobs up to 3 times before marking
  them as failed, without crashing.
- **Results Service** (FastAPI) — given a `job_id`, returns whether the job is done and what
  the score was.
- **Redis** — used as both the Celery broker (task queue) and result backend.

## How to Run

1. Make sure Docker Desktop is running.
2. From the project root, run:
   ```
   docker-compose up -d --build
   ```
3. Once all containers are up, the services are available at:
   - Upload Service: http://localhost:8001/docs
   - Results Service: http://localhost:8002/docs

### Basic usage

1. Open http://localhost:8001/docs, use the `/upload` endpoint, upload a resume file (`.txt`)
   and a job description, and execute. You'll get back a `job_id`.
2. Open http://localhost:8002/results/{job_id} (or use `/docs`) with that `job_id` to check
   the status and score once it's done.

### Useful commands

```
docker-compose ps                  # check status of all containers
docker-compose logs -f worker      # follow worker logs live
docker-compose stop <service>      # stop one service
docker-compose start <service>     # start it again
docker-compose down                # stop and remove everything
```

## Scoring Logic

Resume text and job description are compared using TF-IDF + cosine similarity
(`worker/scoring.py`). This returns a score between 0 (no overlap) and 1 (strong overlap).
Kept intentionally simple, as scoring quality was not the focus of this project.

## What I Broke and What Happened

### Test 1: Stopping Redis while the app is running

**What I did:** Started all services, then ran `docker-compose stop redis` while the app
was live. Tried uploading a resume via `/upload`.

**What I expected:** A clear error, not a crash.

**What actually happened:** Initially the request hung indefinitely because the default
Redis/Celery connection settings had no timeout. Fixed this by adding a raw Redis `ping()`
check with a 2-second `socket_connect_timeout` before dispatching the Celery task. After the
fix, the Upload Service returned `{"error": "Service temporarily unavailable. Please try
again shortly."}` within 2-3 seconds instead of hanging. Once Redis was restarted
(`docker-compose start redis`), the Upload Service worked normally again on the very next
request — no restart of the Upload Service itself was needed.

### Test 2: Stopping the Worker while jobs are queued

**What I did:** Stopped the worker (`docker-compose stop worker`), then uploaded a resume
via `/upload` while the worker was down. Checked `/results/{job_id}` — confirmed status was
`"pending"`. Then restarted the worker (`docker-compose start worker`) and checked the
result again.

**What I expected:** The queued job should not be lost — it should get processed once the
worker comes back.

**What actually happened:** The job stayed safely queued in Redis while the worker was down
(status: `"pending"`). As soon as the worker was restarted, it automatically picked up the
pending job from the queue and processed it without any manual intervention — the result
changed to `"completed"` with a score. No jobs were lost.

### Test 3: Sending a corrupt/unscoreable file

**What I did:** Uploaded a resume and job description that both contained only stop words
(e.g. "the is a an and or but"), which causes the TF-IDF vectorizer to fail since no
meaningful vocabulary remains.

**What I expected:** The worker should retry the task up to 3 times, then mark the job as
failed with an error message — without crashing or affecting other jobs.

**What actually happened:** The worker retried exactly 3 times (5-second delay between each
attempt), then marked the job as `"status": "failed"` with the error `"empty vocabulary;
perhaps the documents only contain stop words"`. The worker process itself never crashed —
it stayed running and picked up the next job immediately after.

## Logging

Every service logs with the `job_id` included (e.g. `[job_id=...] Starting scoring task`),
so all log lines related to one job can be found across all three services using:

```
docker-compose logs | grep <job_id>
```

## Explicitly Out of Scope

Per project requirements, the following were intentionally skipped: advanced NLP/ML models,
authentication, a frontend UI, HTTPS, Kubernetes/cloud deployment, and support for file
formats beyond plain text.