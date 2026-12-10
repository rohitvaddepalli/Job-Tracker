import pytest
from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.notifications.services import dispatch_alert
from apps.tracker.models import EmailEvent, EmailEventType, JobApplication
from config.asgi import application


@pytest.mark.django_db
def test_dispatch_alert_and_muted_company():
    user = User.objects.create_user(email="notif@example.com", muted_companies=["SpamCorp"])
    app_stripe = JobApplication.objects.create(user=user, company_name="Stripe")
    app_spam = JobApplication.objects.create(user=user, company_name="SpamCorp")

    # Low-signal applied event -> silent by default
    ev_applied = EmailEvent.objects.create(
        user=user,
        application=app_stripe,
        gmail_message_id="n-1",
        gmail_thread_id="t-1",
        sender_email="jobs@stripe.com",
        subject="Applied",
        event_type=EmailEventType.APPLIED,
        ai_summary="Applied to Stripe.",
        received_at=timezone.now(),
    )
    assert dispatch_alert(ev_applied) is None

    # High-signal interview event -> creates Notification
    ev_interview = EmailEvent.objects.create(
        user=user,
        application=app_stripe,
        gmail_message_id="n-2",
        gmail_thread_id="t-1",
        sender_email="jobs@stripe.com",
        subject="Interview",
        event_type=EmailEventType.INTERVIEW,
        ai_summary="Interview invite from Stripe.",
        received_at=timezone.now(),
    )
    notif = dispatch_alert(ev_interview)
    assert notif is not None
    assert Notification.objects.filter(user=user).count() == 1

    # Muted company -> suppressed
    ev_muted = EmailEvent.objects.create(
        user=user,
        application=app_spam,
        gmail_message_id="n-3",
        gmail_thread_id="t-3",
        sender_email="jobs@spamcorp.com",
        subject="Interview",
        event_type=EmailEventType.INTERVIEW,
        ai_summary="Interview invite from SpamCorp.",
        received_at=timezone.now(),
    )
    assert dispatch_alert(ev_muted) is None


@pytest.mark.django_db
def test_notifications_api_endpoints():
    user = User.objects.create_user(email="notifapi@example.com")
    n1 = Notification.objects.create(
        user=user, title="Interview · Stripe", body="Screen scheduled", event_type="interview"
    )
    client = APIClient()
    client.force_authenticate(user=user)

    list_resp = client.get(reverse("notifications-list"))
    assert list_resp.status_code == 200
    assert list_resp.data["unread_count"] == 1

    read_resp = client.post(reverse("notifications-read", args=[n1.id]))
    assert read_resp.status_code == 200
    assert read_resp.data["is_read"] is True

    sub_resp = client.post(
        reverse("notifications-push-subscribe"),
        {
            "endpoint": "https://push.example.com/sub/1",
            "keys": {"p256dh": "key1", "auth": "auth1"},
        },
        format="json",
    )
    assert sub_resp.status_code == 201


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_websocket_jwt_cookie_auth():
    user = await sync_to_async(User.objects.create_user)(email="ws@example.com")
    access = str(RefreshToken.for_user(user).access_token)

    communicator = WebsocketCommunicator(
        application,
        "/ws/notifications/",
        headers=[(b"cookie", f"access_token={access}".encode())],
    )
    connected, _ = await communicator.connect()
    assert connected is True
    await communicator.disconnect()
