import json
import logging

import httpx
from celery import shared_task
from django.conf import settings
from pywebpush import WebPushException, webpush

from apps.notifications.models import Notification, PushSubscription

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def dispatch_external_alert(self, notification_id: str) -> bool:
    notification = Notification.objects.select_related("user", "application").filter(
        id=notification_id
    ).first()
    if not notification:
        return False

    user = notification.user
    delivered = False

    # 1. Web Push (pywebpush, $0)
    if user.web_push_enabled and settings.VAPID_PRIVATE_KEY and settings.VAPID_PUBLIC_KEY:
        subs = PushSubscription.objects.filter(user=user)
        payload = json.dumps(
            {
                "title": notification.title,
                "body": notification.body,
                "application_id": str(notification.application_id)
                if notification.application_id
                else None,
            }
        )
        for sub in subs:
            try:
                webpush(
                    subscription_info={
                        "endpoint": sub.endpoint,
                        "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                    },
                    data=payload,
                    vapid_private_key=settings.VAPID_PRIVATE_KEY,
                    vapid_claims={"sub": settings.VAPID_ADMIN_EMAIL},
                )
                delivered = True
            except WebPushException as exc:
                if exc.response is not None and exc.response.status_code in (404, 410):
                    sub.delete()
                else:
                    logger.warning("WebPush failed for sub %s: %s", sub.id, exc)

    # 2. Optional Telegram Bot API ($0)
    if user.telegram_chat_id and settings.TELEGRAM_BOT_TOKEN:
        try:
            url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
            httpx.post(
                url,
                json={
                    "chat_id": user.telegram_chat_id,
                    "text": f"*{notification.title}*\n{notification.body}",
                    "parse_mode": "Markdown",
                },
                timeout=10.0,
            )
            delivered = True
        except Exception as exc:
            logger.warning("Telegram alert failed for user %s: %s", user.id, exc)

    if delivered and not notification.delivered_push:
        notification.delivered_push = True
        notification.save(update_fields=["delivered_push"])

    return delivered
