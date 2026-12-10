import pytest
from django.db import IntegrityError
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.crypto import decrypt_token, encrypt_token
from apps.accounts.models import GmailAccount, IntegrationConfig, User
from apps.tracker.models import EmailEvent, EmailEventType


@pytest.mark.django_db
def test_fernet_token_roundtrip():
    raw = "ya29.a0AfH6SMBx-test-access-token"
    encrypted = encrypt_token(raw)
    assert encrypted != raw
    assert raw not in encrypted
    assert decrypt_token(encrypted) == raw


@pytest.mark.django_db
def test_gmail_account_unique_constraint():
    user = User.objects.create_user(email="seeker@example.com")
    GmailAccount.objects.create(
        user=user,
        email_address="seeker@gmail.com",
        encrypted_access_token=encrypt_token("acc1"),
        encrypted_refresh_token=encrypt_token("ref1"),
        token_expires_at=timezone.now(),
    )
    with pytest.raises(IntegrityError):
        GmailAccount.objects.create(
            user=user,
            email_address="seeker@gmail.com",
            encrypted_access_token=encrypt_token("acc2"),
            encrypted_refresh_token=encrypt_token("ref2"),
            token_expires_at=timezone.now(),
        )


@pytest.mark.django_db
def test_email_event_idempotency_constraint():
    user = User.objects.create_user(email="seeker2@example.com")
    EmailEvent.objects.create(
        user=user,
        gmail_message_id="msg-123",
        gmail_thread_id="thr-123",
        sender_email="jobs@stripe.com",
        subject="Thanks for applying to Stripe",
        event_type=EmailEventType.APPLIED,
        ai_summary="Confirmed application to Stripe.",
        received_at=timezone.now(),
    )
    with pytest.raises(IntegrityError):
        EmailEvent.objects.create(
            user=user,
            gmail_message_id="msg-123",
            gmail_thread_id="thr-123",
            sender_email="jobs@stripe.com",
            subject="Thanks for applying to Stripe",
            event_type=EmailEventType.APPLIED,
            ai_summary="Duplicate delivery.",
            received_at=timezone.now(),
        )


@pytest.mark.django_db
def test_settings_endpoint_encrypts_and_masks_secrets():
    user = User.objects.create_user(email="settings@example.com")
    client = APIClient()
    client.force_authenticate(user=user)

    patch_resp = client.patch(
        reverse("auth-settings"),
        {
            "gemini_api_key": "AIzaSyTestSecretKey",
            "groq_api_key": "gsk_testSecretKey",
            "openrouter_api_key": "sk-or-secret",
            "opencode_api_key": "sk-oc-secret",
            "google_client_id": "12345.apps.googleusercontent.com",
            "google_client_secret": "GOCSPX-secret",
            "ollama_base_url": "http://host.docker.internal:11434",
            "ollama_model": "qwen3.5:2b",
            "default_backfill_days": 60,
            "notify_on_applied": True,
        },
        format="json",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.data["gemini_api_key_set"] is True
    assert patch_resp.data["groq_api_key_set"] is True
    assert patch_resp.data["openrouter_api_key_set"] is True
    assert patch_resp.data["opencode_api_key_set"] is True
    assert patch_resp.data["google_client_secret_set"] is True
    assert "AIzaSyTestSecretKey" not in str(patch_resp.data)
    assert "gsk_testSecretKey" not in str(patch_resp.data)
    assert "sk-or-secret" not in str(patch_resp.data)
    assert "sk-oc-secret" not in str(patch_resp.data)
    assert "GOCSPX-secret" not in str(patch_resp.data)

    cfg = IntegrationConfig.objects.get(user=user)
    assert decrypt_token(cfg.encrypted_gemini_api_key) == "AIzaSyTestSecretKey"
    assert decrypt_token(cfg.encrypted_groq_api_key) == "gsk_testSecretKey"
    assert decrypt_token(cfg.encrypted_openrouter_api_key) == "sk-or-secret"
    assert decrypt_token(cfg.encrypted_opencode_api_key) == "sk-oc-secret"
    assert decrypt_token(cfg.encrypted_google_client_secret) == "GOCSPX-secret"
