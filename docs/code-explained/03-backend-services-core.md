# Backend Services & Core Infrastructure

`backend/app/services/` is the business-logic layer that sits between the HTTP
routers in `backend/app/api/v1/` and the SQLAlchemy models in `backend/app/db/models/`.
Routers stay thin: they decode the request, resolve the authenticated user via a
FastAPI dependency, call one service function, and shape the result into a Pydantic
response model. The services own all the actual rules — status transitions, audit
logging, scoring, duplicate heuristics, export rendering — and are the only layer
allowed to touch multiple tables in one transaction. Services also hand off to two
other layers: the `app/agents/` package (LLM calls) for anything that needs natural-
language understanding or generation, and `app/workers/` (Celery) for anything that
should run asynchronously after a report is submitted. `intake_service.py` and
`report_service.py` both end by enqueuing `app.workers.chains.build_intake_pipeline`,
which is the Celery chain that actually invokes the agents and, in turn, calls back
into `completeness_service` and `duplicate_service`.

The core/infrastructure files (`config.py`, `security.py`, `dependencies.py`,
`main.py`) wire the FastAPI application together: `config.py` defines the single
`Settings` object read from environment variables, `security.py` implements password
hashing and JWT issuance/verification, `dependencies.py` exposes those primitives as
FastAPI `Depends()` callables (DB session, current user, role gate), and `main.py`
constructs the `FastAPI` app, attaches CORS middleware, and mounts the versioned API
router. `seed.py` is a standalone script (not imported by the app) for populating a
fresh database with demo data.

## Services

### services/auth_service.py

Purpose: registration and login business logic for `app/api/v1/auth.py`.

- **`register_user(db, payload: RegisterRequest) -> User`** — Rejects the request
  with `403` if `payload.role` is not in `SELF_REGISTERABLE_ROLES` (from
  `app/schemas/auth.py`: `patient`, `caregiver`, `healthcare_professional` — notably
  `reviewer` and `admin` are excluded, so those accounts can only be created by
  another admin or via `seed.py`). Returns `409` if the email is already registered.
  Otherwise hashes the password with `security.hash_password`, creates the `User` row
  with `consent_status=ConsentStatus.not_requested`, commits, and returns it.
- **`authenticate_user(db, payload: LoginRequest) -> tuple[User, str]`** — Looks up
  the user by email, verifies the password with `security.verify_password`, raises a
  generic `401 "Invalid email or password"` for either a missing user or a bad
  password (does not leak which one), and returns `(user, jwt_token)` from
  `security.create_access_token(user.user_id, user.role.value)`.

Used by `POST /api/v1/auth/register` and `POST /api/v1/auth/login` in
`app/api/v1/auth.py`. `GET /api/v1/auth/me` does not call this service — it relies
directly on the `get_current_user` dependency.

Observation: error messages are appropriately generic for login (no user-enumeration
leak), but `register_user`'s `409 "Email already registered"` does leak whether an
email is already in the system — a minor, common trade-off worth knowing about.

### services/completeness_service.py

Purpose: computes the report "completeness score" and "completeness band" — the
core of the follow-up-question logic described in the README (the follow-up agent
uses the missing-field list this produces to decide what to ask about).

- **`CHECKLIST`** — a module-level list of `(field_key, weight, human_description)`
  tuples, weights summing to 100: `reporter_relationship` (10), `patient_demographics`
  (10), `suspect_product_name` (20), `product_dose` (10), `event_description` (20),
  `event_start_date` (10), `event_outcome` (10), `hospitalization_status` (10). The
  two most heavily weighted fields (product name and event description, 20 points
  each) are the ones PV regulators consider minimally necessary for a valid case.
- **`_band_for_score(score) -> CompletenessBand`** — pure thresholding:
  `>=90 → pv_ready`, `>=70 → minor_followup`, `>=40 → incomplete_usable`,
  else `needs_major_followup`. These thresholds are hardcoded constants, not
  configurable.
- **`score_report(db, report_id) -> (score, band, missing_fields)`** — Loads the
  `Report`, its `Patient` (single row per report), all `Product` rows, and all
  `Event` rows. Picks the "suspect product" as the first `Product` with
  `suspect_flag=True`, falling back to `products[0]` if none is flagged (or `None` if
  there are no products at all); picks the "primary event" as simply `events[0]`
  (first inserted, no explicit primary/severity ordering). Builds a `present: dict`
  of booleans per checklist key using presence checks (e.g. patient demographics count
  as present if *any* of initials/age/sex is populated — not all three). Sums the
  weights of present fields for the score, collects the keys of absent fields as
  `missing`, and derives the band. Returns a 3-tuple.
- **`missing_field_descriptions(missing_fields) -> list[str]`** — maps missing field
  keys back to their human-readable `CHECKLIST` description strings, for surfacing to
  a reviewer or feeding into the follow-up agent prompt.

