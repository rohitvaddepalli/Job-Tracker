# API Specification & Zero-Budget Integration Guide: Job Tracker

**Base URL (Local):** `http://localhost:8000/api`  
**Base URL (Production):** `https://api.jobtracker.app/api`  
**Auth Mechanism:** `HttpOnly`, `Secure`, `SameSite=Lax` JWT cookies (`access_token`, `refresh_token`)  
**Total API Budget:** **$0 / month** (all external APIs operate strictly on free tiers with no credit card required)

## 1. Zero-Budget External API Stack ($0 Forever)

Every external dependency in Job Tracker has a verified free tier that covers personal use and small user bases without incurring billing charges.

| Capability | Primary Free API | Free Tier Allowance | Card Required? | Fallback / Zero-Cost Safeguard |
| :--- | :--- | :--- | :--- | :--- |
| **Email Reading** | **Gmail API (Standard Tier)** | 1,200,000 quota units/min per project; 6,000 units/min per user ($0) | No | Stay in OAuth "Testing" mode (up to 100 test users) to avoid CASA security audit fees. |
| **Real-Time Inbox Sync** | **Celery Beat Incremental Polling** (`users.history.list` every 2–3 min) | Uses Gmail Standard Tier quota ($0) | No | Avoids Google Cloud Pub/Sub billing setup. If you already have GCP free tier, Pub/Sub includes 10 GiB/month free. |
| **AI Email Parsing** | **Google Gemini API (AI Studio Free Tier)** | Free input/output tokens on Flash & Flash-Lite models (per-project RPM/RPD limits) | No | Never link a billing account to the AI Studio project. On `HTTP 429`, automatically fall back to **Groq Free Tier** (30 RPM, 1,000 RPD, 200K TPD) or local **Ollama**. |
| **Browser Push Alerts** | **Web Push API (`pywebpush`)** | Unlimited push messages using self-generated VAPID keys ($0) | No | No Firebase Blaze plan needed. |
| **Instant Mobile Alerts** | **Telegram Bot API** (or Discord Webhook) | Unlimited personal bot messages ($0) | No | Send instant follow-up alerts to your phone in 5 lines of Python. |
| **Database & Queue** | **Neon / Supabase PostgreSQL** + **Upstash Redis** (or **Django-Q2** on Postgres) | Generous free tiers with `pg_trgm` support | No | Using Django-Q2 with PostgreSQL as the broker removes the need for Redis entirely on $0 hosting. |

## 2. Authentication & Gmail OAuth Endpoints

### `GET /api/auth/google/login/`
Redirects the browser to Google's OAuth 2.0 consent screen requesting `openid email profile` and `https://www.googleapis.com/auth/gmail.readonly`.

### `GET /api/auth/google/callback/?code=<auth_code>&state=<csrf_state>`
Exchanges the authorization code for Google tokens, encrypts `access_token` and `refresh_token` with Fernet, sets `HttpOnly` JWT cookies, triggers an asynchronous 30-day backfill task, and redirects to the React dashboard (`/`).

### `GET /api/auth/me/`
Returns the authenticated user profile and Gmail connection health.

```json
{
  "id": "b6d1f3e2-4a9c-4e1a-9f8e-11a2b3c4d5e6",
  "email": "developer@gmail.com",
  "gmail_connected": true,
  "sync_mode": "polling",
  "last_synced_at": "2026-12-10T06:00:00Z",
  "notification_preferences": {
    "web_push_enabled": true,
    "telegram_chat_id": null,
    "notify_on_applied": false,
    "notify_on_rejected": false
  }
}
```

### `POST /api/auth/gmail/disconnect/`
Revokes the Google OAuth token, marks `GmailAccount.is_active = False`, and stops background polling. Returns `204 No Content`.

## 3. Sync & Ingestion Endpoints

### `POST /api/sync/trigger/`
Manually triggers a background incremental sync (or 30-day backfill when `{"full_backfill": true}` is passed). Rate-limited to once per 60 seconds per user.

**Response (`202 Accepted`):**
```json
{
  "task_id": "c7a19e20-5c11-4b23-8f31-99e1a0b2c3d4",
  "status": "queued",
  "message": "Inbox sync started in background."
}
```

### `GET /api/sync/status/`
Returns the current sync state and how many emails were processed in the latest run.

```json
{
  "is_syncing": false,
  "last_synced_at": "2026-12-10T06:02:14Z",
  "last_run_emails_scanned": 14,
  "last_run_jobs_updated": 2
}
```

### `POST /api/webhooks/gmail/` *(Optional — only if using GCP Pub/Sub)*
Receives Google Cloud Pub/Sub push notifications, validates the Google OIDC JWT, enqueues `process_gmail_history`, and immediately returns `200 OK`.

## 4. Job Applications API (DRF)

### `GET /api/applications/`
Lists all tracked job applications for the authenticated user, ordered by `last_activity_at DESC`.

**Query Parameters:**

