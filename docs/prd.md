# Product Requirements Document (PRD): Job Tracker

**Version:** 1.0  
**Stack:** PostgreSQL, Django (DRF + Celery + Channels), ReactJS (Vite + Tailwind CSS)  
**Target Users:** Active job seekers applying across multiple portals (LinkedIn, Greenhouse, Lever, Workday, Ashby, Naukri, direct company sites)

## 1. Problem Statement

Job seekers routinely submit dozens or hundreds of applications across fragmented platforms. Manually logging each role into a spreadsheet breaks down quickly, and important recruiter follow-ups (interview invites, online assessments, status updates) get buried in noisy inboxes.

**Job Tracker** eliminates manual tracking by connecting to a user's email inbox, automatically detecting application confirmation emails ("Thank you for applying..."), creating structured job cards, matching subsequent follow-up emails to the right application, and sending instant notifications when action is required.

## 2. Goals and Success Metrics

| Goal | Primary Metric | Target |
| :--- | :--- | :--- |
| Zero-effort application logging | % of confirmation emails auto-captured without manual entry | >= 95% |
| Accurate follow-up linking | % of follow-up emails linked to the correct existing application | >= 92% |
| Fast recruiter response visibility | Time from email arrival in inbox to in-app/push alert | < 30 seconds |
| Low notification noise | False-positive alert rate on non-job or marketing emails | < 2% |

## 3. User Personas

1. **Active Full-Time Job Seeker:** Applies to 10–30 roles per week across ATS platforms and wants a single Kanban view of active pipelines plus instant alerts for interviews and coding tests.
2. **Passive Candidate:** Applies selectively to 2–5 target companies and wants automated reminders and a clean chronological timeline of every recruiter touchpoint.

## 4. Functional Requirements

### 4.1 Authentication & Inbox Connection
- **FR-01:** Users sign up and log in using Google OAuth 2.0 (requesting `gmail.readonly` scope) or standard email/password plus a later Gmail connection step.
- **FR-02:** Users can trigger an initial **30-day Inbox Backfill** to populate existing applications upon onboarding.
- **FR-03:** Users can disconnect their inbox at any time, which immediately revokes stored OAuth tokens and stops Gmail Pub/Sub watch subscriptions.

### 4.2 Automated Email Ingestion & AI Parsing
- **FR-04:** The system listens for new Gmail messages in real time via Google Cloud Pub/Sub webhooks.
- **FR-05:** Incoming emails pass through a fast heuristic pre-filter to discard promotional newsletters and unrelated messages before invoking the AI parser.
- **FR-06:** The AI parser extracts structured JSON fields: `is_job_related`, `company_name`, `role_title`, `event_type`, `action_required`, `deadline`, and a 1-sentence `ai_summary`.
- **FR-07:** Supported `event_type` classifications: `applied`, `assessment`, `interview`, `offer`, `rejected`, `recruiter_reply`, `other`.

### 4.3 Application Matching & Lifecycle Management
- **FR-08:** When an `applied` confirmation arrives and no matching application exists, the system creates a new `JobApplication` with status `applied`.
- **FR-09:** When a follow-up email arrives, the matcher links it to the existing `JobApplication` using (1) exact `gmail_thread_id`, (2) normalized company name + PostgreSQL trigram similarity, or (3) flags it as **Needs Review** if multiple open roles exist at the same company.
- **FR-10:** Linked follow-ups automatically advance the application status (e.g., `applied` -> `assessment` -> `interview` -> `offer` or `rejected`) and append an entry to the application's chronological email timeline.
- **FR-11:** Users can manually create, edit, delete, or drag-and-drop applications across Kanban columns to override automated states.

### 4.4 Notifications & Alerts
- **FR-12:** High-signal events (`interview`, `assessment`, `offer`, `recruiter_reply`) trigger real-time notifications. Low-signal confirmations (`applied`) update the board silently unless the user opts in.
- **FR-13:** Supported alert channels:
  - In-app live toast and unread notification bell (via Django Channels WebSockets).
  - Browser Web Push notifications (for background tabs).
  - Optional email digest or Telegram/Discord webhook alerts.
- **FR-14:** Users can mark notifications as read, click a notification to open the corresponding application's timeline drawer, or mute specific companies.

### 4.5 Dashboard & Analytics
- **FR-15:** **Kanban Board View** grouped by status (`Applied`, `Assessment`, `Interview`, `Offer`, `Rejected`).
- **FR-16:** **Table / List View** with search by company/role, status filters, and sort by `last_activity_at` or `applied_at`.
- **FR-17:** **Application Detail Drawer** showing role metadata, notes, full chronological `EmailEvent` timeline, AI summaries, and a direct "Open in Gmail" link (`https://mail.google.com/mail/u/0/#inbox/<gmail_thread_id>`).
- **FR-18:** **Pipeline Summary Strip** displaying total applications, active interviews, response rate, and pending follow-ups.

## 5. Non-Functional Requirements

- **Privacy:** Never persist raw HTML/text email bodies long-term; store only extracted structured fields, subject, sender, timestamps, and a 1-sentence AI summary. Encrypt OAuth refresh tokens at rest using Fernet symmetric encryption.
- **Idempotency:** Duplicate Pub/Sub webhook deliveries must never create duplicate applications or duplicate notifications (enforced via `UNIQUE(user_id, gmail_message_id)`).
- **Reliability:** Webhook endpoints must acknowledge Google Pub/Sub within 1 second (`HTTP 200`) and offload all fetching and LLM parsing to Celery background workers with exponential backoff retries.
- **Performance:** Dashboard API responses should return in `< 200ms` P95 for up to 1,000 tracked applications per user.

## 6. Out of Scope (v1.0)

- Automated resume tailoring or one-click job applying.
- Sending replies directly from Job Tracker (read-only inbox scope for v1.0).
- Native iOS/Android mobile apps (responsive web app + Web Push covers mobile in v1.0).
- Multi-provider email sync beyond Gmail (Outlook/IMAP planned for v1.1).

## 7. Release Milestones

| Phase | Scope | Deliverable |
| :--- | :--- | :--- |
| **Milestone 1 (Week 1)** | Auth, PostgreSQL schema, manual 30-day Gmail sync, AI parser + Django Admin verification | Working backend pipeline |
| **Milestone 2 (Week 2)** | Gmail Pub/Sub real-time webhook, Celery Beat watch renewal, trigram matching engine | Real-time automated tracking |
| **Milestone 3 (Week 3)** | ReactJS Kanban + Table dashboard, timeline drawer, WebSocket + WebPush alerts | Complete v1.0 web app |
