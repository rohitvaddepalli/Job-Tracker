from django.contrib import admin

from .models import Notification, PushSubscription


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "event_type", "is_read", "delivered_push", "created_at")
    list_filter = ("event_type", "is_read", "delivered_push")
    search_fields = ("title", "body", "user__email")


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")
