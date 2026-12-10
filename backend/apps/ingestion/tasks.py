import logging
from datetime import timedelta

import redis
from celery import shared_task
from django.conf import settings
from django.utils import timezone
from googleapiclient.errors import HttpError

from apps.accounts.crypto import decrypt_token
from apps.accounts.models import GmailAccount, ImapAccount, IntegrationConfig
from apps.ingestion.cleaner import clean_email_body
from apps.ingestion.filters import is_ats_domain, should_process_email
from apps.ingestion.gmail_client import build_gmail_service, extract_message_metadata
from apps.ingestion.imap_client import fetch_imap_messages
from apps.ingestion.models import FailedIngestionLog
from apps.ingestion.parser import parse_job_email
from apps.tracker.models import ApplicationStatus, EmailEvent, JobApplication
from apps.tracker.services import upsert_application_from_event

logger = logging.getLogger(__name__)

ATS_PLATFORM_MAP = {
    "greenhouse.io": "Greenhouse",
    "lever.co": "Lever",
    "myworkday.com": "Workday",
    "ashbyhq.com": "Ashby",
    "icims.com": "iCIMS",
    "smartrecruiters.com": "SmartRecruiters",
    "bamboohr.com": "BambooHR",
    "workablemail.com": "Workable",
    "linkedin.com": "LinkedIn",
}


def _infer_source_platform(sender_email: str) -> str | None:
    domain = sender_email.lower().split("@")[-1] if "@" in sender_email else ""
    for ats_domain, label in ATS_PLATFORM_MAP.items():
        if domain == ats_domain or domain.endswith(f".{ats_domain}"):
            return label
    return None


def _get_redis_client():
    return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)


def _get_llm_config_for_user(user_id) -> dict | None:
    cfg = IntegrationConfig.objects.filter(user_id=user_id).first()
    if not cfg:
        return None
    return {
        "gemini_api_key": decrypt_token(cfg.encrypted_gemini_api_key)
        if cfg.encrypted_gemini_api_key
        else "",
        "groq_api_key": decrypt_token(cfg.encrypted_groq_api_key)
        if cfg.encrypted_groq_api_key
        else "",
        "openrouter_api_key": decrypt_token(cfg.encrypted_openrouter_api_key)
        if cfg.encrypted_openrouter_api_key
        else "",
        "opencode_api_key": decrypt_token(cfg.encrypted_opencode_api_key)
        if cfg.encrypted_opencode_api_key
        else "",
        "ollama_base_url": cfg.ollama_base_url,
        "ollama_model": cfg.ollama_model,
    }


@shared_task
def poll_active_accounts() -> int:
    """Celery Beat task: enqueue incremental sync for every active Gmail and IMAP account."""
    gmail_ids = list(GmailAccount.objects.filter(is_active=True).values_list("id", flat=True))
    for account_id in gmail_ids:
        sync_gmail_account.delay(str(account_id), full_backfill=False)

    imap_ids = list(ImapAccount.objects.filter(is_active=True).values_list("id", flat=True))
    for account_id in imap_ids:
        sync_imap_account.delay(str(account_id), full_backfill=False)

    return len(gmail_ids) + len(imap_ids)


