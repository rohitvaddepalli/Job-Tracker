from django.contrib import admin

from .models import EmailEvent, JobApplication


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "company_name",
        "role_title",
        "status",
        "action_required",
        "is_status_locked",
        "last_activity_at",
    )
    list_filter = ("status", "action_required", "is_status_locked")
    search_fields = ("company_name", "role_title", "user__email")


@admin.register(EmailEvent)
class EmailEventAdmin(admin.ModelAdmin):
    list_display = (
        "subject",
        "event_type",
        "sender_email",
        "needs_review",
        "ai_confidence",
        "received_at",
    )
    list_filter = ("event_type", "needs_review", "action_required")
    search_fields = ("subject", "sender_email", "gmail_message_id", "gmail_thread_id")
