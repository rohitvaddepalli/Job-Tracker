# AGENTS.md — Coding & AI Agent Guidelines for Job Tracker

This file defines repository conventions, architectural rules, and AI agent boundaries for developers and coding assistants working on **Job Tracker** (PostgreSQL + Django + ReactJS).

## 1. Repository Conventions

- **Backend:** Python 3.12+, Django 5.x, Django REST Framework, Celery 5, Django Channels, PostgreSQL 16 (`pg_trgm`), Redis 7.
- **Frontend:** React 18+, TypeScript (strict mode), Vite, Tailwind CSS, TanStack Query v5, `@dnd-kit/core`.
- **Formatting & Linting:**
  - Python: `ruff check .` and `ruff format .`
  - TypeScript/React: `npm run lint` (ESLint) and `npm run typecheck` (`tsc --noEmit`)

## 2. Hard Architectural Rules (Do Not Violate)

1. **Never block HTTP views with external APIs:** All Gmail API calls, HTML parsing, and Gemini LLM calls MUST run inside Celery tasks (`apps/ingestion/tasks.py`). Webhook endpoints (`/api/webhooks/gmail/`) must validate the JWT, enqueue a task, and return `HTTP 200` immediately.
2. **Idempotency is mandatory:** Every email ingestion task must check `EmailEvent.objects.filter(user_id=..., gmail_message_id=...).exists()` and rely on the `uq_user_gmail_msg` database constraint before mutating any `JobApplication` or dispatching notifications.
3. **Zero plaintext OAuth tokens:** Never log, print, or store raw Google `access_token` or `refresh_token` values. Always encrypt/decrypt through `apps/accounts/crypto.py` (Fernet).
4. **No raw email body persistence:** Strip HTML and discard raw email bodies in memory immediately after LLM extraction. Never add a `raw_body` column to `EmailEvent`.
5. **Respect `is_status_locked`:** If a user manually drags a card to a new status column, set `is_status_locked = True` or prevent automated follow-ups from downgrading the stage rank.

## 3. Runtime AI Parsing Agent Contract

The runtime email extraction agent (`apps/ingestion/parser.py`) uses `gemini-2.5-flash` with strict JSON Schema / Pydantic validation:

- **Input:** `sender_name`, `sender_email`, `subject`, `received_at`, and cleaned plain-text body (truncated to 6,000 chars).
- **Output:** Strict `JobEmailExtraction` JSON object. Reject or retry any response that fails Pydantic validation.
- **Company Extraction Rule:** If `sender_email` belongs to an ATS (`greenhouse.io`, `lever.co`, `myworkday.com`, `ashbyhq.com`, `icims.com`, `smartrecruiters.com`), infer `company_name` from the email content rather than the sender domain.
- **Confidence Gate:** Treat `confidence < 0.65` as `is_job_related = False` (or route to `needs_review` if the sender is an ATS domain).

## 4. Testing Requirements Before Merging

- **Backend unit tests (`pytest`):**
  - Test the heuristic pre-filter against marketing/OTP/newsletter fixtures (must drop) and ATS confirmation/interview fixtures (must pass).
  - Test the 4-tier matcher (`thread_id` match, exact company match, `TrigramSimilarity` fuzzy match, and multi-role ambiguity flagging `needs_review=True`).
  - Test idempotency: processing the same `gmail_message_id` twice must produce exactly 1 `EmailEvent` and 1 `Notification`.
- **Frontend tests:**
  - Verify Kanban drag-and-drop updates state optimistically and rolls back cleanly on API error.
  - Verify incoming WebSocket payloads invalidate the `['applications']` query and increment the unread bell counter.

## 5. Common Local Commands

```bash
# Start full local stack (Postgres, Redis, Django ASGI, Celery worker & beat)
docker compose up --build

# Run migrations (enables pg_trgm automatically)
docker compose exec backend python manage.py migrate

# Run backend tests
docker compose exec backend pytest

# Start React dev server
cd frontend && npm install && npm run dev
```