@shared_task(bind=True, max_retries=3)
def process_single_gmail_message(
    self,
    account_id: str,
    gmail_message_id: str,
) -> bool:
    """Fetch a single Gmail message, pre-filter, clean HTML in RAM, parse via LLM, and upsert."""
    account = GmailAccount.objects.select_related("user").filter(
        id=account_id, is_active=True
    ).first()
    if not account:
        return False

    if EmailEvent.objects.filter(
        user_id=account.user_id, gmail_message_id=gmail_message_id
    ).exists():
        return False

    try:
        service = build_gmail_service(account)
        raw_msg = (
            service.users()
            .messages()
            .get(userId="me", id=gmail_message_id, format="full")
            .execute()
        )
        meta = extract_message_metadata(raw_msg)
        raw_body = meta.pop("raw_body", "")

        if not should_process_email(
            sender_email=meta["sender_email"],
            subject=meta["subject"],
            headers=meta["headers"],
            snippet=meta["snippet"],
        ):
            del raw_body
            return False

        cleaned_body = clean_email_body(raw_body)
        del raw_body  # Discard raw HTML/text immediately from RAM

        llm_config = _get_llm_config_for_user(account.user_id)

        extraction, needs_review_override = parse_job_email(
            sender_name=meta["sender_name"],
            sender_email=meta["sender_email"],
            subject=meta["subject"],
            received_at_iso=meta["received_at"].isoformat(),
            cleaned_body=cleaned_body,
            llm_config=llm_config,
        )
        del cleaned_body

        if not extraction.is_job_related and not is_ats_domain(meta["sender_email"]):
            return False

        event = upsert_application_from_event(
            user_id=account.user_id,
            gmail_message_id=meta["gmail_message_id"],
            gmail_thread_id=meta["gmail_thread_id"],
            sender_name=meta["sender_name"],
            sender_email=meta["sender_email"],
            subject=meta["subject"],
            received_at=meta["received_at"],
            extraction=extraction,
            source_platform=_infer_source_platform(meta["sender_email"]),
            needs_review_override=needs_review_override,
        )
        return event is not None
    except Exception as exc:
        retry_delays = [10, 60, 300]
        if self.request.retries < self.max_retries:
            delay = retry_delays[min(self.request.retries, len(retry_delays) - 1)]
            raise self.retry(exc=exc, countdown=delay) from exc

        FailedIngestionLog.objects.create(
            user_id=account.user_id,
            gmail_message_id=gmail_message_id,
            error_message=str(exc)[:2000],
            retry_count=self.request.retries,
        )
        logger.exception("Message %s moved to FailedIngestionLog DLQ.", gmail_message_id)
        return False


@shared_task(rate_limit="25/m")
def process_backfill_message(account_id: str, gmail_message_id: str) -> bool:
    """Rate-limited wrapper for 30-day backfill to stay within Gemini AI Studio free RPM."""
    return process_single_gmail_message(account_id, gmail_message_id)


@shared_task
def sync_gmail_account(
    account_id: str, full_backfill: bool = False, backfill_days: int = 60
) -> dict:
    """Incremental Gmail sync using users.history.list (or 60d backfill / 7d recovery)."""
    account = GmailAccount.objects.filter(id=account_id, is_active=True).first()
    if not account:
        return {"scanned": 0, "queued": 0}

    lock = None
    try:
        client = _get_redis_client()
        lock = client.lock(f"lock:gmail_sync:{account_id}", timeout=60)
        if not lock.acquire(blocking=False):
            return {"scanned": 0, "queued": 0, "skipped": "locked"}
    except Exception:
        lock = None

    try:
        service = build_gmail_service(account)
        message_ids: list[str] = []

        if full_backfill or not account.last_history_id:
            days = max(1, min(int(backfill_days), 180))
            query = f"newer_than:{days}d"
            page_token = None
            while len(message_ids) < 500:
                resp = (
                    service.users()
                    .messages()
                    .list(userId="me", q=query, maxResults=200, pageToken=page_token)
                    .execute()
                )
                message_ids.extend(m["id"] for m in resp.get("messages", []))
                page_token = resp.get("nextPageToken")
                if not page_token:
                    break
            profile = service.users().getProfile(userId="me").execute()
            account.last_history_id = str(profile.get("historyId", ""))
        else:
            try:
                resp = (
                    service.users()
                    .history()
                    .list(
                        userId="me",
                        startHistoryId=account.last_history_id,
                        historyTypes=["messageAdded"],
                    )
                    .execute()
                )
                for record in resp.get("history", []):
                    for added in record.get("messagesAdded", []):
                        msg = added.get("message", {})
                        if "id" in msg:
                            message_ids.append(msg["id"])
                if resp.get("historyId"):
                    account.last_history_id = str(resp["historyId"])
            except HttpError as http_err:
                if http_err.resp.status == 404:
                    # Expired historyId cursor recovery: 7-day scan
                    resp = (
                        service.users()
                        .messages()
                        .list(userId="me", q="newer_than:7d", maxResults=100)
                        .execute()
                    )
                    message_ids = [m["id"] for m in resp.get("messages", [])]
                    profile = service.users().getProfile(userId="me").execute()
                    account.last_history_id = str(profile.get("historyId", ""))
                else:
                    raise

        existing_ids = set(
            EmailEvent.objects.filter(
                user_id=account.user_id, gmail_message_id__in=message_ids
            ).values_list("gmail_message_id", flat=True)
        )
        new_ids = [mid for mid in dict.fromkeys(message_ids) if mid not in existing_ids]

        for mid in new_ids:
            if full_backfill:
                process_backfill_message.delay(str(account.id), mid)
            else:
                process_single_gmail_message.delay(str(account.id), mid)

        account.last_synced_at = timezone.now()
        account.last_run_emails_scanned = len(message_ids)
        account.last_run_jobs_updated = len(new_ids)
        account.save(
            update_fields=[
                "last_history_id",
                "last_synced_at",
                "last_run_emails_scanned",
                "last_run_jobs_updated",
                "updated_at",
            ]
        )
        return {"scanned": len(message_ids), "queued": len(new_ids)}
    finally:
        if lock:
            try:
                lock.release()
            except Exception:
                pass