Used exclusively by `score_completeness_task` in `app/workers/pipeline_tasks.py`
(part of the Celery intake pipeline): it calls `score_report`, writes
`report.completeness_score`/`completeness_band`, logs an audit entry, and — if the
band indicates any follow-up need and there are missing fields — calls
`missing_field_descriptions` and feeds them into `followup_agent.run(...)` to
generate reviewer-facing follow-up questions, which are persisted as `FollowUp` rows.

Observations: `score_report` does a fresh set of four queries every call rather than
reusing anything the extraction agent already loaded in memory during the same
pipeline run — fine at MVP scale, but a future optimization target. The "primary
event" selection (`events[0]`) has no ordering guarantee beyond DB insertion order,
so if a report ever has multiple distinct events, the score reflects only whichever
was extracted/inserted first.

### services/duplicate_service.py

Purpose: naive duplicate-report detection heuristic; never merges, only flags
candidates for a human reviewer.

- **`DATE_WINDOW_DAYS = 30`** — module constant controlling how close two reports'
  event start dates must be to count as a match.
- **`find_candidates(db, report_id) -> list[UUID]`** — Loads the target report and
  its suspect products (`suspect_flag=True`); bails out with `[]` immediately if the
  report doesn't exist or has no named suspect products. Builds a lowercased,
  stripped set of suspect product names. Then iterates over *every other non-draft
  report in the database* (`Report.report_id != report_id, Report.status != "draft"`
  — note this is a full table scan, no indexing/batching) and, for each:
  1. Skips it unless its suspect-product-name set intersects the target's.
  2. Computes `same_reporter` (same `reported_by_user_id`, and not null) OR
     `same_patient_signature` (same non-null initials AND same age AND same sex,
     compared with `patient.initials` truthiness gate).
  3. Skips it unless (2) is true.
  4. If the target report has event dates, and the *other* report also has event
     dates, requires at least one pair of dates within `DATE_WINDOW_DAYS` (30 days) of
     each other; if the other report has no event dates at all, this check is
     skipped (treated as non-disqualifying) — meaning date-window filtering is only
     enforced when both sides have dates.
  5. Adds the other report's ID to the candidate set.
  Returns the candidate ID list (a `set` cast to `list`, so order is non-deterministic).

Used by `persist_and_audit_task` in `app/workers/pipeline_tasks.py`, the last stage
of the intake Celery pipeline: if `find_candidates` returns any IDs, it appends the
literal string `"duplicate_report"` to `report.triage_categories` (guarded so it's
only added once). This is what feeds the `duplicate_check` review queue defined in
`report_service.QUEUE_FILTERS`. Reviewers resolve a flagged duplicate via
`report_service.mark_duplicate`, which just sets `duplicate_of_report_id` — still no
automatic merge.

Observations: this is explicitly documented in the module docstring as an "MVP
heuristic" — it is O(n) over all non-draft reports per submission (no SQL-level
fuzzy matching, no trigram/similarity index), so it will not scale past a small
dataset. Product-name matching is exact string equality after `.strip().lower()` —
no fuzzy/typo tolerance despite the docstring calling it "fuzzy."

### services/export_service.py

Purpose: renders a single report as JSON, CSV, or PDF for download by a reviewer.

- **`_report_dict(db, report_id) -> dict`** (private) — Assembles a flat,
  JSON-serializable snapshot of a report: core `Report` fields (id, reporter type,
  status, seriousness flag, triage categories, completeness score/band, created_at),
  nested `patient` dict, a list of `products` dicts, a list of `events` dicts, plus
  `generated_narrative` and `original_text`. All enum fields are converted via
  `.value`, all dates via `.isoformat()`, and `Decimal` age via `float(...)`. This is
  the shared data source for all three export formats.
- **`export_json(db, report_id) -> bytes`** — `json.dumps(_report_dict(...), indent=2)`
  encoded to UTF-8.
- **`export_csv(db, report_id) -> bytes`** — Flattens `_report_dict`'s output into a
  single-row CSV (only the *first* product and *first* event are represented;
  `triage_categories` is joined with `;`). Uses `csv.DictWriter` over an in-memory
  `io.StringIO`.
- **`export_pdf(db, report_id) -> bytes`** — Builds a one-page case-summary PDF with
  ReportLab's `SimpleDocTemplate`/`Paragraph`/`Spacer` flowables: title, status,
  reporter type, seriousness, completeness score/band, the AI-generated narrative
  (falls back to the literal string `"(not yet generated)"`), and — if present — the
  first suspect product and first event only.

Used by `GET /api/v1/reports/{report_id}/export` in `app/api/v1/export.py`, which
first calls `report_service.get_report_or_404` (so a nonexistent report 404s before
any rendering work), then dispatches to one of the three functions based on a
`format` query parameter and returns the bytes with the appropriate
`Content-Type`/`Content-Disposition` headers.

