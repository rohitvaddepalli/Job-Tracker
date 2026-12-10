import json
from unittest.mock import patch

from django.test import override_settings

from apps.ingestion.cleaner import clean_email_body
from apps.ingestion.filters import should_process_email
from apps.ingestion.parser import parse_job_email


def test_prefilter_drops_marketing_otp_receipts_and_calendar():
    assert not should_process_email(
        sender_email="deals@shop.com",
        subject="50% off summer sale!",
        headers={"List-Unsubscribe": "<mailto:unsub@shop.com>"},
    )
    assert not should_process_email(
        sender_email="security@bank.com",
        subject="Your OTP verification code is 123456",
    )
    assert not should_process_email(
        sender_email="billing@cloud.com",
        subject="Invoice and payment received for December",
    )
    assert not should_process_email(
        sender_email="colleague@company.com",
        subject="Accepted: Team Sync",
    )


def test_prefilter_allows_ats_and_high_intent():
    assert should_process_email(
        sender_email="no-reply@greenhouse.io",
        subject="Update from Stripe",
        headers={"List-Unsubscribe": "<mailto:unsub@greenhouse.io>"},
    )
    assert should_process_email(
        sender_email="recruiter@acme.com",
        subject="Invitation to Interview — Backend Engineer",
    )


def test_clean_email_body_strips_html_and_truncates():
    html = (
        "<html><head><style>.a{color:red}</style></head>"
        "<body><script>alert(1)</script><p>Thank you for applying to Stripe.</p></body></html>"
    )
    cleaned = clean_email_body(html)
    assert "Thank you for applying to Stripe." in cleaned
    assert "<script>" not in cleaned
    assert "alert(1)" not in cleaned

    huge = "A" * 10000
    assert len(clean_email_body(huge)) == 6000


@override_settings(GEMINI_API_KEY="fake-gemini", GROQ_API_KEY="fake-groq")
def test_parser_falls_back_to_groq_on_429():
    groq_payload = json.dumps(
        {
            "is_job_related": True,
            "confidence": 0.94,
            "company_name": "Stripe",
            "role_title": "Backend Engineer",
            "event_type": "interview",
            "action_required": True,
            "deadline_iso": None,
            "summary": "Stripe invited you to a 60-minute technical screen.",
        }
    )
    with (
        patch(
            "apps.ingestion.parser._call_gemini",
            side_effect=Exception("429 RESOURCE_EXHAUSTED"),
        ),
        patch("apps.ingestion.parser._call_groq", return_value=groq_payload) as mock_groq,
    ):
        extraction, needs_review = parse_job_email(
            sender_name="Greenhouse",
            sender_email="no-reply@greenhouse.io",
            subject="Interview invite from Stripe",
            received_at_iso="2026-12-10T06:00:00Z",
            cleaned_body="Hi, Stripe would like to schedule an interview.",
        )

    assert mock_groq.called
    assert extraction.is_job_related is True
    assert extraction.company_name == "Stripe"
    assert extraction.event_type == "interview"
    assert needs_review is False


@override_settings(GEMINI_API_KEY="fake-gemini", GROQ_API_KEY="")
def test_parser_low_confidence_gate():
    low_conf = json.dumps(
        {
            "is_job_related": True,
            "confidence": 0.45,
            "company_name": "Acme",
            "role_title": "Engineer",
            "event_type": "other",
            "action_required": False,
            "deadline_iso": None,
            "summary": "Uncertain message.",
        }
    )
    with patch("apps.ingestion.parser._call_gemini", return_value=low_conf):
        ext_non_ats, review_non_ats = parse_job_email(
            "Newsletter", "news@random.com", "Weekly", "2026-12-10T00:00:00Z", "Hello"
        )
        assert ext_non_ats.is_job_related is False
        assert review_non_ats is False

        ext_ats, review_ats = parse_job_email(
            "Lever", "no-reply@lever.co", "Update", "2026-12-10T00:00:00Z", "Hello"
        )
        assert ext_ats.is_job_related is True
        assert review_ats is True


@override_settings(
    GEMINI_API_KEY="",
    GROQ_API_KEY="",
    OLLAMA_BASE_URL="http://localhost:11434",
    OLLAMA_MODEL="qwen3.5:2b",
)
def test_parser_uses_ollama_when_cloud_keys_absent():
    ollama_payload = json.dumps(
        {
            "is_job_related": True,
            "confidence": 0.91,
            "company_name": "Linear",
            "role_title": "Full Stack Engineer",
            "event_type": "applied",
            "action_required": False,
            "deadline_iso": None,
            "summary": "Application confirmed for Full Stack Engineer at Linear.",
        }
    )
    with patch("apps.ingestion.parser._call_ollama", return_value=ollama_payload) as mock_ollama:
        extraction, needs_review = parse_job_email(
            sender_name="Linear",
            sender_email="jobs@linear.app",
            subject="Thanks for applying to Linear",
            received_at_iso="2026-12-10T06:00:00Z",
            cleaned_body="We received your application.",
        )

    assert mock_ollama.called
    assert extraction.company_name == "Linear"
    assert extraction.event_type == "applied"
    assert needs_review is False


@override_settings(
    GEMINI_API_KEY="",
    GROQ_API_KEY="",
    OPENROUTER_API_KEY="sk-or-test",
    OPENCODE_API_KEY="sk-oc-test",
    OLLAMA_BASE_URL="",
)
def test_parser_falls_back_from_openrouter_to_opencode():
    opencode_payload = json.dumps(
        {
            "is_job_related": True,
            "confidence": 0.92,
            "company_name": "Vercel",
            "role_title": "DX Engineer",
            "event_type": "interview",
            "action_required": True,
            "deadline_iso": None,
            "summary": "Vercel scheduled an introductory interview.",
        }
    )
    with (
        patch("apps.ingestion.parser._call_openrouter", side_effect=Exception("429")),
        patch("apps.ingestion.parser._call_opencode", return_value=opencode_payload) as mock_oc,
    ):
        extraction, needs_review = parse_job_email(
            sender_name="Vercel",
            sender_email="jobs@vercel.com",
            subject="Interview with Vercel",
            received_at_iso="2026-12-10T06:00:00Z",
            cleaned_body="Let's schedule your interview.",
        )

    assert mock_oc.called
    assert extraction.company_name == "Vercel"
    assert extraction.event_type == "interview"
    assert needs_review is False
