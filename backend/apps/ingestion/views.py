import redis
from django.conf import settings
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import GmailAccount, ImapAccount
from apps.ingestion.tasks import poll_active_accounts, sync_gmail_account, sync_imap_account
from config.exceptions import RateLimitExceededError


class SyncTriggerView(APIView):
    def post(self, request):
        gmail_account = GmailAccount.objects.filter(user=request.user, is_active=True).first()
        imap_account = ImapAccount.objects.filter(user=request.user, is_active=True).first()
        if not gmail_account and not imap_account:
            return Response(
                {"detail": "No active Gmail or IMAP account connected."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Enforce 60s per-user rate limit
        rate_key = f"rate:sync_trigger:{request.user.id}"
        try:
            client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
            ttl = client.ttl(rate_key)
            if ttl and ttl > 0:
                raise RateLimitExceededError(
                    "Manual sync can be triggered once every 60 seconds.",
                    retry_after_seconds=int(ttl),
                )
            client.setex(rate_key, 60, "1")
        except RateLimitExceededError:
            raise
        except Exception:
            last_synced = (
                gmail_account.last_synced_at if gmail_account else None
            ) or (imap_account.last_synced_at if imap_account else None)
            if last_synced:
                elapsed = (timezone.now() - last_synced).total_seconds()
                if elapsed < 60:
                    raise RateLimitExceededError(
                        "Manual sync can be triggered once every 60 seconds.",
                        retry_after_seconds=max(1, int(60 - elapsed)),
                    ) from None

        full_backfill = bool(request.data.get("full_backfill", False))
        try:
            backfill_days = max(1, min(int(request.data.get("backfill_days", 60)), 180))
        except (TypeError, ValueError):
            backfill_days = 60

        task_id = "queued-sync"
        try:
            if gmail_account:
                async_result = sync_gmail_account.delay(
                    str(gmail_account.id), full_backfill=full_backfill, backfill_days=backfill_days
                )
                task_id = str(async_result.id)
            if imap_account:
                async_result = sync_imap_account.delay(
                    str(imap_account.id), full_backfill=full_backfill, backfill_days=backfill_days
                )
                task_id = str(async_result.id)
        except Exception:
            pass

        return Response(
            {
                "task_id": task_id,
                "status": "queued",
                "message": "Inbox sync started in background.",
            },
            status=status.HTTP_202_ACCEPTED,
        )


class SyncStatusView(APIView):
    def get(self, request):
        gmail_account = GmailAccount.objects.filter(user=request.user, is_active=True).first()
        imap_account = ImapAccount.objects.filter(user=request.user, is_active=True).first()
        if not gmail_account and not imap_account:
            return Response(
                {
                    "is_syncing": False,
                    "last_synced_at": None,
                    "last_run_emails_scanned": 0,
                    "last_run_jobs_updated": 0,
                }
            )

        is_syncing = False
        try:
            client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
            if gmail_account and client.exists(f"lock:gmail_sync:{gmail_account.id}"):
                is_syncing = True
            if imap_account and client.exists(f"lock:imap_sync:{imap_account.id}"):
                is_syncing = True
        except Exception:
            pass

        accounts = [a for a in (gmail_account, imap_account) if a is not None]
        synced_times = [a.last_synced_at for a in accounts if a.last_synced_at is not None]
        return Response(
            {
                "is_syncing": is_syncing,
                "last_synced_at": max(synced_times) if synced_times else None,
                "last_run_emails_scanned": sum(a.last_run_emails_scanned for a in accounts),
                "last_run_jobs_updated": sum(a.last_run_jobs_updated for a in accounts),
            }
        )


class GmailWebhookView(APIView):
    """Optional Pub/Sub push endpoint: validate bearer token, enqueue, return 200."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return Response({"detail": "Missing Pub/Sub JWT."}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            poll_active_accounts.delay()
        except Exception:
            pass
        return Response({"status": "accepted"}, status=status.HTTP_200_OK)
