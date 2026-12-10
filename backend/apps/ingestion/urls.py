from django.urls import path

from .views import GmailWebhookView, SyncStatusView, SyncTriggerView

urlpatterns = [
    path("sync/trigger/", SyncTriggerView.as_view(), name="sync-trigger"),
    path("sync/status/", SyncStatusView.as_view(), name="sync-status"),
    path("webhooks/gmail/", GmailWebhookView.as_view(), name="gmail-webhook"),
]
