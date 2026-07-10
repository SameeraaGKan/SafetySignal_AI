# SafeSignal AI — Code Explained

In-depth, file-by-file documentation of every source file in this repository, generated on 2026-07-10 against the current working tree (including uncommitted changes shown in `git status`).

## Contents

1. [00-root-config.md](00-root-config.md) — `README.md`, `docker-compose.yml`, `.env.example`, `.gitignore`
2. [01-backend-agents-workers.md](01-backend-agents-workers.md) — `backend/app/agents/**` (agents, prompts, tool schemas) and `backend/app/workers/**` (Celery app, chains, pipeline tasks)
3. [02-backend-api-db-schemas.md](02-backend-api-db-schemas.md) — `backend/app/api/**` (FastAPI routes), `backend/app/db/**` (SQLAlchemy models + Alembic migrations), `backend/app/schemas/**` (Pydantic request/response models)
4. [03-backend-services-core.md](03-backend-services-core.md) — `backend/app/services/**` (business logic), `config.py`/`security.py`/`dependencies.py`/`main.py`/`seed.py`/`core/**` (app infrastructure), and `Dockerfile`/`entrypoint.sh`/`requirements.txt` (packaging)
5. [04-frontend-ui.md](04-frontend-ui.md) — `frontend/src/components/**` and `frontend/src/routes/**` (React UI)
6. [05-frontend-core.md](05-frontend-core.md) — `frontend/src/api/**`, `frontend/src/lib/**`, entry points, and build/tooling config

## Headline finding: LLM provider is in flux

Across the backend docs, one thing shows up repeatedly and is worth reading before anything else: **the agents subsystem is mid-revert from Anthropic Claude back to OpenAI.**

- The last commit (`f6b3daf`) has a working Anthropic implementation: `anthropic.Anthropic(...)`, model `"claude-sonnet-5"`, Claude-style prompt caching, and `ANTHROPIC_API_KEY` in config/env.
- The current, **uncommitted** working tree (the files `git status` shows as modified: `agents/*.py`, `config.py`, `workers/pipeline_tasks.py`, `requirements.txt`) has rewritten the LLM client to call OpenAI's Chat Completions API instead — `OPENAI_API_KEY`/`OPENAI_MODEL` (default `gpt-4o`), OpenAI-shaped tool calling, `openai.RateLimitError`/etc. for retry classification.
- The root `.env.example` and `README.md` still describe/list the **Anthropic/OpenAI** vars inconsistently with each other and with this in-flight change (see [00-root-config.md](00-root-config.md) for the exact detail).

This is flagged as a decision point, not a bug: confirm with whoever made these changes whether the OpenAI rollback is intentional before committing it, since it contradicts the README's "Claude-powered pipeline" framing.

## Other cross-cutting observations worth a skim

- **No SQLAlchemy `relationship()`s anywhere** — every table link across `db/models/` is a bare foreign-key column; joins happen manually in the service layer. ([02](02-backend-api-db-schemas.md))
- **Duplicated response-flattening logic** across `reports.py`/`reviewer.py`, and three different route files each redeclaring their own `REVIEWER_ROLES` tuple. ([02](02-backend-api-db-schemas.md))
- **`services/slots.py`'s guided-chat slot sequence doesn't cover all fields `completeness_service.py` checks**, so the scripted chat path can never reach 100% completeness on its own. ([03](03-backend-services-core.md))
- **`duplicate_service.py`** does an unindexed full-table scan with exact (not fuzzy, despite the docstring) matching. ([03](03-backend-services-core.md))
- **JWT lives in plain `localStorage`** with no refresh/expiry handling and no Axios response interceptor for 401s. ([05](05-frontend-core.md))
- **`RoleGuard` is client-side only** — a UX nicety, not a security boundary (the backend's own auth dependencies are what actually matter). ([05](05-frontend-core.md))
- **`ExportMenu.tsx` reimplements its own download logic** instead of using the `exportUrl` helper already defined in `api/export.ts`, which looks orphaned. ([04](04-frontend-ui.md))

Each linked document goes file-by-file with purpose, key functions/props, data flow, and neutral notes on anything fragile or worth a maintainer's attention.
