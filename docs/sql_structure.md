# PostgreSQL Schema & Django ORM Specification: Job Tracker

**Database:** PostgreSQL 16  
**Required Extensions:** `pgcrypto` (UUID generation), `pg_trgm` (fuzzy company & role matching)

## 1. Entity Relationship Summary

- `accounts_user` (1) -> (N) `accounts_gmailaccount`
- `accounts_user` (1) -> (N) `tracker_jobapplication`
- `tracker_jobapplication` (1) -> (N) `tracker_emailevent`
- `accounts_user` (1) -> (N) `notifications_notification` (optional FK to `tracker_jobapplication` and `tracker_emailevent`)

## 2. PostgreSQL DDL

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. Application status and event enums
CREATE TYPE application_status AS ENUM (
    'applied',
    'assessment',
    'interview',
    'offer',
    'rejected',
    'ghosted'
);

CREATE TYPE email_event_type AS ENUM (
    'applied',
    'assessment',
    'interview',
    'offer',
    'rejected',
    'recruiter_reply',
    'other'
);

-- 2. Connected Gmail accounts (tokens encrypted at app layer via Fernet)
CREATE TABLE accounts_gmailaccount (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES accounts_user(id) ON DELETE CASCADE,
    email_address VARCHAR(255) NOT NULL,
    encrypted_access_token TEXT NOT NULL,
    encrypted_refresh_token TEXT NOT NULL,
    token_expires_at TIMESTAMPTZ NOT NULL,
    last_history_id VARCHAR(64),
    watch_expiration TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_gmail_email UNIQUE (user_id, email_address)
);

CREATE INDEX idx_gmail_watch_exp ON accounts_gmailaccount (watch_expiration)
    WHERE is_active = TRUE;

-- 3. Core Job Applications table
CREATE TABLE tracker_jobapplication (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES accounts_user(id) ON DELETE CASCADE,
    company_name VARCHAR(200) NOT NULL,
    normalized_company VARCHAR(200) NOT NULL,
    role_title VARCHAR(255) NOT NULL DEFAULT 'Software Engineer',
    status application_status NOT NULL DEFAULT 'applied',
    is_status_locked BOOLEAN NOT NULL DEFAULT FALSE,
    source_platform VARCHAR(100),
    job_url TEXT,
    salary_range VARCHAR(100),
    location VARCHAR(150),
    notes TEXT NOT NULL DEFAULT '',
    action_required BOOLEAN NOT NULL DEFAULT FALSE,
    next_deadline TIMESTAMPTZ,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_app_user_status ON tracker_jobapplication (user_id, status, last_activity_at DESC);
CREATE INDEX idx_app_company_trgm ON tracker_jobapplication USING GIN (normalized_company gin_trgm_ops);
CREATE INDEX idx_app_role_trgm ON tracker_jobapplication USING GIN (role_title gin_trgm_ops);

-- 4. Parsed Email Events (idempotent log linked to applications)
CREATE TABLE tracker_emailevent (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES accounts_user(id) ON DELETE CASCADE,
    application_id UUID REFERENCES tracker_jobapplication(id) ON DELETE SET NULL,
    gmail_message_id VARCHAR(128) NOT NULL,
    gmail_thread_id VARCHAR(128) NOT NULL,
    sender_name VARCHAR(200) NOT NULL DEFAULT '',
    sender_email VARCHAR(255) NOT NULL,
    subject VARCHAR(500) NOT NULL,
    event_type email_event_type NOT NULL,
    ai_summary TEXT NOT NULL,
    ai_confidence REAL NOT NULL DEFAULT 1.0,
    action_required BOOLEAN NOT NULL DEFAULT FALSE,
    extracted_deadline TIMESTAMPTZ,
    needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    received_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_gmail_msg UNIQUE (user_id, gmail_message_id)
);

CREATE INDEX idx_event_user_thread ON tracker_emailevent (user_id, gmail_thread_id);
CREATE INDEX idx_event_app_received ON tracker_emailevent (application_id, received_at DESC);
CREATE INDEX idx_event_needs_review ON tracker_emailevent (user_id) WHERE needs_review = TRUE;

-- 5. User Notifications
CREATE TABLE notifications_notification (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES accounts_user(id) ON DELETE CASCADE,
    application_id UUID REFERENCES tracker_jobapplication(id) ON DELETE CASCADE,
    email_event_id UUID REFERENCES tracker_emailevent(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    body TEXT NOT NULL,
    event_type email_event_type NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    delivered_push BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_notif_user_unread ON notifications_notification (user_id, is_read, created_at DESC);
```

## 3. Core Fuzzy Matching Query (PostgreSQL + Django ORM)

When a follow-up email arrives on a brand-new thread (`gmail_thread_id` not found), the matcher queries open applications using `pg_trgm`:

```python
from django.contrib.postgres.search import TrigramSimilarity
from tracker.models import JobApplication

def find_matching_application(user_id, normalized_company: str, role_title: str | None):
    candidates = (
        JobApplication.objects.filter(user_id=user_id)
        .exclude(status="rejected")
        .annotate(company_sim=TrigramSimilarity("normalized_company", normalized_company))
        .filter(company_sim__gte=0.55)
        .order_by("-company_sim", "-last_activity_at")
    )

    if candidates.count() == 1:
        return candidates.first()

    if candidates.count() > 1 and role_title:
        best_role = (
            candidates.annotate(role_sim=TrigramSimilarity("role_title", role_title))
            .filter(role_sim__gte=0.45)
            .order_by("-role_sim", "-company_sim")
            .first()
        )
        return best_role

    return None  # Flag EmailEvent.needs_review = True for 1-click user linking
```

## 4. Migration & Indexing Notes

- Always include `TrigramExtension()` from `django.contrib.postgres.operations` in your initial migration (`0001_initial.py`) so `pg_trgm` is enabled automatically in local Docker and production databases.
- Keep `gmail_message_id` unique per `user_id` (not globally unique) in case two users receive the same automated bulk message ID.
- Never store raw HTML email bodies in `tracker_emailevent`; only store metadata and `ai_summary`.
