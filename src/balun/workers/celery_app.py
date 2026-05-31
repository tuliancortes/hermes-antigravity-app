import os

from dotenv import load_dotenv
load_dotenv()

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery = Celery(
    "balun",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["balun.workers.tasks"],
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,   # one heavy task at a time per worker
    task_acks_late=True,            # re-queue if worker crashes mid-run
)
