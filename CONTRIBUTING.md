# Contributing to Job Tracker

Thank you for your interest in contributing to **Job Tracker**!

## Development Setup

1. Copy `.env.example` to `.env` and start the entire stack (Postgres, Redis, Backend, Celery, and Frontend):
   ```bash
   docker-compose up -d --build
   ```
   (Migrations run automatically on backend startup; or run the frontend locally with `cd frontend && npm install && npm run dev`.)

## Running Checks Before Opening a PR

### Backend
```bash
docker-compose exec backend python -m pytest -v
ruff check backend/apps backend/config
```

### Frontend
```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

## Architectural Guardrails

- Never block HTTP views with external Gmail or LLM API calls; offload them to Celery tasks.
- Never store plaintext OAuth tokens or API keys—always encrypt via `apps/accounts/crypto.py`.
- Never persist raw email HTML/text bodies (`EmailEvent` stores only metadata and `ai_summary`).
- Maintain idempotency on `EmailEvent` (`UNIQUE(user_id, gmail_message_id)`).
