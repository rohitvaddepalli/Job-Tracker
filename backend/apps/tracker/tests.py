import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.ingestion.parser import JobEmailExtraction
from apps.notifications.models import Notification
from apps.tracker.models import ApplicationStatus, EmailEvent, JobApplication
from apps.tracker.services import upsert_application_from_event


@pytest.mark.django_db
def test_four_tier_matcher_and_idempotency(django_capture_on_commit_callbacks):
    user = User.objects.create_user(email="matcher@example.com")
    now = timezone.now()

    # Tier 4: New applied email creates JobApplication
    ext_applied = JobEmailExtraction(
        is_job_related=True,
        confidence=0.95,
        company_name="Stripe, Inc.",
        role_title="Backend Engineer",
        event_type="applied",
        action_required=False,
        summary="Application received for Backend Engineer at Stripe.",
    )
    with django_capture_on_commit_callbacks(execute=True):
        ev1 = upsert_application_from_event(
            user_id=user.id,
            gmail_message_id="msg-1",
            gmail_thread_id="thr-1",
            sender_name="Stripe",
            sender_email="jobs@stripe.com",
            subject="Thanks for applying to Stripe",
            received_at=now,
            extraction=ext_applied,
        )
    assert ev1 is not None
    assert JobApplication.objects.filter(user=user).count() == 1
    app = JobApplication.objects.get(user=user)
    assert app.status == ApplicationStatus.APPLIED

    # Idempotency: duplicate gmail_message_id must not create duplicate EmailEvent or Notification
    with django_capture_on_commit_callbacks(execute=True):
        ev1_dup = upsert_application_from_event(
            user_id=user.id,
            gmail_message_id="msg-1",
            gmail_thread_id="thr-1",
            sender_name="Stripe",
            sender_email="jobs@stripe.com",
            subject="Thanks for applying to Stripe",
            received_at=now,
            extraction=ext_applied,
        )
    assert ev1_dup is None
    assert EmailEvent.objects.filter(user=user).count() == 1

    # Tier 1: Same thread_id advances status to interview and creates 1 notification
    ext_interview = JobEmailExtraction(
        is_job_related=True,
        confidence=0.98,
        company_name="Stripe",
        role_title="Backend Engineer",
        event_type="interview",
        action_required=True,
        summary="Invited to 60-min Python technical screen.",
    )
    with django_capture_on_commit_callbacks(execute=True):
        ev2 = upsert_application_from_event(
            user_id=user.id,
            gmail_message_id="msg-2",
            gmail_thread_id="thr-1",
            sender_name="Recruiter",
            sender_email="recruiter@stripe.com",
            subject="Re: Thanks for applying to Stripe",
            received_at=now,
            extraction=ext_interview,
        )
    assert ev2 is not None
    app.refresh_from_db()
    assert app.status == ApplicationStatus.INTERVIEW
    assert app.action_required is True
    assert Notification.objects.filter(user=user).count() == 1


@pytest.mark.django_db
def test_trigram_fuzzy_match_and_multi_role_ambiguity(django_capture_on_commit_callbacks):
    user = User.objects.create_user(email="trigram@example.com")
    now = timezone.now()

    app1 = JobApplication.objects.create(
        user=user, company_name="Linear Labs", role_title="Frontend Engineer"
    )

    # Tier 3: Trigram similarity on slightly different company name ("Linear")
    ext_assessment = JobEmailExtraction(
        is_job_related=True,
        confidence=0.90,
        company_name="Linear",
        role_title="Frontend Engineer",
        event_type="assessment",
        action_required=True,
        summary="Coding challenge from Linear.",
    )
    with django_capture_on_commit_callbacks(execute=True):
        ev = upsert_application_from_event(
            user_id=user.id,
            gmail_message_id="msg-tri-1",
            gmail_thread_id="thr-new",
            sender_name="Linear",
            sender_email="hiring@linear.app",
            subject="Your Linear Assessment",
            received_at=now,
            extraction=ext_assessment,
        )
    assert ev.application_id == app1.id
    app1.refresh_from_db()
    assert app1.status == ApplicationStatus.ASSESSMENT

    # Multi-role ambiguity: second open role at same company without role match -> needs_review=True
    JobApplication.objects.create(
        user=user, company_name="Linear Labs", role_title="Product Designer"
    )
    ext_ambig = JobEmailExtraction(
        is_job_related=True,
        confidence=0.88,
        company_name="Linear Labs",
        role_title=None,
        event_type="recruiter_reply",
        action_required=True,
        summary="Recruiter wants to chat.",
    )
    with django_capture_on_commit_callbacks(execute=True):
        ev_ambig = upsert_application_from_event(
            user_id=user.id,
            gmail_message_id="msg-ambig-1",
            gmail_thread_id="thr-ambig",
            sender_name="Linear",
            sender_email="hiring@linear.app",
            subject="Quick chat",
            received_at=now,
            extraction=ext_ambig,
        )
    assert ev_ambig.needs_review is True
    assert ev_ambig.application_id is None


@pytest.mark.django_db
def test_is_status_locked_prevents_automated_overwrite(django_capture_on_commit_callbacks):
    user = User.objects.create_user(email="locked@example.com")
    app = JobApplication.objects.create(
        user=user,
        company_name="Vercel",
        role_title="Staff Engineer",
        status=ApplicationStatus.INTERVIEW,
        is_status_locked=True,
    )
    ext_rej = JobEmailExtraction(
        is_job_related=True,
        confidence=0.92,
        company_name="Vercel",
        role_title="Staff Engineer",
        event_type="rejected",
        action_required=False,
        summary="Position filled.",
    )
    with django_capture_on_commit_callbacks(execute=True):
        upsert_application_from_event(
            user_id=user.id,
            gmail_message_id="msg-lock-1",
            gmail_thread_id="thr-lock-1",
            sender_name="Vercel",
            sender_email="jobs@vercel.com",
            subject="Update on your application",
            received_at=timezone.now(),
            extraction=ext_rej,
        )
    app.refresh_from_db()
    assert app.status == ApplicationStatus.INTERVIEW


@pytest.mark.django_db
def test_applications_api_crud_stats_and_reassign():
    user = User.objects.create_user(email="api@example.com")
    client = APIClient()
    client.force_authenticate(user=user)

    create_resp = client.post(
        reverse("applications-list"),
        {"company_name": "Razorpay", "role_title": "Python Engineer", "status": "applied"},
        format="json",
    )
    assert create_resp.status_code == 201
    app_id = create_resp.data["id"]

    patch_resp = client.patch(
        reverse("applications-detail", args=[app_id]),
        {"status": "interview"},
        format="json",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.data["status"] == "interview"
    assert patch_resp.data["is_status_locked"] is True

    stats_resp = client.get(reverse("applications-stats"))
    assert stats_resp.status_code == 200
    assert stats_resp.data["total_applications"] == 1
    assert stats_resp.data["active_pipelines"] == 1

    ev = EmailEvent.objects.create(
        user=user,
        gmail_message_id="msg-re-1",
        gmail_thread_id="thr-re-1",
        sender_email="jobs@razorpay.com",
        subject="Assessment",
        event_type="assessment",
        ai_summary="Take home test",
        needs_review=True,
        received_at=timezone.now(),
    )
    reassign_resp = client.post(
        reverse("events-reassign", args=[ev.id]),
        {"application_id": app_id},
        format="json",
    )
    assert reassign_resp.status_code == 200
    assert reassign_resp.data["needs_review"] is False
    assert str(reassign_resp.data["application_id"]) == app_id
