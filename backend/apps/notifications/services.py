import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.notifications.models import Notification
from apps.tracker.models import EmailEvent, EmailEventType, normalize_company_name

logger = logging.getLogger(__name__)

HIGH_SIGNAL_EVENT_TYPES = {
    EmailEventType.ASSESSMENT,
    EmailEventType.INTERVIEW,
    EmailEventType.OFFER,
    EmailEventType.RECRUITER_REPLY,
}

EVENT_TITLE_PREFIX = {
    EmailEventType.APPLIED: "Application Confirmed",
    EmailEventType.ASSESSMENT: "Assessment Invite",
    EmailEventType.INTERVIEW: "Interview Invite",
    EmailEventType.OFFER: "Offer Received",
    EmailEventType.REJECTED: "Application Update",
    EmailEventType.RECRUITER_REPLY: "Recruiter Reply",
    EmailEventType.OTHER: "Application Update",
}


def dispatch_alert(event: EmailEvent) -> Notification | None:
    """Create Notification row and broadcast to Channels WebSocket + external push."""
    user = event.user
    app = event.application

    # Respect muted companies
    if app and user.muted_companies:
        muted_norm = {normalize_company_name(c) for c in user.muted_companies}
        if app.normalized_company in muted_norm:
            return None

    should_notify = (
        event.event_type in HIGH_SIGNAL_EVENT_TYPES
        or (event.event_type == EmailEventType.APPLIED and user.notify_on_applied)
        or (event.event_type == EmailEventType.REJECTED and user.notify_on_rejected)
    )
    if not should_notify:
        return None

    company_label = app.company_name if app else event.sender_name or "Unknown Company"
    prefix = EVENT_TITLE_PREFIX.get(event.event_type, "Application Update")
    title = f"{prefix} · {company_label}"

    notification = Notification.objects.create(
        user=user,
        application=app,
        email_event=event,
        title=title[:255],
        body=event.ai_summary,
        event_type=event.event_type,
    )

    payload = {
        "type": "notification_new",
        "payload": {
            "notification_id": str(notification.id),
            "application_id": str(app.id) if app else None,
            "company_name": company_label,
            "new_status": app.status if app else event.event_type,
            "event_type": event.event_type,
            "title": notification.title,
            "body": notification.body,
            "created_at": notification.created_at.isoformat(),
        },
    }

    try:
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"user_{user.id}",
                {"type": "notification.new", "data": payload},
            )
    except Exception:
        logger.warning("Channels broadcast failed for notification %s", notification.id)

    try:
        from apps.notifications.tasks import dispatch_external_alert

        transaction.on_commit(lambda: dispatch_external_alert.delay(str(notification.id)))
    except Exception:
        logger.warning("Failed to enqueue external push task for %s", notification.id)

    return notification
