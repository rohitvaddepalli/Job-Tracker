import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("job_tracker")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "poll-active-gmail-accounts": {
        "task": "apps.ingestion.tasks.poll_active_accounts",
        "schedule": 150.0,  # Every 2.5 minutes (2-3 min incremental Gmail Standard Tier poll)
    },
    "flag-ghosted-applications-nightly": {
        "task": "apps.ingestion.tasks.flag_ghosted_applications",
        "schedule": crontab(hour=2, minute=0),
    },
}
