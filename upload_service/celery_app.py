from celery import Celery

# This Celery app is only used to send tasks to the broker (Redis).
# The actual task code lives in the worker service's container.
app = Celery(
    "upload_service",
    broker="redis://redis:6379/0",
    backend="redis://redis:6379/0"
)

# Fail fast instead of hanging when Redis is unreachable.
app.conf.broker_transport_options = {
    "socket_connect_timeout": 3,
    "socket_timeout": 3,
}
app.conf.broker_connection_retry_on_startup = False
app.conf.broker_connection_retry = False