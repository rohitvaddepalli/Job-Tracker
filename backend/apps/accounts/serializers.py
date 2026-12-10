from rest_framework import serializers

from .models import User


class UserMeSerializer(serializers.ModelSerializer):
    gmail_connected = serializers.SerializerMethodField()
    imap_connected = serializers.SerializerMethodField()
    sync_mode = serializers.SerializerMethodField()
    last_synced_at = serializers.SerializerMethodField()
    notification_preferences = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "gmail_connected",
            "imap_connected",
            "sync_mode",
            "last_synced_at",
            "notification_preferences",
        )

    def get_gmail_connected(self, obj: User) -> bool:
        return obj.gmail_accounts.filter(is_active=True).exists()

    def get_imap_connected(self, obj: User) -> bool:
        return obj.imap_accounts.filter(is_active=True).exists()

    def get_sync_mode(self, obj: User) -> str:
        return "polling"

    def get_last_synced_at(self, obj: User):
        gmail_acc = obj.gmail_accounts.filter(is_active=True).order_by("-last_synced_at").first()
        imap_acc = obj.imap_accounts.filter(is_active=True).order_by("-last_synced_at").first()
        times = [
            acc.last_synced_at
            for acc in (gmail_acc, imap_acc)
            if acc and acc.last_synced_at is not None
        ]
        return max(times) if times else None

    def get_notification_preferences(self, obj: User) -> dict:
        return {
            "web_push_enabled": obj.web_push_enabled,
            "telegram_chat_id": obj.telegram_chat_id,
            "notify_on_applied": obj.notify_on_applied,
            "notify_on_rejected": obj.notify_on_rejected,
            "muted_companies": obj.muted_companies,
        }


class NotificationPreferencesUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "full_name",
            "web_push_enabled",
            "telegram_chat_id",
            "notify_on_applied",
            "notify_on_rejected",
            "muted_companies",
        )
