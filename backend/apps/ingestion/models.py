import uuid

from django.conf import settings
from django.db import models


class FailedIngestionLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="failed_ingestion_logs",
    )
    gmail_message_id = models.CharField(max_length=128)
    error_message = models.TextField()
    retry_count = models.PositiveIntegerField(default=0)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ingestion_failedingestionlog"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Failed({self.gmail_message_id}, retries={self.retry_count})"
