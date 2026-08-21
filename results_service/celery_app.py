from celery import Celery

# This Celery app is only used to check task results from the backend (Redis).
# No task code is registered here — this service just reads status/results.
app = Celery(
    "results_service",
    broker="redis://redis:6379/0",
    backend="redis://redis:6379/0"
)