Observations: CSV and PDF both silently drop all but the first product and first
event — for a report with multiple suspect drugs or multiple distinct reactions,
those exports are lossy versus the full JSON export or the on-screen detail view.
This is consistent with `completeness_service`'s similar "primary event = events[0]"
simplification.

### services/intake_service.py

Purpose: drives the reporter-facing guided chat intake flow (session creation,
consent, the deterministic Q&A loop, and handoff to the async pipeline).

- **`EMERGENCY_WARNING_TEXT`** / **`DISCLAIMER_TEXT`** — hardcoded, user-facing safety
  copy. The disclaimer is shown once at the start of every session; the emergency
  warning is injected inline whenever `detect_emergency_language` fires.
- **`_get_session_or_404(db, session_id)`** (private) — standard 404 helper.
- **`create_session(db, reporter_type, channel, user_id) -> (IntakeSession, Report)`**
  — Creates a `Report` in `draft` status and a linked `IntakeSession` in
  `awaiting_user` status (`current_slot=None`, `slots_filled={}`), commits both, then
  writes a `session_created` `AuditLog` row (`actor` is the user's UUID string, or the
  literal `"anonymous"` for unauthenticated/anonymous reporters).
- **`record_consent(db, session_id, consent_given) -> IntakeSession`** — On consent,
  stamps `consent_given_at` (UTC now) and flips status to `active`; on refusal, flips
  status to `abandoned` (a terminal state — there's no code path back from
  `abandoned`). Always logs a `consent_recorded` audit entry.
- **`_persist_message` / `_transcript_for_llm`** (private) — thin `ChatMessage`
  insert helper, and a transcript-to-LLM-message-list converter that maps
  `ChatSender.user → "user"`, `ChatSender.agent → "assistant"`, and silently drops
  any other sender type (e.g. `system` messages like the disclaimer/emergency
  warning) from what the LLM sees.
- **`get_first_question(db, session) -> ChatMessage`** — Called right after consent.
  Persists the disclaimer as a `system`/`disclaimer` message, looks up
  `slots.first_slot()`, calls `empathy_agent.generate_next_message(transcript=[],
  next_slot_name=..., next_slot_description=..., user_just_said="(conversation
  start)")` to phrase the opening question, sets `session.current_slot`, and persists
  the agent's question.
- **`post_message(db, session_id, content) -> dict`** — The core chat turn handler.
  1. 409s if the session isn't `active`/`awaiting_user`; 403s if consent hasn't been
     recorded.
  2. Persists the user's message.
  3. Runs `empathy_agent.detect_emergency_language(content)`; if true, persists the
     emergency-warning system message and flags `show_emergency_warning` in the
     response.
  4. Records the answer into `session.slots_filled[current_slot]` (only if
     `current_slot` was set), then computes `next_slot = slots.next_slot_after(current_slot)`.
  5. **If there's no next slot** (end of the fixed question sequence): marks the
     session `completed`, clears `current_slot`, persists a hardcoded closing message,
     and calls `_finalize_report_text` — which is the one function that actually
     kicks off the async LLM/Celery pipeline.
  6. **Otherwise**: builds the full transcript so far, calls
     `empathy_agent.generate_next_message(...)` to phrase the next question (LLM
     decides *how* to ask; `slots.py` decided *which field* to ask about), advances
     `session.current_slot`, and persists the question.
  Returns a dict with both messages, session status, `is_complete`, and
  `show_emergency_warning` — this is what `POST /api/v1/intake/sessions/{id}/messages`
  returns to the frontend.
- **`_finalize_report_text(db, session) -> Report`** (private) — Concatenates every
  *user* `ChatMessage` (in order) with `\n` into `report.original_text`, sets
  `status = submitted` and `submitted_at`, writes a `status_change` audit row, then
  imports `app.workers.chains.build_intake_pipeline` (deferred import to avoid a
  circular import with the Celery app) and calls
  `.apply_async()` — this is the trigger for the whole extraction/validation/triage/
  narrative/completeness/duplicate Celery chain.
- **`get_session_detail(db, session_id) -> IntakeSession`** — plain 404-guarded fetch.

Used by every handler in `app/api/v1/intake.py` (`POST /sessions`, `POST
/sessions/{id}/consent`, `POST /sessions/{id}/messages`, `GET /sessions/{id}`).

Observations: the reconstructed `original_text` only includes user turns, not agent
questions — so downstream agents (extraction, etc.) see the reporter's raw answers
concatenated without the questions that prompted them, relying on answer content
alone to be self-explanatory. The `abandoned` status has no resume/reactivate path in
this file. Local `datetime`/`build_intake_pipeline` imports are done inline
mid-function rather than at module top — likely to dodge circular imports with the
Celery app module, worth eventually cleaning up.

