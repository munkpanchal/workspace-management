from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery(
    "lekhajokha",
    broker=str(settings.redis_url),
    backend=str(settings.redis_url),
    include=["app.tasks.invoices", "app.tasks.retainers", "app.tasks.maintenance"],
)
celery_app.conf.update(
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_acks_late=True,  # tasks are idempotent and may run twice
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        # The app timezone above is Asia/Kolkata, so this is 06:00 IST.
        "bill-due-retainers": {
            "task": "retainers.bill_due",
            "schedule": crontab(hour=6, minute=0),
        },
        "purge-idempotency-keys": {
            "task": "maintenance.purge_idempotency_keys",
            "schedule": crontab(hour=3, minute=0),
        },
    },
)