| Parameter | Type | Example | Description |
| :--- | :--- | :--- | :--- |
| `status` | string | `interview` | Filter by `applied`, `assessment`, `interview`, `offer`, `rejected`, `ghosted` |
| `search` | string | `stripe` | Case-insensitive search across `company_name`, `role_title`, and `notes` |
| `action_required` | boolean | `true` | Return only applications with pending follow-up actions |
| `page` | integer | `1` | Pagination (default 50 items per page) |

**Response (`200 OK`):**
```json
{
  "count": 1,
  "results": [
    {
      "id": "a1b2c3d4-0000-4000-8000-000000000001",
      "company_name": "Stripe",
      "role_title": "Backend Engineer (Python / Django)",
      "status": "interview",
      "is_status_locked": false,
      "source_platform": "Greenhouse",
      "location": "Bengaluru / Hybrid",
      "action_required": true,
      "next_deadline": "2026-12-12T10:30:00Z",
      "email_count": 2,
      "latest_summary": "Hiring manager invited you to a 60-min Python & System Design screen.",
      "applied_at": "2026-12-07T09:15:00Z",
      "last_activity_at": "2026-12-10T05:45:00Z"
    }
  ]
}
```

### `POST /api/applications/`
Manually creates a job application card.

**Request Body:**
```json
{
  "company_name": "Razorpay",
  "role_title": "Python Full Stack Engineer",
  "status": "applied",
  "location": "Hyderabad / Remote",
  "job_url": "https://razorpay.com/jobs/12345"
}
```

### `GET /api/applications/{id}/`
Returns full application details plus its chronological `events` array (`EmailEvent` objects, newest first) and a computed `gmail_thread_url`.

### `PATCH /api/applications/{id}/`
Updates status (used by React Kanban drag-and-drop), `notes`, `action_required`, or `is_status_locked`.

**Request Body:**
```json
{
  "status": "interview",
  "is_status_locked": true
}
```

### `DELETE /api/applications/{id}/`
Deletes the application and cascades to its notifications (linked `EmailEvent` rows keep `gmail_message_id` with `application_id = NULL` so the email is not re-imported on the next sync). Returns `204 No Content`.

### `GET /api/applications/stats/`
Returns pre-aggregated KPI counts for the dashboard header strip.

```json
{
  "total_applications": 24,
  "active_pipelines": 6,
  "response_rate_pct": 41.7,
  "action_required_count": 2,
  "by_status": {
    "applied": 14,
    "assessment": 3,
    "interview": 3,
    "offer": 1,
    "rejected": 3
  }
}
```

## 5. Email Events & Manual Reassignment

### `GET /api/events/?needs_review=true`
Lists ambiguous follow-up emails that could not be automatically matched (e.g., multiple open applications at the same company).

### `POST /api/events/{id}/reassign/`
Links an `EmailEvent` to a user-selected `JobApplication` and clears `needs_review`.

**Request Body:**
```json
{
  "application_id": "a1b2c3d4-0000-4000-8000-000000000001"
}
```

## 6. Notifications & Web Push API

### `GET /api/notifications/`
Returns the 50 most recent notifications plus `unread_count`.

### `POST /api/notifications/{id}/read/`
Marks a single notification as read.

### `POST /api/notifications/read-all/`
Marks all unread notifications for the user as read.

### `POST /api/notifications/push-subscribe/`
Saves the browser's `PushSubscription` object (`endpoint`, `keys.p256dh`, `keys.auth`) for zero-cost `pywebpush` alerts.

## 7. Real-Time WebSocket Contract (Django Channels)

**Endpoint:** `wss://api.jobtracker.app/ws/notifications/`  
**Auth:** Reads the `HttpOnly` JWT cookie automatically during the ASGI handshake and subscribes the socket to channel group `user_<user_id>`.

**Server-to-Client Events:**

```json
{
  "type": "notification_new",
  "payload": {
    "notification_id": "f9e8d7c6-1111-4222-8333-444455556666",
    "application_id": "a1b2c3d4-0000-4000-8000-000000000001",
    "company_name": "Stripe",
    "new_status": "interview",
    "event_type": "interview",
    "title": "Interview Invite · Stripe",
    "body": "Hiring manager invited you to a 60-min Python & System Design screen.",
    "created_at": "2026-12-10T05:45:02Z"
  }
}
```

When React receives `notification_new`, it displays a live toast and runs `queryClient.invalidateQueries({ queryKey: ['applications'] })` to refresh the Kanban board automatically.

## 8. Error Format & Rate-Limit Guardrails

All `4xx`/`5xx` API responses follow a uniform DRF error envelope:

```json
{
  "error": {
    "code": "rate_limit_exceeded",
    "message": "Manual sync can be triggered once every 60 seconds.",
    "retry_after_seconds": 42
  }
}
```

**Zero-Cost Rate-Limit Guardrails in Celery:**
- Pre-filter emails in Python before any LLM call (eliminates ~80–85% of inbox traffic).
- Throttle LLM parsing tasks to `rate_limit="8/m"` during 30-day backfills to stay comfortably inside Gemini AI Studio's free RPM ceiling.
- Automatically route `HTTP 429` responses to the Groq free-tier fallback adapter before retrying with exponential backoff.
