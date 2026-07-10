# Root & Config Files

This covers the files that live at the project root and configure the overall stack, rather than belonging to `backend/` or `frontend/` application code.

## `README.md`

The project's front door. It explains what SafeSignal AI is (an AI-assisted adverse event / pharmacovigilance intake and reporting platform), how a report moves through the six-agent pipeline (`empathy → extraction → validity → triage → follow-up → narrative`), the tech stack, the top-level directory layout, and step-by-step setup instructions (`cp .env.example .env`, `docker compose up --build`, seeding demo data, running tests, running migrations). Treat it as the canonical architecture summary — if any of the other docs in this folder seem to disagree with it, the actual code wins, but the README is the intended design.

## `docker-compose.yml`

Defines the full local dev stack as five services:

- **`postgres`** — Postgres 16 (alpine), credentials from `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` env vars (defaulting to `safesignal`/`safesignal`/`safesignal`), exposed on `5432`, with a `pg_isready` healthcheck and a named volume (`postgres_data`) for persistence.
- **`redis`** — Redis 7 (alpine), exposed on `6379`, healthchecked with `redis-cli ping`. Acts as the Celery broker/result backend.
- **`backend`** — builds from `./backend`, loads `.env`, overrides `DATABASE_URL`/`REDIS_URL` to point at the `postgres`/`redis` service names (rather than `localhost`, since containers resolve each other by service name), mounts `./backend` into `/app` for hot-reload, waits for postgres/redis to be *healthy* (not just started) before booting, and runs `uvicorn app.main:app --reload` on port `8000`.
- **`celery_worker`** — same image/build and env as `backend`, but runs `celery -A app.workers.celery_app worker --loglevel=info` instead of the API server. This is the process that actually executes the agent pipeline tasks defined in `backend/app/workers/pipeline_tasks.py` asynchronously.
- **`frontend`** — builds from `./frontend`, mounts the source directory but *not* `node_modules` (a separate anonymous volume `/app/node_modules` is used so the container's own installed packages aren't shadowed by the host mount), depends on `backend`, and runs `npm run dev -- --host 0.0.0.0` on port `5173`.

The `DATABASE_URL` and `REDIS_URL` set directly in this file take precedence over whatever is in `.env` for the `backend` and `celery_worker` services (Compose service-level `environment:` overrides `env_file:` values), which is what lets the same `.env` work both for local (non-Docker) runs and in-container runs.

## `.env.example`

Template for the `.env` file each developer copies locally (`.env` itself is git-ignored). Documents the required variables:

- `OPENAI_API_KEY` / `OPENAI_MODEL` (default `gpt-4o`) — matches the *current, uncommitted* working tree of `backend/app/config.py` and `backend/app/agents/client.py`. **Important direction correction:** the last committed state of this repo (`f6b3daf`) actually used Anthropic's Claude API (`ANTHROPIC_API_KEY`, model `claude-sonnet-5`, the `anthropic` SDK) — this `.env.example` and the README's description of a "Claude-powered" pipeline reflect that committed state. The uncommitted changes currently on disk (visible in `git status` across `agents/*.py`, `config.py`, `workers/pipeline_tasks.py`, `requirements.txt`) *revert* the agents subsystem from Anthropic back to OpenAI's Chat Completions API. So as of right now, `.env.example`'s `OPENAI_*` vars are actually correct for the code as it currently sits on disk — but this is inconsistent with the README's "Claude-powered" narrative, and worth confirming with the team whether the OpenAI rollback was intentional or a stray uncommitted experiment before committing it. See [01-backend-agents-workers.md](01-backend-agents-workers.md) for the full diff-level detail.
- `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` / `POSTGRES_HOST` / `POSTGRES_PORT` / `DATABASE_URL` — Postgres connection, both as discrete parts and as a pre-assembled SQLAlchemy URL (`postgresql+psycopg://...`) using the `psycopg` (v3) driver.
- `REDIS_URL` — Celery broker/result backend connection string.
- `JWT_SECRET` / `JWT_EXPIRE_MINUTES` — signing secret and token lifetime (1440 minutes = 24 hours) for the backend's JWT auth (`backend/app/security.py`). The placeholder value (`change-me-to-a-long-random-string`) must be replaced for anything beyond local dev.
- `VITE_API_BASE_URL` — base URL the frontend's Axios client (`frontend/src/api/client.ts`) targets; Vite only exposes env vars prefixed `VITE_` to client-side code.
- `ENV` — general environment flag (`development`), consumed by `backend/app/config.py` to toggle environment-specific behavior (e.g. debug settings, CORS).

## `.gitignore`

Standard excludes for this stack: `.env` (secrets), Python bytecode/venvs (`__pycache__/`, `*.pyc`, `.venv/`, `venv/`), Node's `node_modules/`, build output (`dist/`, `build/`), macOS's `.DS_Store`, Python packaging metadata (`*.egg-info/`), and pytest's cache (`.pytest_cache/`). Notably it does *not* exclude `.env.example` (intentional — that's the template that should be committed) and doesn't exclude IDE folders (`.vscode/`, `.idea/`) — worth adding if those start showing up in `git status`.
