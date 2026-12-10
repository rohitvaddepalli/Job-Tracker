# System Design Document: Job Tracker

## 1. Core Technical Challenges & Zero-Budget Solutions

This document details the engineering design for the four core subsystems in Job Tracker—designed to run at **$0/month** with no credit card required: incremental Gmail polling, rate-limit-safe AI parsing, follow-up matching, and free notification delivery.

## 2. Gmail Synchronization Design (No-Billing Polling)

### 2.1 Incremental Sync via `historyId`
Instead of paying for or configuring Google Cloud Pub/Sub billing, Job Tracker uses **Celery Beat** to poll `users.history.list` every **2–3 minutes** on the free Gmail API Standard Tier (6,000 quota units/minute per user):

1. **Initial Onboarding:** Run `users.messages.list(q="newer_than:30d")` to backfill recent job emails, then store the latest `historyId` from `users.getProfile()`.
2. **Scheduled Delta Poll:** Every 2–3 minutes, Celery Beat runs `sync_gmail_account` which calls `users.history.list(startHistoryId=account.last_history_id, historyTypes=["messageAdded"])`. Each `history.list` call costs only 2 quota units—less than 0.05% of the free per-minute allowance.
3. **Manual Sync:** Users can click **Sync Now** (`POST /api/sync/trigger/`) to run an immediate delta check (rate-limited to 1 call per 60 seconds).
4. **Expired Cursor Recovery:** If Gmail returns `HTTP 404` (meaning `startHistoryId` is too old), fall back to a 7-day `users.messages.list` scan and reset `last_history_id`.

### 2.2 Idempotency & Concurrency Control
Overlapping manual syncs and scheduled polls must never process the same email twice:
- **Distributed Lock:** Acquire a short-lived lock `lock:gmail_sync:{account_id}` (TTL 60s) in Redis (or Postgres advisory lock if using Django-Q2) so concurrent sync tasks for the same user serialize cleanly.
- **Database Guard:** `EmailEvent` enforces `UNIQUE(user_id, gmail_message_id)`. If a worker encounters an `IntegrityError` on insert, it safely skips processing.

## 3. Two-Stage AI Parsing Pipeline (Free-Tier Safe)

### Stage 1: Fast Heuristic Pre-Filter (Zero Cost)
Before invoking an LLM, `ingestion/filters.py` scores each email:
- **Always Allow (Bypass Drop):** Sender domain matches known ATS providers (`greenhouse.io`, `lever.co`, `myworkday.com`, `ashbyhq.com`, `icims.com`, `smartrecruiters.com`, `bamboohr.com`, `workablemail.com`, `linkedin.com`) OR subject/body contains high-intent phrases (`application`, `interview`, `assessment`, `coding challenge`, `offer`, `unfortunately`, `moving forward`, `recruiter`).
- **Auto-Drop:** Emails with `List-Unsubscribe` headers from non-ATS domains, calendar acceptance replies (`Accepted:`), receipts/invoices, and OTP/2FA codes.
- **Expected Reduction:** Filters out ~80–85% of inbox noise before any LLM tokens are spent.

### Stage 2: Structured LLM Extraction with Free-Tier Fallback
Cleaned plain text (HTML stripped with BeautifulSoup, signatures trimmed, capped at 6,000 characters) is passed to **Google Gemini API (AI Studio Free Tier, no billing account linked)** with `response_mime_type="application/json"` and a Pydantic schema:

```python
class JobEmailExtraction(BaseModel):
    is_job_related: bool
    confidence: float  # 0.0 to 1.0
    company_name: str | None
    role_title: str | None
    event_type: Literal[
        "applied",
        "assessment",
        "interview",
        "offer",
        "rejected",
        "recruiter_reply",
        "other",
    ]
    action_required: bool
    deadline_iso: str | None
    summary: str  # Max 140 chars, factual 1-sentence summary
```

**Zero-Cost Rate-Limit Protection:**
- Throttle backfill LLM calls in Celery (`rate_limit="8/m"`) so 30-day onboarding scans stay within Gemini AI Studio's free RPM limit.
- If Gemini returns `HTTP 429`, automatically route the request to a **Groq Free Tier** adapter (30 RPM, 1,000 RPD, 200K TPD) or local **Ollama** instance before retrying.
- **ATS Domain Rule:** The system prompt explicitly instructs the model never to return `"Greenhouse"`, `"Workday"`, or `"Lever"` as `company_name`; it must extract the hiring employer from the subject line, greeting, or email footer.