@shared_task
def sync_imap_account(
    account_id: str, full_backfill: bool = False, backfill_days: int = 60
) -> dict:
    """Incremental IMAP sync using UID tracking (or 60d backfill)."""
    account = ImapAccount.objects.select_related("user").filter(
        id=account_id, is_active=True
    ).first()
    if not account:
        return {"scanned": 0, "updated": 0}

    lock = None
    try:
        client = _get_redis_client()
        lock = client.lock(f"lock:imap_sync:{account_id}", timeout=120)
        if not lock.acquire(blocking=False):
            return {"scanned": 0, "updated": 0, "skipped": "locked"}
    except Exception:
        lock = None

    try:
        items, max_uid = fetch_imap_messages(
            account,
            backfill_days=max(1, min(int(backfill_days), 180)),
            full_backfill=full_backfill,
        )
        llm_config = _get_llm_config_for_user(account.user_id)
        updated_count = 0

        for _uid, meta in items:
            msg_id = meta["message_id"]
            if EmailEvent.objects.filter(
                user_id=account.user_id, gmail_message_id=msg_id
            ).exists():
                continue

            raw_body = meta.pop("raw_body", "")
            if not should_process_email(
                sender_email=meta["sender_email"],
                subject=meta["subject"],
                headers=meta["headers"],
                snippet=meta["snippet"],
            ):
                del raw_body
                continue

            cleaned_body = clean_email_body(raw_body)
            del raw_body

            extraction, needs_review_override = parse_job_email(
                sender_name=meta["sender_name"],
                sender_email=meta["sender_email"],
                subject=meta["subject"],
                received_at_iso=meta["received_at"].isoformat(),
                cleaned_body=cleaned_body,
                llm_config=llm_config,
            )
            del cleaned_body

            if not extraction.is_job_related and not is_ats_domain(meta["sender_email"]):
                continue

            event = upsert_application_from_event(
                user_id=account.user_id,
                gmail_message_id=msg_id,
                gmail_thread_id=meta["thread_id"],
                sender_name=meta["sender_name"],
                sender_email=meta["sender_email"],
                subject=meta["subject"],
                received_at=meta["received_at"],
                extraction=extraction,
                source_platform=_infer_source_platform(meta["sender_email"]),
                needs_review_override=needs_review_override,
            )
            if event is not None:
                updated_count += 1

        account.last_uid = max_uid
        account.last_synced_at = timezone.now()
        account.last_run_emails_scanned = len(items)
        account.last_run_jobs_updated = updated_count
        account.save(
            update_fields=[
                "last_uid",
                "last_synced_at",
                "last_run_emails_scanned",
                "last_run_jobs_updated",
                "updated_at",
            ]
        )
        return {"scanned": len(items), "updated": updated_count}
    finally:
        if lock:
            try:
                lock.release()
            except Exception:
                pass


@shared_task
def flag_ghosted_applications() -> int:
    """Nightly task: flag applied jobs with >30 days of inactivity as ghosted."""
    cutoff = timezone.now() - timedelta(days=30)
    updated = JobApplication.objects.filter(
        status=ApplicationStatus.APPLIED,
        is_status_locked=False,
        last_activity_at__lt=cutoff,
    ).update(status=ApplicationStatus.GHOSTED, updated_at=timezone.now())
    return updated
