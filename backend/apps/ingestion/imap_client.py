import email
import imaplib
import logging
from datetime import timedelta
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime

from django.utils import timezone

from apps.accounts.crypto import decrypt_token

logger = logging.getLogger(__name__)


def _decode_mime_header(value: str | None) -> str:
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


def _extract_body_from_message(msg: email.message.Message) -> str:
    html_parts: list[str] = []
    text_parts: list[str] = []

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition") or "")
            if "attachment" in disposition.lower():
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if content_type == "text/html":
                html_parts.append(decoded)
            elif content_type == "text/plain":
                text_parts.append(decoded)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                html_parts.append(decoded)
            else:
                text_parts.append(decoded)

    return "\n".join(html_parts or text_parts)


def _connect_imap(
    host: str,
    port: int,
    username: str,
    password: str,
    use_ssl: bool = True,
    mailbox: str = "INBOX",
):
    client = (
        imaplib.IMAP4_SSL(host, port, timeout=15)
        if use_ssl
        else imaplib.IMAP4(host, port, timeout=15)
    )
    client.login(username, password)
    status, _ = client.select(mailbox or "INBOX", readonly=True)
    if status != "OK":
        client.logout()
        raise ValueError(f"Could not open mailbox '{mailbox}'.")
    return client


def test_imap_connection(
    host: str,
    port: int,
    username: str,
    password: str,
    use_ssl: bool = True,
    mailbox: str = "INBOX",
) -> None:
    client = _connect_imap(host, port, username, password, use_ssl=use_ssl, mailbox=mailbox)
    try:
        client.noop()
    finally:
        try:
            client.logout()
        except Exception:
            pass


def fetch_imap_messages(
    account,
    backfill_days: int = 60,
    full_backfill: bool = False,
) -> tuple[list[tuple[int, dict]], int | None]:
    """Fetch recent/new messages from an ImapAccount, returning (items, max_uid)."""
    password = decrypt_token(account.encrypted_password)
    if not password:
        raise ValueError("IMAP password is missing or could not be decrypted.")

    client = _connect_imap(
        host=account.imap_host,
        port=account.imap_port,
        username=account.username,
        password=password,
        use_ssl=account.use_ssl,
        mailbox=account.mailbox,
    )

    results: list[tuple[int, dict]] = []
    max_uid = account.last_uid
    try:
        if not full_backfill and account.last_uid:
            criteria = f"UID {account.last_uid + 1}:*"
        else:
            since_date = (timezone.now() - timedelta(days=backfill_days)).strftime("%d-%b-%Y")
            criteria = f"SINCE {since_date}"

        status, data = client.uid("search", None, criteria)
        if status != "OK" or not data or not data[0]:
            return [], max_uid

        uids = [int(u) for u in data[0].split() if u.isdigit()]
        if not full_backfill and account.last_uid:
            uids = [u for u in uids if u > account.last_uid]

        # Cap per-run fetch to avoid huge memory/API bursts
        for uid in uids[-200:]:
            if max_uid is None or uid > max_uid:
                max_uid = uid
            f_status, msg_data = client.uid("fetch", str(uid), "(RFC822)")
            if f_status != "OK" or not msg_data:
                continue
            raw_bytes = None
            for part in msg_data:
                if isinstance(part, tuple) and len(part) >= 2:
                    raw_bytes = part[1]
                    break
            if not raw_bytes:
                continue

            msg = email.message_from_bytes(raw_bytes)
            sender_name, sender_email = parseaddr(msg.get("From", ""))
            subject = _decode_mime_header(msg.get("Subject"))
            raw_msg_id = (msg.get("Message-ID") or f"imap-{account.id}-{uid}").strip()
            references = (msg.get("References") or "").split()
            in_reply_to = (msg.get("In-Reply-To") or "").strip()
            thread_id = (references[0] if references else in_reply_to) or raw_msg_id

            received_at = timezone.now()
            date_hdr = msg.get("Date")
            if date_hdr:
                try:
                    parsed_dt = parsedate_to_datetime(date_hdr)
                    if parsed_dt is not None:
                        received_at = (
                            timezone.make_aware(parsed_dt)
                            if timezone.is_naive(parsed_dt)
                            else parsed_dt
                        )
                except Exception:
                    pass

            headers = {k: _decode_mime_header(v) for k, v in msg.items()}
            raw_body = _extract_body_from_message(msg)
            snippet = " ".join(raw_body.split())[:200]

            results.append(
                (
                    uid,
                    {
                        "message_id": raw_msg_id[:128],
                        "thread_id": thread_id[:128],
                        "sender_email": (sender_email or "").lower(),
                        "sender_name": _decode_mime_header(sender_name),
                        "subject": subject,
                        "headers": headers,
                        "snippet": snippet,
                        "raw_body": raw_body,
                        "received_at": received_at,
                    },
                )
            )
    finally:
        try:
            client.logout()
        except Exception:
            pass

    return results, max_uid
