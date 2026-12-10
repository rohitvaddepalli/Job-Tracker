# Architecture Specification: Job Tracker

**Stack:** PostgreSQL 16 + Django 5 (DRF, Celery, Channels) + Redis 7 + ReactJS (Vite, TypeScript, Tailwind CSS)  
**Target Operating Cost:** **$0 / month** (free-tier external APIs and zero-card infrastructure)

## 1. Architectural Overview

Job Tracker uses a **decoupled, event-driven modular monolith** architecture. A single Django backend owns authentication, REST APIs, WebSocket notifications, and Celery background workers, while a ReactJS single-page application (SPA) provides the interactive Kanban and timeline interface.

To stay strictly on a **$0 budget without requiring a Google Cloud billing account**, Job Tracker replaces Google Cloud Pub/Sub push webhooks with **Celery Beat incremental polling** (`users.history.list` every 2–3 minutes) against the free Gmail API Standard Tier.

## 2. High-Level Component Map

| Layer | Technology | Responsibility |
| :--- | :--- | :--- |
| **Client SPA** | React 18, Vite, TypeScript, Tailwind CSS, TanStack Query, `@dnd-kit` | Kanban board, table view, timeline drawer, notification center, OAuth initiation |
| **API & WebSocket Gateway** | Django 5, Django REST Framework (DRF), Django Channels (ASGI / Daphne) | REST CRUD APIs, JWT cookie auth, manual sync trigger, live WebSocket alerts |
| **Async Task Queue & Scheduler** | Celery 5 + Redis 7 + Celery Beat *(or Django-Q2 on Postgres)* | 2–3 min incremental Gmail polling, HTML cleaning, AI extraction, matching |
| **Primary Data Store** | PostgreSQL 16 (`pg_trgm` extension) | Users, encrypted OAuth credentials, `JobApplication`, `EmailEvent`, `Notification` |
| **AI Extraction Service** | Google Gemini API (AI Studio Free Tier) + Groq Free Tier fallback | Structured JSON classification & field extraction enforced with Pydantic |
| **External Email Provider** | Gmail API (Standard Tier, $0) | Incremental message retrieval via `users.history.list` and 30-day backfill |

## 3. Repository & Django App Layout

```text
job-tracker/
├── backend/
│   ├── config/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── local.py
│   │   │   └── production.py
│   │   ├── asgi.py              # HTTP + Django Channels WebSocket routing
│   │   ├── celery.py            # Celery app & Beat 2-minute polling schedule
│   │   └── urls.py
│   ├── apps/
│   │   ├── accounts/            # Custom User, Google OAuth, Fernet token encryption
│   │   ├── ingestion/           # Celery Beat poller, Gmail API client, HTML cleaner, AI parser
│   │   ├── tracker/             # JobApplication, EmailEvent, Trigram matcher, DRF ViewSets
│   │   └── notifications/       # Notification model, Channels consumer, WebPush & Telegram alerts
│   ├── manage.py
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/                 # Axios/fetch client & TanStack Query hooks
│   │   ├── components/          # KanbanBoard, JobCard, TimelineDrawer, NotificationBell
│   │   ├── hooks/               # useWebSocketAlerts, useAuth
│   │   ├── pages/               # DashboardPage, SettingsPage, LoginPage
│   │   └── types/               # TypeScript interfaces mirroring DRF serializers
│   ├── index.html
│   └── package.json
└── docker-compose.yml           # postgres, redis, backend (daphne), celery-worker, celery-beat
```

## 4. End-to-End Request & Event Flows

### 4.1 Zero-Cost Email Ingestion Flow (Incremental Polling)
1. A confirmation or recruiter email lands in the user's Gmail inbox.
2. Every **2–3 minutes**, Celery Beat dispatches `ingestion.tasks.poll_active_accounts()`, which queues `sync_gmail_account.delay(account_id)` for each active `GmailAccount`.
3. The worker calls `users.history.list(startHistoryId=account.last_history_id, historyTypes=["messageAdded"])` on the free Gmail Standard Tier.
4. For each new `gmail_message_id` not yet in `email_events`, the worker runs the heuristic pre-filter, strips HTML via BeautifulSoup, and calls the Gemini AI Studio Free Tier (falling back to Groq Free Tier on `HTTP 429`).
5. If `is_job_related == True`, `tracker.services.upsert_application_from_event()` matches or creates a `JobApplication`, persists the `EmailEvent`, and updates `status` + `last_activity_at`.
6. If the event is high-signal (`interview`, `assessment`, `offer`, `recruiter_reply`), `notifications.services.dispatch_alert()` saves a `Notification` row, broadcasts a JSON payload to the user's Django Channels group (`user_<id>`), and triggers WebPush (`pywebpush`) or a Telegram bot ping if enabled.

*(Optional Upgrade: If you already have a GCP billing account, you can enable the optional `/api/webhooks/gmail/` Pub/Sub endpoint to trigger `sync_gmail_account` instantly instead of waiting for the 2-minute poll.)*

### 4.2 Frontend State Synchronization Flow
1. React opens a single authenticated WebSocket connection to `wss://api.jobtracker.app/ws/notifications/` on login.
2. When a `notification_new` frame arrives, React displays an in-app toast and calls `queryClient.invalidateQueries({ queryKey: ['applications'] })` so the Kanban board updates automatically without a manual refresh.
3. Manual drag-and-drop status changes call `PATCH /api/applications/{id}/` with TanStack Query optimistic updates for zero-latency UX.

## 5. Security Architecture

- **Token Encryption:** OAuth `access_token` and `refresh_token` are encrypted at the application layer using `cryptography.fernet.Fernet` with a key loaded from environment variables (`TOKEN_ENCRYPTION_KEY`), never stored in plaintext.
- **Least-Privilege Scopes:** Only `https://www.googleapis.com/auth/gmail.readonly` is requested—the backend can never send, delete, or modify user emails.
- **Auth Cookies:** React authenticates with Django via `HttpOnly`, `Secure`, `SameSite=Lax` JWT cookies to mitigate XSS token theft.
- **OAuth Mode ($0 Audit Avoidance):** Keep the Google Cloud OAuth app in **Testing** mode (supports up to 100 test users) for personal or small-group use so no paid CASA Tier 2 security assessment is required.
- **Data Minimization:** Raw email HTML/text is kept only in worker RAM during parsing and discarded immediately after structured extraction.

## 6. Zero-Budget Deployment Topology

- **Frontend:** **Vercel** or **Cloudflare Pages** (Free Tier CDN).
- **Backend Services:** **Render** Free Web Service / **Oracle Cloud Always Free VM** (Docker Compose running Daphne, Celery Worker, and Celery Beat).
- **Database & Cache:** **Neon** or **Supabase** (Free PostgreSQL 16 with `pg_trgm`) + **Upstash** (Free Redis 7) — or swap Celery + Redis for **Django-Q2** using PostgreSQL as the task broker to eliminate Redis completely.
