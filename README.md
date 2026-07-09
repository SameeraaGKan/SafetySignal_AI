# SafeSignal AI

An AI-assisted adverse event (pharmacovigilance) intake and reporting platform. Patients, caregivers, and healthcare professionals report adverse drug/device events through an empathetic conversational chat intake, which a pipeline of Claude-powered agents structures, triages, and drafts into a reviewer-ready case narrative. Pharmacovigilance reviewers work the resulting queue from a dashboard, with completeness scoring, follow-up requests, and export support.

## How it works

A report moves through a multi-agent pipeline (`backend/app/agents/`), each step backed by a Claude tool-use call:

1. **Empathy agent** — conducts the conversational intake, asking one question at a time in a supportive tone and surfacing an emergency warning banner if the reporter describes a medical emergency.
2. **Extraction agent** — pulls structured fields (patient, product, event, dosing, outcome) out of the free-text conversation.
3. **Validity agent** — checks whether the report contains enough of a real adverse event to proceed.
4. **Triage agent** — flags seriousness (e.g. life-threatening, hospitalization) and assigns triage categories.
5. **Follow-up agent** — identifies missing information and generates targeted follow-up questions, driving a completeness score/band.
6. **Narrative agent** — drafts a structured case narrative for reviewer sign-off.

Background orchestration runs via Celery (`app/workers/`), with Redis as the broker and Postgres as the system of record. Reviewers see the queue, structured fields, seriousness/completeness badges, and the generated narrative side-by-side with the original report, and can request follow-up or export the case.

## Tech stack

**Backend**: FastAPI, SQLAlchemy 2 + Alembic, PostgreSQL, Redis, Celery, Anthropic Claude (`claude-sonnet-5`), JWT auth (python-jose + passlib), ReportLab for export, pytest.

**Frontend**: React 18 + TypeScript, Vite, TanStack Query, React Router, Tailwind CSS, Axios.

**Infra**: Docker Compose (postgres, redis, backend, celery_worker, frontend).

## Project structure

```
backend/
  app/
    agents/         # Claude-backed pipeline agents, prompts, and tool schemas
    api/v1/          # FastAPI routers: auth, intake, reports, reviewer, followups, export, health
    db/               # SQLAlchemy models + Alembic migrations
    services/        # Business logic (intake, triage, completeness, duplicates, export)
    workers/         # Celery app + pipeline task chains
    seed.py          # Seeds demo users and sample reports
  tests/
frontend/
  src/
    routes/public/    # Consent, chat intake, manual intake, summary, auth
    routes/reviewer/  # Reviewer dashboard, queue, report detail
    components/       # Chat UI + reviewer UI components
    api/               # Typed API client modules
docker-compose.yml
```

## Getting started

### Prerequisites

- Docker and Docker Compose
- An Anthropic API key

### Setup

1. Copy the environment template and fill in your values:

   ```bash
   cp .env.example .env
   ```

   At minimum, set `ANTHROPIC_API_KEY` and a real `JWT_SECRET`. Defaults are provided for Postgres/Redis for local development.

2. Start the stack:

   ```bash
   docker compose up --build
   ```

   This brings up Postgres, Redis, the FastAPI backend (with hot reload, auto-applying Alembic migrations on boot), a Celery worker, and the Vite dev server.

3. Seed demo data (admin, reviewer, and sample reports at different pipeline stages):

   ```bash
   docker compose exec backend python -m app.seed
   ```

### URLs

| Service      | URL                                                            |
| ------------ | --------------------------------------------------------------- |
| Frontend     | http://localhost:5173                                          |
| Backend API  | http://localhost:8000/api/v1                                   |
| Health check | http://localhost:8000/api/v1/health                            |

### Running tests

```bash
docker compose exec backend pytest
```

### Database migrations

```bash
docker compose exec backend alembic revision --autogenerate -m "description"
docker compose exec backend alembic upgrade head
```

## Environment variables

See [.env.example](.env.example) for the full list, including Postgres/Redis connection settings, JWT config, and `VITE_API_BASE_URL` for the frontend.

## Disclaimer

This is a case-intake and triage aid, not a diagnostic tool. Generated narratives and triage flags are intended to support — not replace — a qualified pharmacovigilance reviewer's judgment.