## 4. Follow-Up Matching Engine

When `is_job_related == True` and `confidence >= 0.65`, `tracker/services.py` resolves the target `JobApplication` using a deterministic 4-tier cascade:

| Priority | Match Strategy | Action |
| :--- | :--- | :--- |
| **Tier 1** | Exact `gmail_thread_id` exists in `email_events` for this user | Link directly to that `application_id` |
| **Tier 2** | Normalized `company_name` matches exactly 1 open application for this user | Link to that `application_id` |
| **Tier 3** | PostgreSQL `TrigramSimilarity(normalized_company, extracted_company) >= 0.55` AND (1 open role OR role similarity `>= 0.45`) | Link to top-scoring `application_id` |
| **Tier 4** | Multiple open applications at same company with ambiguous role, OR no match on a follow-up | If `event_type == "applied"`, create new `JobApplication`; otherwise create a placeholder or mark `EmailEvent.needs_review = True` |

### Status Transition State Machine
To prevent out-of-order emails from regressing an application's status (for example, a delayed confirmation arriving after an interview invite), transitions follow a rank order:

`applied (1)` -> `assessment (2)` -> `interview (3)` -> `offer (4)`

- Terminal status `rejected` always overrides earlier stages unless the user manually locked the card (`is_status_locked = True`).
- `recruiter_reply` updates `last_activity_at` and triggers an alert without downgrading the current stage.

## 5. Free Notification Delivery Subsystem

| Event Type | Update Board? | In-App Toast & Bell | Web Push / Telegram ($0) |
| :--- | :--- | :--- | :--- |
| `applied` | Yes (create card) | Silent badge update | Off by default |
| `assessment` | Yes (move to Assessment) | High-priority alert | Instant push + deadline |
| `interview` | Yes (move to Interview) | High-priority alert | Instant push |
| `offer` | Yes (move to Offer) | High-priority alert | Instant push |
| `recruiter_reply` | Yes (bump activity) | High-priority alert | Instant push |
| `rejected` | Yes (move to Rejected) | Quiet notification | Optional (user setting) |

**Delivery Guarantees:**
1. Persist `Notification` row inside the same database transaction (`transaction.on_commit`) before publishing to Django Channels Redis layer.
2. Browser push notifications (`pywebpush` using self-generated VAPID keys) and optional Telegram Bot / Discord Webhook alerts run in a separate Celery task (`notifications.tasks.dispatch_external_alert`) with `max_retries=3` so slow endpoints never block email ingestion.

## 6. REST API Endpoints (DRF)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/auth/google/login/` | Redirect to Google OAuth consent screen |
| `GET` | `/api/auth/google/callback/` | Exchange code, encrypt tokens, trigger 30-day backfill |
| `POST` | `/api/sync/trigger/` | Manual inbox sync / 30-day backfill trigger |
| `GET` | `/api/sync/status/` | Current sync status and last run stats |
| `GET/POST` | `/api/applications/` | List (filterable by status/search) or manually create application |
| `GET/PATCH/DELETE` | `/api/applications/{id}/` | Detail with timeline events, status update (drag-and-drop), delete |
| `GET` | `/api/notifications/` | List unread & recent notifications |
| `POST` | `/api/notifications/{id}/read/` | Mark single notification read |
| `POST` | `/api/events/{id}/reassign/` | Manually link a "Needs Review" email event to an application |

## 7. Quotas & Failure Handling

- **Gmail API Quota:** 6,000 quota units/user/minute on Standard Tier ($0). During a 30-day backfill, throttle Celery tasks to stay well under per-minute limits.
- **Dead-Letter Queue (DLQ):** Failed Celery tasks after 3 exponential backoff retries (`10s`, `60s`, `300s`) are logged to a `FailedIngestionLog` table visible in Django Admin for inspection and replay.
- **Ghosted Auto-Detection:** A nightly Celery Beat task optionally flags `applied` jobs with zero activity for `> 30 days` with a visual "No response (30d+)" badge without deleting them.
