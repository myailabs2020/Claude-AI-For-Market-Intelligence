import os
from celery import Celery
from kombu import Exchange, Queue
# Load env vars
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "semi_intel_worker",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["app.worker.tasks"]
)

celery_app.conf.task_queues = (
    Queue('default', Exchange('default'), routing_key='default'),
    Queue('deep_research', Exchange('deep_research'), routing_key='deep_research',
          task_arguments={
              'x-dead-letter-exchange': 'dlx',
              'x-dead-letter-routing-key': 'dead_letter'
          }),
    Queue('dead_letter', Exchange('dlx'), routing_key='dead_letter')
)

celery_app.conf.task_routes = {
    'deep_research_task': {'queue': 'deep_research'},
}

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Production settings
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True
)