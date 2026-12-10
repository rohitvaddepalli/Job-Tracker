import base64
from datetime import UTC, datetime
from email.utils import parseaddr, parsedate_to_datetime

from django.conf import settings
from django.utils import timezone
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from apps.accounts.crypto import decrypt_token, encrypt_token
from apps.accounts.models import GmailAccount


def build_gmail_service(account: GmailAccount):
    access_token = decrypt_token(account.encrypted_access_token)
    refresh_token = decrypt_token(account.encrypted_refresh_token)

    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
    )

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        account.encrypted_access_token = encrypt_token(creds.token)
        if creds.expiry:
            expiry = creds.expiry
            if timezone.is_naive(expiry):
                expiry = timezone.make_aware(expiry, UTC)
            account.token_expires_at = expiry
        account.save(update_fields=["encrypted_access_token", "token_expires_at", "updated_at"])

    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _decode_part_body(part: dict) -> str:
    data = part.get("body", {}).get("data")
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def extract_message_metadata(raw_msg: dict) -> dict:
    """Extract headers and raw body in memory without persisting raw body."""
    payload = raw_msg.get("payload", {})
    headers = {h["name"]: h["value"] for h in payload.get("headers", []) if "name" in h}
    headers_lower = {k.lower(): v for k, v in headers.items()}

    sender_name, sender_email = parseaddr(headers_lower.get("from", ""))
    subject = headers_lower.get("subject", "(No Subject)")
    date_str = headers_lower.get("date", "")
    try:
        received_at = parsedate_to_datetime(date_str)
        if timezone.is_naive(received_at):
            received_at = timezone.make_aware(received_at, UTC)
    except Exception:
        internal_ms = int(raw_msg.get("internalDate", 0) or 0)
        received_at = (
            datetime.fromtimestamp(internal_ms / 1000.0, tz=UTC)
            if internal_ms
            else timezone.now()
        )

    body_text = ""
    body_html = ""

    def _walk(parts: list[dict]):
        nonlocal body_text, body_html
        for part in parts:
            mime = part.get("mimeType", "")
            if mime == "text/plain" and not body_text:
                body_text = _decode_part_body(part)
            elif mime == "text/html" and not body_html:
                body_html = _decode_part_body(part)
            elif "parts" in part:
                _walk(part["parts"])

    if "parts" in payload:
        _walk(payload["parts"])
    else:
        mime = payload.get("mimeType", "")
        if mime == "text/html":
            body_html = _decode_part_body(payload)
        else:
            body_text = _decode_part_body(payload)

    return {
        "gmail_message_id": raw_msg["id"],
        "gmail_thread_id": raw_msg.get("threadId", raw_msg["id"]),
        "sender_name": sender_name or sender_email.split("@")[0],
        "sender_email": sender_email or "unknown@example.com",
        "subject": subject,
        "headers": headers_lower,
        "snippet": raw_msg.get("snippet", ""),
        "raw_body": body_html or body_text,
        "received_at": received_at,
    }
