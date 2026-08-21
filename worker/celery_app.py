from celery import Celery

# Redis is used as both the broker (where tasks are queued)
# and the backend (where results are stored)
app = Celery(
    "worker",
    broker="redis://redis:6379/0",
    backend="redis://redis:6379/0",
    include=["tasks"]
)