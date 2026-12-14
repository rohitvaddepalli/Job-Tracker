# Job Tracker

[![CI](https://github.com/rohitvaddepalli/Job-Tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/rohitvaddepalli/Job-Tracker/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg?logo=python&logoColor=white)](backend/pyproject.toml)
[![React + TypeScript](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-61DAFB.svg?logo=react&logoColor=black)](frontend/package.json)

**Job Tracker** is a self-hosted, **\$0/month** automated email-to-job-application tracker built with **PostgreSQL (`pg_trgm`)**, **Django 5** (DRF, Celery, Celery Beat, Django Channels), **Redis**, and **React + TypeScript** (Vite, Tailwind CSS, TanStack Query, `@dnd-kit`).

It connects to your Gmail inbox (read-only), filters out noise, extracts structured job application updates using free-tier or local LLMs, matches follow-ups to existing applications, and updates a real-time Kanban board and notification center.

---

## Why Job Tracker?

- ✅ **\$0/Month Self-Hosted:** Runs on Docker with free-tier cloud LLMs or 100% local Ollama—no SaaS subscriptions or paid Gmail Pub/Sub required.
- ✅ **Privacy-First by Design:** Requests `gmail.readonly` only, strips raw email HTML/text in worker memory without persisting it, and encrypts OAuth tokens & API keys at rest with Fernet.
- ✅ **Resilient Multi-LLM Pipeline:** Pre-filters noise before spending tokens, then falls back automatically across Google AI Studio, Groq, OpenRouter, OpenCode, and local Ollama.
- ✅ **Smart Follow-Up Matching:** Automatically links recruiter replies, assessments, interviews, and offers to existing applications instead of creating duplicate cards.

---

## Features

- **Automated Gmail Sync (60-Day Backfill + 2.5-Min Polling):** Uses `users.history.list` on the free Gmail API Standard Tier (no Google Cloud Pub/Sub billing required), plus one-click **Backfill 60d** from the dashboard.
- **Two-Stage AI Email Parsing (\$0/month):**
  1. **Stage 1 Heuristic Pre-Filter:** Drops promotional newsletters, OTPs, receipts, and calendar replies before spending any LLM tokens.
  2. **Stage 2 Structured Extraction:** Automatic fallback chain across **Google AI Studio (`gemma-4-31b-it`) → Groq → OpenRouter → OpenCode → Local Ollama (`qwen3.5:2b`)**.
- **4-Tier Follow-Up Matcher:** Links recruiter replies, assessments, interviews, offers, and rejections via `gmail_thread_id`, exact normalized company, PostgreSQL `TrigramSimilarity`, or flags ambiguous multi-role emails for 1-click review.
- **Kanban Board & Table View:** Drag-and-drop stage updates (`@dnd-kit`) with optimistic UI, `is_status_locked` protection, sortable Table view, and a `480px` Email Timeline Drawer.
- **Real-Time Alerts:** Live WebSocket toasts & unread bell via Django Channels, plus optional `pywebpush` browser push and Telegram Bot alerts.
- **Settings UI & Dark Mode:** Configure API keys (Fernet-encrypted at rest), backfill window, notification preferences, and Light/Dark mode directly in the web app.

---

## Quick Start (Local Docker + Vite)

### 1. Clone & Configure Environment
```bash
cp .env.example .env
```

Set `POSTGRES_PASSWORD` in `.env` (required by `docker-compose.yml`), then generate your Django `SECRET_KEY` and Fernet `TOKEN_ENCRYPTION_KEY` and add them to `.env`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 2. Google OAuth Setup (\$0 Testing Mode)
1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable the **Gmail API**.
2. Configure the **OAuth consent screen** in **Testing** mode, add `https://www.googleapis.com/auth/gmail.readonly`, and add your Gmail address under **Test users**.
3. Create a **Web application** OAuth Client ID with redirect URI:
   `http://localhost:8000/api/auth/google/callback/`
4. Add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` to `.env` (or configure them in the in-app **Settings** page).

### 3. Configure an AI Provider (\$0)
Set **at least one** of the following in `.env` or the in-app **Settings** page:
- `GEMINI_API_KEY` (Google AI Studio, `gemma-4-31b-it`)
- `GROQ_API_KEY` (Groq Free Tier)
- `OPENROUTER_API_KEY` (OpenRouter)
- `OPENCODE_API_KEY` (OpenCode)
- `OLLAMA_BASE_URL=http://host.docker.internal:11434` and `OLLAMA_MODEL=qwen3.5:2b` (100% local)

### 4. Start the Full Stack (One Command)
```bash
docker-compose up -d --build
```
Migrations run automatically on backend startup, and the frontend dev server starts at `http://localhost:5173`.

For a production build (Nginx + `config.settings.production`):
```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

### 5. Local Frontend Development (Optional)
If you prefer running Vite outside Docker:
```bash
cd frontend
npm install
npm run dev
```

---

## Screenshots

> Add screenshots in `docs/screenshots/` once your local stack is running:
> - `docs/screenshots/kanban-board.png` — Kanban board & KPI strip
> - `docs/screenshots/table-view.png` — Sortable Table view
> - `docs/screenshots/timeline-drawer.png` — Email Timeline Drawer
> - `docs/screenshots/settings.png` — Settings & Integrations UI

---

## Repository Structure

```text
├── backend/
│   ├── config/          # Django settings, ASGI/Channels, Celery & Beat schedule
│   └── apps/
│       ├── accounts/    # Custom User, Google OAuth, Fernet encryption, Settings API
│       ├── ingestion/   # Heuristic filter, HTML cleaner, multi-LLM parser, Gmail poller
│       ├── tracker/     # JobApplication, EmailEvent, 4-tier pg_trgm matcher, DRF APIs
│       └── notifications/ # Channels WebSocket consumer, pywebpush, Telegram alerts
├── frontend/            # React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, @dnd-kit
├── docs/                # PRD, architecture, system design, SQL schema, API spec
└── docker-compose.yml   # Postgres 16, Redis 7, Daphne ASGI, Celery Worker & Beat
```

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for local setup and check commands, and review our [Code of Conduct](CODE_OF_CONDUCT.md) and [Security Policy](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE).
