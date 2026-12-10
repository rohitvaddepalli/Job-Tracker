from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    company_name = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = (
            "id",
            "application_id",
            "email_event_id",
            "company_name",
            "title",
            "body",
            "event_type",
            "is_read",
            "delivered_push",
            "created_at",
        )

    def get_company_name(self, obj: Notification) -> str | None:
        return obj.application.company_name if obj.application else None
