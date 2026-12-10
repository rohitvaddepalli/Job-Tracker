import re
import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils import timezone


def normalize_company_name(name: str) -> str:
    cleaned = re.sub(
        r"\b(inc|llc|ltd|corp|corporation|co|technologies|labs)\b\.?", "", name.lower()
    )
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


class ApplicationStatus(models.TextChoices):
    APPLIED = "applied", "Applied"
    ASSESSMENT = "assessment", "Assessment"
    INTERVIEW = "interview", "Interview"
    OFFER = "offer", "Offer"
    REJECTED = "rejected", "Rejected"
    GHOSTED = "ghosted", "Ghosted"


class EmailEventType(models.TextChoices):
    APPLIED = "applied", "Applied"
    ASSESSMENT = "assessment", "Assessment"
    INTERVIEW = "interview", "Interview"
    OFFER = "offer", "Offer"
    REJECTED = "rejected", "Rejected"
    RECRUITER_REPLY = "recruiter_reply", "Recruiter Reply"
    OTHER = "other", "Other"


class JobApplication(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_applications",
    )
    company_name = models.CharField(max_length=200)
    normalized_company = models.CharField(max_length=200, blank=True)
    role_title = models.CharField(max_length=255, default="Software Engineer")
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.APPLIED,
    )
    is_status_locked = models.BooleanField(default=False)
    source_platform = models.CharField(max_length=100, null=True, blank=True)
    job_url = models.TextField(null=True, blank=True)
    salary_range = models.CharField(max_length=100, null=True, blank=True)
    location = models.CharField(max_length=150, null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    action_required = models.BooleanField(default=False)
    next_deadline = models.DateTimeField(null=True, blank=True)
    applied_at = models.DateTimeField(default=timezone.now)
    last_activity_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tracker_jobapplication"
        indexes = [
            models.Index(
                fields=["user", "status", "-last_activity_at"],
                name="idx_app_user_status",
            ),
            GinIndex(
                fields=["normalized_company"],
                opclasses=["gin_trgm_ops"],
                name="idx_app_company_trgm",
            ),
            GinIndex(
                fields=["role_title"],
                opclasses=["gin_trgm_ops"],
                name="idx_app_role_trgm",
            ),
        ]

    def save(self, *args, **kwargs):
        self.normalized_company = normalize_company_name(self.company_name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.company_name} — {self.role_title} ({self.status})"


class EmailEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_events",
    )
    application = models.ForeignKey(
        JobApplication,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    gmail_message_id = models.CharField(max_length=128)
    gmail_thread_id = models.CharField(max_length=128)
    sender_name = models.CharField(max_length=200, blank=True, default="")
    sender_email = models.EmailField(max_length=255)
    subject = models.CharField(max_length=500)
    event_type = models.CharField(max_length=24, choices=EmailEventType.choices)
    ai_summary = models.TextField()
    ai_confidence = models.FloatField(default=1.0)
    action_required = models.BooleanField(default=False)
    extracted_deadline = models.DateTimeField(null=True, blank=True)
    needs_review = models.BooleanField(default=False)
    received_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tracker_emailevent"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "gmail_message_id"],
                name="uq_user_gmail_msg",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "gmail_thread_id"],
                name="idx_event_user_thread",
            ),
            models.Index(
                fields=["application", "-received_at"],
                name="idx_event_app_received",
            ),
            models.Index(
                fields=["user"],
                name="idx_event_needs_review",
                condition=models.Q(needs_review=True),
            ),
        ]

    def __str__(self) -> str:
        return f"[{self.event_type}] {self.subject[:60]}"