### services/report_service.py

Purpose: reviewer-facing report queue/detail/edit/decision operations — the biggest
service module, backing most of the reviewer dashboard.

- **`QUEUE_FILTERS`** — a dict of named lambda filters over a `Report` query:
  `"new"` (status in `submitted`/`in_review`), `"serious_urgent"` (seriousness_flag in
  `serious`/`urgent` — note: compared against raw strings `["serious", "urgent"]`,
  not the enum members directly, relying on SQLAlchemy enum coercion), `"missing_info"`
  (status == `needs_followup`), `"ready_for_review"` (status == `ready_for_review`),
  `"duplicate_check"` (Postgres array `triage_categories` contains
  `["duplicate_report"]`, via SQLAlchemy's `.contains()` on the ARRAY column).
- **`get_queue(db, queue, page=1, page_size=25) -> list[Report]`** — 400s on an
  unknown queue name; otherwise applies the filter, orders by `created_at desc`,
  paginates with `offset`/`limit`.
- **`get_report_or_404` / `get_report_detail_bundle`** — standard fetch helpers; the
  bundle assembles `report`, `patient`, `products` (suspect-first ordering via
  `order_by(Product.suspect_flag.desc())`), `events`, `followups` (newest-requested
  first), and the full `messages` transcript for that report, all in one dict.
- **`patch_report(db, report_id, payload, actor) -> Report`** — Human-in-the-loop
  edit endpoint logic. For each of `reviewer_notes`, `patient`, `products` (list of
  partial updates keyed by `product_id`), and `events` (list of partial updates keyed
  by `event_id`): applies only the fields present in the payload via
  `setattr`/`hasattr` (so unknown keys are silently ignored, not rejected), and writes
  a `human_edit` `AuditLog` row per changed entity with stringified before/after
  column snapshots (`str(getattr(...))` over every column, not just changed ones).
  Product/event updates additionally verify the referenced row actually belongs to
  `report_id` before applying (`if product is None or str(product.report_id) !=
  str(report_id): continue`), silently skipping mismatches rather than erroring.
- **`approve_report(db, report_id, reviewer_notes, actor) -> Report`** — Sets status
  to `approved`, optionally overwrites `reviewer_notes`, logs a `status_change` audit
  entry. This is a terminal, one-way state transition in this codebase (no
  "unapprove").
- **`request_followup(db, report_id, missing_field, question_text, actor) -> FollowUp`**
  — Creates a `FollowUp` row, flips report status to `needs_followup` and
  `follow_up_required=True`, logs a `followup_requested` audit entry. This is the
  manual/reviewer-initiated counterpart to the automatic follow-up generation in
  `pipeline_tasks.score_completeness_task`.
- **`respond_followup(db, followup_id, response_text, actor) -> FollowUp`** — Records
  the response, marks the `FollowUp` `answered` with a completion timestamp, logs a
  `followup_answered` audit entry, then **appends** the response to
  `report.original_text` (`f"{original_text}\n\nFollow-up ({field}): {response}"`)
  and re-triggers the full `build_intake_pipeline(...).apply_async()` — so answering
  a follow-up re-runs extraction/validation/triage/narrative/completeness/duplicate
  detection over the appended text.
- **`mark_duplicate(db, report_id, duplicate_of_report_id, actor) -> Report`** —
  404s if either report doesn't exist, sets `report.duplicate_of_report_id`, logs a
  `marked_duplicate` audit entry. Does not change `report.status` or
  `triage_categories`, and does not touch the *other* report at all (one-directional
  link only).

Used by `app/api/v1/reports.py` (list/get/patch/reprocess), `app/api/v1/reviewer.py`
(queues, approve, request-followup, mark-duplicate), and
`app/api/v1/followups.py` (respond). `reports.py`'s `reprocess_report` endpoint
bypasses `report_service` entirely and calls `build_intake_pipeline` directly.

Observations: `patch_report`'s audit "before" snapshot stringifies *every* column on
the entity even when only one field changed, which is verbose but simple; there's no
optimistic-locking/version check, so concurrent reviewer edits could race. Re-running
the whole Celery pipeline on every follow-up response (rather than a targeted
re-extraction) is simple but could be costly/slow for reports with many follow-up
rounds, and could re-trigger triage/narrative changes an approver already reviewed.

### services/slots.py

Purpose: the deterministic, fixed guided-intake question sequence — the state
machine that decides *which* field to ask about next in the chat flow. Explicitly
documented in its own module docstring as separate from the empathy agent's job,
which only decides *how* to phrase each question.

- **`SLOTS`** — an ordered list of 8 dicts (`name`, `description`), in this exact
  order: `suspect_product_name`, `product_start_date`, `event_description`,
  `event_start_date`, `hospitalized`, `medicine_stopped`, `improved_after_stopping`,
  `reporter_relationship`. Note this slot list is **not** identical to
  `completeness_service.CHECKLIST` — e.g. `product_dose`, `patient_demographics`, and
  `event_outcome` are in the completeness checklist but have no corresponding intake
  slot, meaning the guided chat alone cannot achieve a 100% completeness score; those
  fields must come from the extraction agent inferring them from free text, or from a
  later follow-up round.
- **`SLOT_ORDER`** / **`SLOT_BY_NAME`** — derived lookup structures (list of names;
  name-to-slot-dict map). `SLOT_BY_NAME` is defined but not actually referenced
  anywhere else in this file.
- **`first_slot() -> dict`** — returns `SLOTS[0]` (`suspect_product_name`).
- **`next_slot_after(current_slot: str | None) -> dict | None`** — `None` input (or
  an unrecognized/stale slot name not found in `SLOT_ORDER`) restarts at `SLOTS[0]`;
  otherwise returns the next slot in sequence, or `None` once the last slot
  (`reporter_relationship`) has been reached, signaling "intake complete" to
  `intake_service.post_message`.

Used exclusively by `services/intake_service.py` (`first_slot` in
`get_first_question`, `next_slot_after` in `post_message`).

Observation: `next_slot_after` silently resets to the first slot on any unrecognized
`current_slot` value rather than raising — defensive, but could mask a bug (e.g. a
typo'd slot name) by quietly restarting the questionnaire instead of failing loudly.

### services/__init__.py

Empty file (no content) — marks `app/services` as a regular Python package. No
re-exports; all consumers import submodules directly (e.g. `from app.services import
report_service` or `from app.services.slots import first_slot`).

## Core / App Infrastructure

### config.py

Purpose: the single source of application configuration, a Pydantic
`BaseSettings` subclass populated from environment variables / a `.env` file.

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    DATABASE_URL: str = "postgresql+psycopg://safesignal:safesignal@localhost:5432/safesignal"
    REDIS_URL: str = "redis://localhost:6379/0"
    JWT_SECRET: str = "dev-secret-change-me"
    JWT_EXPIRE_MINUTES: int = 1440
    ENV: str = "development"
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

settings = Settings()
```

`settings` is a module-level singleton instantiated at import time; every other file
that needs configuration (`security.py`, `agents/client.py`, `main.py`, etc.) imports
this one object rather than constructing its own `Settings()`. `extra="ignore"` means
unrecognized env vars (e.g. leftover Postgres/Anthropic vars from `.env.example`) are
silently ignored rather than raising a validation error.

**Important — current migration state (this file has uncommitted changes):** As of
this writing, the working tree is mid-migration, but in the **opposite direction**
from what might be assumed. `git diff` shows the last commit (`HEAD`) had:
```
ANTHROPIC_API_KEY: str = ""
```
and the current *uncommitted* on-disk version (documented above, and what is actually
in effect right now) has **replaced** that with `OPENAI_API_KEY` + `OPENAI_MODEL`.
The same pattern holds across the whole call chain:
- `backend/app/agents/client.py` currently does `from openai import OpenAI` and calls
  `client.chat.completions.create(...)` (OpenAI's Chat Completions API shape,
  including OpenAI-style `tools`/`tool_choice` function-calling), reading
  `settings.OPENAI_MODEL` and `settings.OPENAI_API_KEY`.
- `backend/app/workers/pipeline_tasks.py` imports `openai` (not `anthropic`) and its
  `RETRYABLE_LLM_ERRORS` tuple (renamed from `RETRYABLE_ANTHROPIC_ERRORS`) references
  `openai.RateLimitError`, `openai.APIConnectionError`, `openai.InternalServerError`.
- `backend/requirements.txt` currently pins `openai>=1.54.0` where the last commit had
  `anthropic>=0.69.0`.
- The root `.env.example` currently documents `OPENAI_API_KEY`/`OPENAI_MODEL` where
  the last commit documented `ANTHROPIC_API_KEY` only.

So: **the committed/last-known-good state of this codebase was Anthropic-based; the
current uncommitted working tree has been switched over to OpenAI**, consistently
across config, the shared agent client, and the Celery worker's retryable-exception
list. All five agent modules (`empathy_agent.py`, `extraction_agent.py`,
`followup_agent.py`, `narrative_agent.py`, `triage_agent.py`) also show as modified in
git status, consistent with adjusting their prompt/response handling for the new
client shape. This is worth flagging to the team: if the intent (per the project's
stated stack — "Anthropic Claude") was actually to move *toward* Anthropic, the
working tree currently represents a regression/rollback to OpenAI, not a step toward
Claude. Given the task framing that assumed an OpenAI→Anthropic migration, the
on-disk reality found here is the reverse and should be reconciled with whoever is
driving this change before merging.

Other observations: `JWT_SECRET` defaults to the obviously-insecure literal
`"dev-secret-change-me"` if not overridden — fine for local dev, dangerous if ever
deployed with the default intact (nothing in this file enforces overriding it in
non-development `ENV`). `CORS_ORIGINS` defaults to a single hardcoded Vite dev URL.

### security.py

Purpose: password hashing and JWT issuance/verification — the cryptographic
primitives underlying authentication.

- **`ALGORITHM = "HS256"`** — module constant, symmetric JWT signing using
  `settings.JWT_SECRET` as the shared key (not RS256/asymmetric).
- **`hash_password(password: str) -> str`** — `bcrypt.hashpw` with a fresh
  `bcrypt.gensalt()` per call, decoded back to `str` for storage.
- **`verify_password(password: str, password_hash: str) -> bool`** — `bcrypt.checkpw`.
- **`create_access_token(user_id: UUID, role: str) -> str`** — Builds a JWT payload
  `{"sub": str(user_id), "role": role, "exp": now_utc + JWT_EXPIRE_MINUTES}` and signs
  it with `jose.jwt.encode`. The role is embedded directly in the token (not looked
  up fresh from the DB on every request) — see `dependencies.get_current_user`, which
  *does* still re-fetch the `User` row, so a role change takes effect on next token
  issuance/DB read of that fresh object, but stale tokens issued before a role change
  would carry the old role claim if anything trusted the token's `role` claim directly
  (nothing currently does — `get_current_user` uses `payload["sub"]` only, not
  `payload["role"]`).
- **`decode_access_token(token: str) -> dict`** — Wraps `jose.jwt.decode`, catching
  `JWTError` (covers expiry and signature/format problems) and re-raising as a plain
  `ValueError("Invalid or expired token")` — decouples callers from the `jose`
  library's exception types.

Used by `services/auth_service.py` (`hash_password`, `verify_password`,
`create_access_token`) and `dependencies.py` (`decode_access_token`, in both
`get_current_user` and `get_current_user_optional`). Also imported by `seed.py` to
hash the demo users' passwords.

### dependencies.py

Purpose: FastAPI dependency-injection primitives — DB session lifecycle,
current-user resolution, and role-based access control.

- **`oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)`**
  — declares the Bearer-token scheme for OpenAPI docs; `auto_error=False` means a
  missing token doesn't auto-raise, letting `get_current_user` produce a consistent
  401 (with `WWW-Authenticate: Bearer` header) itself, and letting
  `get_current_user_optional` treat a missing token as "anonymous" instead of erroring.
- **`get_db() -> Generator[Session, None, None]`** — the standard SQLAlchemy
  session-per-request generator dependency: yields a fresh `SessionLocal()` and closes
  it in a `finally` block regardless of success/exception.
- **`get_current_user(token, db) -> User`** — Decodes the JWT via
  `security.decode_access_token`, extracts `payload["sub"]` as a `UUID`, and loads the
  `User` row fresh from the DB. Raises a single reusable `401` (`credentials_error`)
  for every failure mode: no token, decode failure, malformed/missing `sub`, or user
  not found in the DB (e.g. deleted since token issuance) — all indistinguishable to
  the client, which is appropriate for auth error messaging.
- **`require_role(*roles: UserRole)`** — a dependency *factory*: returns a nested
  `dependency(user=Depends(get_current_user))` closure that 403s if
  `user.role not in roles`. Used inline at route declaration, e.g.
  `Depends(require_role(UserRole.reviewer, UserRole.admin))`, giving each route
  fine-grained per-role gating without a central permissions table.
- **`get_current_user_optional(token, db) -> User | None`** — Same decode logic as
  `get_current_user`, but returns `None` on any failure (missing token, bad token,
  user not found) instead of raising — used where a route accepts both authenticated
  and anonymous callers (the intake flow, where anonymous/self-reporting is allowed).

Used throughout `app/api/v1/*`: `get_db` in essentially every route; `get_current_user`
where auth is required but no specific role restriction applies (e.g. `GET
/auth/me`); `require_role(...)` on all reviewer-only endpoints (`reports.py`,
`reviewer.py`); `get_current_user_optional` in `intake.py` so unauthenticated
reporters can start/continue an intake session while logged-in users get attribution.

### main.py

Purpose: constructs and configures the FastAPI application object — the ASGI entry
point run by `uvicorn app.main:app`.

Sequence, in order:
1. `configure_logging()` from `app.core.logging_config` is called at **module import
   time**, before the `FastAPI()` app is even constructed — so basic logging config is
   in effect for anything that logs during app startup.
2. `app = FastAPI(title="SafeSignal AI", version="0.1.0")`.
3. `CORSMiddleware` is added with `allow_origins=settings.CORS_ORIGINS`,
   `allow_credentials=True`, and both `allow_methods`/`allow_headers` wide open
   (`["*"]`) — origins are the only restricted axis.
4. `app.include_router(api_router, prefix="/api/v1")` — mounts every route defined
   across `app/api/v1/*` (auth, intake, reports, reviewer, followups, export, health)
   under a single versioned prefix.
5. A bare `GET /` root route returns `{"service": "SafeSignal AI", "status":
   "running"}` — a simple unversioned liveness/identity check outside the `/api/v1`
   prefix.

There are **no** `@app.on_event("startup")`/`"shutdown"` handlers and no `lifespan`
context manager in this file — DB table creation is handled separately via Alembic
migrations (see `entrypoint.sh`) and/or `seed.py`, not at app startup.

Observation: CORS `allow_methods`/`allow_headers` being `"*"` combined with
`allow_credentials=True` is technically valid per the CORS spec (browsers still
require an explicit origin, which is provided), but it's a broader grant than
strictly necessary for a small, fixed set of API routes — worth tightening if this
ever needs to pass a stricter security review.

### seed.py

Purpose: standalone idempotent-ish seeding script (`python -m app.seed`), not
imported by the running application — creates baseline users and demo reports so a
fresh dev/demo database has content to show immediately.

- **`upsert_user(db, email, name, role, password) -> User`** — Looks up by email
  first; if found, returns the existing row untouched (does **not** update
  name/role/password on a re-run); otherwise creates it with
  `security.hash_password(password)`.
- **`seed()`** — Calls `Base.metadata.create_all(bind=engine)` (creates any missing
  tables directly from the ORM models — this is a schema-creation path independent
  of Alembic, meant for quick local bring-up) then:
  1. Upserts three users: `admin@safesignal.ai` (admin), `reviewer@safesignal.ai`
     (reviewer), `caregiver@example.com` (caregiver) — all with the hardcoded
     password `"changeme123"`.
  2. If `Report` already has any rows, **skips all demo-report creation entirely**
     (an early `return`) — so this script is only fully idempotent for the users; it
     won't add/refresh demo reports on subsequent runs once at least one report
     exists in the DB, from any source.
  3. Otherwise inserts three hand-crafted demo reports covering different pipeline
     states: (1) `ready_for_review`, non-serious, completeness 85/`minor_followup`,
     with a full patient/product/event set and pre-written narrative; (2) `submitted`,
     serious/urgent (breathing difficulty), completeness 55/`incomplete_usable`,
     `show_emergency_warning=True`; (3) `needs_followup`, completeness
     35/`needs_major_followup`, `follow_up_required=True`, minimal data (no patient
     record at all). None of these demo reports have `generated_narrative` set except
     report 1, and none actually ran through the real Celery pipeline — their
     triage/completeness fields are hand-set to *simulate* what the pipeline would
     have produced.
- **`if __name__ == "__main__": seed()`** — CLI entry point.

Not called by any route or worker; it's a developer/ops tool only, likely invoked via
a Docker Compose one-off command or a Makefile target (not present in the file set
reviewed here).

Observation: hardcoded demo password `"changeme123"` for all three seeded users —
appropriate for local/demo use but would need to be flagged/rotated if this script
were ever run against a shared or production-adjacent environment. The "skip if any
report exists" idempotency check on step 2 means partial/failed prior runs (e.g. a
crash after report 1 but before report 3) would leave the dataset silently incomplete
on any subsequent script run.

### core/logging_config.py

Purpose: one-shot process-wide logging setup.

- **`configure_logging() -> None`** — a thin wrapper around
  `logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s
  [%(name)s] %(message)s")`. No handlers, file output, log rotation, or structured
  (JSON) logging are configured — everything goes to the default stream handler
  (stderr) as plain text.

Called once, at import time, from `app/main.py` (before the `FastAPI()` app is
constructed). Not called anywhere in the Celery worker startup path reviewed in this
file set — meaning Celery worker processes may rely on Celery's own default logging
configuration rather than this function, unless invoked elsewhere not covered here.

Observation: `logging.basicConfig` is a no-op if the root logger already has handlers
attached (e.g. if something else configured logging first in the same process) — order
of imports matters, and this is a common source of "my log format changed" bugs when
refactoring import order.

### core/__init__.py

Empty file — marks `app/core` as a regular Python package. No re-exports.

### __init__.py

Empty file — marks `app/` (the top-level `app` package) as a regular Python package.
No re-exports; every module in this codebase is imported via its full dotted path
(e.g. `from app.services import report_service`), never via a package-level shortcut.

## Packaging & Deployment

### Dockerfile

Purpose: builds the backend container image.

- Base image: `python:3.12-slim`.
- Installs OS build dependencies via `apt-get`: `build-essential`, `libpq-dev` (for
  compiling/linking `psycopg`'s C extensions if the binary wheel isn't used — though
  `requirements.txt` actually pins `psycopg[binary]`, which usually bundles libpq and
  wouldn't strictly need this), and `curl`; cleans up apt lists afterward to keep the
  image smaller.
- `COPY requirements.txt .` then `pip install --no-cache-dir -r requirements.txt`
  **before** `COPY . .` — correct layer-caching order (dependency installation is
  cached separately from application code changes).
- `COPY . .` copies the entire backend build context into `/app`.
- `RUN chmod +x entrypoint.sh` ensures the entrypoint script is executable regardless
  of source file permissions (useful when building on Windows, where executable bits
  aren't tracked by git the same way).
- `ENTRYPOINT ["./entrypoint.sh"]` with `CMD ["uvicorn", "app.main:app", "--host",
  "0.0.0.0", "--port", "8000"]` — the entrypoint script runs first and receives the
  `CMD` array as `"$@"` to exec afterward (standard entrypoint+cmd composition
  pattern), so `docker run <image>` boots Uvicorn serving `app.main:app` on all
  interfaces, port 8000, by default, but the command can be overridden (e.g. for the
  Celery worker/beat services in `docker-compose.yml`, which presumably reuse this
  same image with a different `CMD`/`command` override — not reviewed in this pass).

### entrypoint.sh

Purpose: container startup wrapper — runs before the main process.

```sh
#!/bin/sh
set -e
echo "Waiting for database and applying migrations..."
alembic upgrade head
exec "$@"
```

`set -e` aborts immediately if `alembic upgrade head` fails, preventing the app (or
Celery worker, if this image/entrypoint is reused for worker containers too) from
starting against an unmigrated/broken schema. `exec "$@"` replaces the shell process
with whatever `CMD` was passed (e.g. the `uvicorn` invocation from the Dockerfile, or
a Celery worker command), so the app process becomes PID 1 and correctly receives
signals (SIGTERM on `docker stop`) instead of being a child of a lingering shell.

Observation: despite the echoed message ("Waiting for database..."), there is no
actual wait/retry loop here — if Postgres isn't yet accepting connections when this
runs (e.g. a race at `docker compose up` time before the `postgres` service is fully
ready), `alembic upgrade head` will simply fail and, due to `set -e`, the container
will exit rather than retry. This relies on Docker Compose's `depends_on`/healthcheck
configuration (not reviewed in this pass) to sequence startup correctly, or on
Docker's own restart policy to retry the container.

### requirements.txt

Purpose: pinned Python dependencies for the backend image (installed via
`pip install -r requirements.txt` in the Dockerfile).

Current pinned versions (as currently on disk, including uncommitted changes):
```
fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy==2.0.36
alembic==1.14.0
psycopg[binary]==3.2.3
pydantic==2.10.4
email-validator==2.2.0
pydantic-settings==2.7.0
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
bcrypt==4.2.1
python-multipart==0.0.20
celery[redis]==5.4.0
redis==5.2.1
openai>=1.54.0
tenacity==9.0.0
reportlab==4.2.5
pytest==8.3.4
pytest-asyncio==0.25.0
httpx==0.28.1
```

Grouped by role: web framework (`fastapi`, `uvicorn[standard]`); ORM/migrations
(`sqlalchemy`, `alembic`, `psycopg[binary]`); validation/config (`pydantic`,
`pydantic-settings`, `email-validator`); auth (`python-jose[cryptography]` for JWT,
`passlib[bcrypt]` + `bcrypt` for password hashing — note both `passlib[bcrypt]` and a
direct `bcrypt` pin are present, though `security.py` only imports `bcrypt` directly,
not `passlib`, so `passlib[bcrypt]` currently appears to be an unused dependency in
this file set); file upload support (`python-multipart`); async task queue
(`celery[redis]`, `redis`); LLM SDK (`openai>=1.54.0` — **unpinned upper bound**,
unlike every other dependency in this file which uses exact `==` pins); retry logic
(`tenacity`, though not observed in use in any file reviewed in this pass — the actual
Celery-level retry mechanism used by `pipeline_tasks.py` is Celery's own
`autoretry_for`/`retry_backoff`, not `tenacity`); PDF generation (`reportlab`, used by
`export_service.py`); testing (`pytest`, `pytest-asyncio`, `httpx` — `httpx` also
doubles as a dependency of FastAPI's `TestClient`).

**Anthropic/OpenAI SDK note (uncommitted change):** the last committed version of
this file pinned `anthropic>=0.69.0`; the current, uncommitted working-tree version
(shown above) has **removed** the `anthropic` dependency and **added**
`openai>=1.54.0` in its place — consistent with the same reversal described under
`config.py` above (committed state = Anthropic, current working tree = OpenAI). No
other dependency lines changed in this diff (a 1-line swap). This is flagged here as
the same open question raised in the `config.py` section: confirm with the team
whether this OpenAI reintroduction is the intended direction before committing it,
since it contradicts the project's documented "Anthropic Claude" stack.
