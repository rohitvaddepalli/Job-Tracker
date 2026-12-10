from rest_framework import serializers

from .models import EmailEvent, JobApplication


class EmailEventSerializer(serializers.ModelSerializer):
    gmail_thread_url = serializers.SerializerMethodField()

    class Meta:
        model = EmailEvent
        fields = (
            "id",
            "application_id",
            "gmail_message_id",
            "gmail_thread_id",
            "gmail_thread_url",
            "sender_name",
            "sender_email",
            "subject",
            "event_type",
            "ai_summary",
            "ai_confidence",
            "action_required",
            "extracted_deadline",
            "needs_review",
            "received_at",
            "created_at",
        )

    def get_gmail_thread_url(self, obj: EmailEvent) -> str:
        return f"https://mail.google.com/mail/u/0/#inbox/{obj.gmail_thread_id}"


class JobApplicationListSerializer(serializers.ModelSerializer):
    email_count = serializers.IntegerField(read_only=True)
    latest_summary = serializers.SerializerMethodField()
    gmail_thread_url = serializers.SerializerMethodField()

    class Meta:
        model = JobApplication
        fields = (
            "id",
            "company_name",
            "role_title",
            "status",
            "is_status_locked",
            "source_platform",
            "job_url",
            "salary_range",
            "location",
            "notes",
            "action_required",
            "next_deadline",
            "email_count",
            "latest_summary",
            "gmail_thread_url",
            "applied_at",
            "last_activity_at",
        )

    def get_latest_summary(self, obj: JobApplication) -> str | None:
        events = getattr(obj, "prefetched_events", None)
        if events is not None:
            return events[0].ai_summary if events else None
        latest = obj.events.order_by("-received_at").values_list("ai_summary", flat=True).first()
        return latest

    def get_gmail_thread_url(self, obj: JobApplication) -> str | None:
        events = getattr(obj, "prefetched_events", None)
        if events is not None:
            return (
                f"https://mail.google.com/mail/u/0/#inbox/{events[0].gmail_thread_id}"
                if events
                else None
            )
        tid = obj.events.order_by("-received_at").values_list("gmail_thread_id", flat=True).first()
        return f"https://mail.google.com/mail/u/0/#inbox/{tid}" if tid else None


class JobApplicationDetailSerializer(JobApplicationListSerializer):
    events = EmailEventSerializer(many=True, read_only=True)

    class Meta(JobApplicationListSerializer.Meta):
        fields = JobApplicationListSerializer.Meta.fields + ("events",)


class JobApplicationCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobApplication
        fields = (
            "company_name",
            "role_title",
            "status",
            "is_status_locked",
            "source_platform",
            "job_url",
            "salary_range",
            "location",
            "notes",
            "action_required",
            "next_deadline",
        )
