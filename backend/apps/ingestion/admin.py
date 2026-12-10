from django.contrib import admin

from .models import FailedIngestionLog


@admin.register(FailedIngestionLog)
class FailedIngestionLogAdmin(admin.ModelAdmin):
    list_display = ("gmail_message_id", "user", "retry_count", "resolved", "created_at")
    list_filter = ("resolved",)
    search_fields = ("gmail_message_id", "error_message", "user__email")
