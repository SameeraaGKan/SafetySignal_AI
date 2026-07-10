# SafeSignal AI Backend: API Routes, Database Models, Migrations, and Schemas

This document covers three layers of the FastAPI backend that work together on every request. **`api/`** contains the FastAPI routers — each endpoint declares a Pydantic request model for its body/query params and a Pydantic response model for its output, and delegates the actual business logic to a `services/` module (not covered here) that takes a SQLAlchemy `Session` and does the real work. **`schemas/`** holds those Pydantic models: the request/response contracts that validate incoming JSON and serialize outgoing JSON (many use `model_config = {"from_attributes": True}` so they can be built directly from ORM objects). **`db/`** is the persistence layer: `db/models/` are the SQLAlchemy 2.0 declarative ORM classes that map Python objects to Postgres tables, and `db/migrations/` (Alembic) is what actually creates/evolves those tables in the database. The typical request flow is: router receives a request → FastAPI validates it against a schema → a dependency (`get_db`, `get_current_user`, `require_role`, etc., defined in `app/dependencies.py`) supplies a DB session and/or authenticated user → a service function reads/writes `db/models` ORM objects → the router wraps the result in a response schema and returns it.

A cross-cutting note: none of the SQLAlchemy models in this codebase declare ORM-level `relationship()`/`back_populates` — every table-to-table link (e.g. `Report` → `Patient`/`Product`/`Event`/`FollowUp`, `IntakeSession` → `ChatMessage`) is a plain foreign-key column only. Any joining/aggregation across tables (e.g. building a `ReportDetail`) is therefore done manually in `services/report_service.py` (not covered in this document) rather than via SQLAlchemy relationship traversal or `joinedload`.

## API Routes

### backend/app/api/v1/auth.py

Registration, login, and "who am I" endpoints. Router prefix: `/auth`, tag `auth`.

- **`POST /auth/register`** — `response_model=UserOut`, status 201. Body: `RegisterRequest`. Calls `services.auth_service.register_user(db, payload)` and returns the created `User` (serialized via `UserOut`). No auth required (this is how patients/caregivers/HCPs self-register). Role is caller-supplied via the request body — the route itself does not restrict which roles can register (any `RegisterRequest.role` value, including `reviewer`/`admin`, is accepted; whatever restriction exists, e.g. `SELF_REGISTERABLE_ROLES` in `schemas/auth.py`, is presumably enforced inside `auth_service.register_user`, not in this file).
- **`POST /auth/login`** — `response_model=TokenResponse`. Body: `LoginRequest`. Calls `services.auth_service.authenticate_user(db, payload)`, which returns `(user, token)`; the route wraps them into a `TokenResponse`. No auth required.
- **`GET /auth/me`** — `response_model=UserOut`. Requires an authenticated user via `Depends(get_current_user)` (bearer token, `app/dependencies.py`). Simply echoes back the current user.

### backend/app/api/v1/export.py

Reviewer-only report export endpoint. Router prefix: `/reports`, tag `export`.

- **`GET /reports/{report_id}/export`** — Query param `format` (default `"json"`, must be one of `json`/`csv`/`pdf`; anything else raises `HTTPException(400, "format must be one of: json, csv, pdf")`). Requires `require_role(UserRole.reviewer, UserRole.admin)` (the `REVIEWER_ROLES` tuple). Logic:
  1. Calls `report_service.get_report_or_404(db, report_id)` to validate the report exists (404 otherwise).
  2. Dispatches to `export_service.export_json` / `export_csv` / `export_pdf` based on `format`.
  3. Writes an `AuditLog` row (`action="export"`, `actor="reviewer"`, `after_value={"format": format}`) and commits it — **note**: `actor` is hardcoded to the literal string `"reviewer"` rather than the authenticated user's id, even though the dependency `_: User = Depends(...)` has the actual user available (bound to `_` and discarded). This differs from other reviewer endpoints (e.g. `reviewer.py`) which pass `actor=str(user.user_id)`.
  4. Returns a raw `Response` with the appropriate `media_type` (`application/json`, `text/csv`, `application/pdf`) and a `Content-Disposition: attachment` header naming the file `report_{report_id}.{format}`.
  - No dedicated Pydantic response schema is used here — the body is raw bytes/str produced by `export_service`.

### backend/app/api/v1/followups.py

Endpoint for a reporter (or reviewer) to answer a follow-up question that was raised on their report. Router prefix: `/followups`, tag `followups`.

- **`POST /followups/{followup_id}/respond`** — `response_model=FollowUpOut`. Body: `RespondFollowupRequest` (`response_text: str`). Uses `Depends(get_current_user_optional)` — auth is **optional**, since reporters answering a follow-up chat prompt may not be authenticated. If a user is present, `actor = str(user.user_id)`; otherwise `actor = "reporter"`. Calls `report_service.respond_followup(db, followup_id, payload.response_text, actor=actor)` and returns it as `FollowUpOut`.

### backend/app/api/v1/health.py

Liveness/readiness probes, no auth, no tag prefix on the paths (tag `health` only).

- **`GET /health`** — returns `{"status": "ok"}` unconditionally; pure liveness check, no DB access.
- **`GET /health/ready`** — depends on `get_db`, executes `SELECT 1` against the database to verify connectivity, then returns `{"status": "ready"}`. Any DB failure would surface as an unhandled exception (500), not a graceful error response.

### backend/app/api/v1/intake.py

The chat-based adverse-event intake flow that patients/caregivers/HCPs use to report an event. Router prefix: `/intake`, tag `intake`.

- **`POST /intake/sessions`** — `response_model=CreateSessionResponse`, status 201. Body: `CreateSessionRequest` (`reporter_type`, `channel` default `chat`). Auth optional (`get_current_user_optional`). Calls `intake_service.create_session(db, payload.reporter_type, payload.channel, user.user_id if user else None)`, which creates both an `IntakeSession` and a linked `Report` in one step. Returns `CreateSessionResponse(session_id, report_id, requires_consent=True)`. Note: `CreateSessionResponse` has an optional `first_question` field, but this endpoint never populates it (it's omitted from the constructor call so it defaults to `None`) — the first question is instead surfaced later, from the consent endpoint.
- **`POST /intake/sessions/{session_id}/consent`** — Body: `ConsentRequest` (`consent_given: bool`). No response_model declared (returns a raw `dict`). Calls `intake_service.record_consent(db, session_id, payload.consent_given)`. If consent was given, it also calls `intake_service.get_first_question(db, session)` and returns `{"status": "consent_recorded", "first_question": ChatMessageOut.model_validate(first_question)}`; if declined, returns `{"status": "consent_declined"}` (and presumably no further chat proceeds — enforced in the service layer, not visible here).
- **`POST /intake/sessions/{session_id}/messages`** — `response_model=PostMessageResponse`. Body: `PostMessageRequest` (`content: str`). No auth dependency at all (not even optional) — this endpoint is fully open given a valid `session_id`. Calls `intake_service.post_message(db, session_id, payload.content)`, which returns a dict with `user_message`, `agent_message`, `session_status`, `is_complete`, `show_emergency_warning`; the route re-wraps these into the typed `PostMessageResponse`. This is where the AI extraction/agent pipeline is presumably invoked per chat turn (inside `intake_service`, not this file).
- **`GET /intake/sessions/{session_id}`** — `response_model=SessionDetailResponse`. No auth dependency. Calls `intake_service.get_session_detail(db, session)` for session metadata, then separately queries `ChatMessage` directly (`db.query(ChatMessage).filter(...).order_by(ChatMessage.created_at).all()`) rather than going through a service function — the only place in this file that touches the ORM directly instead of delegating to `services`. Builds and returns a `SessionDetailResponse`.
- **`POST /intake/manual`** — `response_model=ManualIntakeResponse`, status 201. Body: `ManualIntakeRequest` (`reporter_type`, optional `pasted_note`, optional `structured_fields`). Auth optional. This is the "paste a note / manual form" intake path, bypassing the chat flow entirely:
  1. Constructs a `Report` ORM object directly in the route (`source_channel=SourceChannel.manual_form`, `original_text=payload.pasted_note or ""`, `status=ReportStatus.submitted`, `reported_by_user_id=user.user_id if user else None`), adds/commits/refreshes it.
  2. Note: `payload.structured_fields` is accepted by the schema but **never used** in this handler — it's read from the request but silently dropped, which is worth flagging to a future maintainer (either dead code in the schema or a missing feature in this handler).
  3. Locally imports `from app.workers.chains import build_intake_pipeline` (deferred import, presumably to avoid a circular import between `api` and `workers`) and dispatches `build_intake_pipeline(str(report.report_id)).apply_async()` — a Celery async task chain that presumably runs the extraction/triage/narrative pipeline against the newly created report.
  4. Returns `ManualIntakeResponse(report_id, status=report.status.value)`.

### backend/app/api/v1/reports.py

Reviewer queue browsing and report editing. Router prefix: `/reports`, tag `reports`. All three endpoints require `require_role(UserRole.reviewer, UserRole.admin)`.

- **`GET /reports`** — `response_model=list[ReportListItem]`. Query params: `queue` (default `"new"`), `page` (default 1, `ge=1`). Calls `report_service.get_queue(db, queue, page=page)`. The meaning of the `queue` string values (e.g. "new", "needs_followup", etc.) is defined in `report_service`, not visible in this file.
- **`GET /reports/{report_id}`** — `response_model=ReportDetail`. Calls `report_service.get_report_detail_bundle(db, report_id)` which returns a dict bundle (`report`, `patient`, `products`, `events`, `followups`, `messages`). The route manually flattens the `Report` ORM row's columns via `{c.name: getattr(report, c.name) for c in report.__table__.columns}` and spreads them alongside the nested bundle pieces into `ReportDetail(...)`. This column-introspection pattern is repeated identically in four separate places across `reports.py` and `reviewer.py` — a candidate for a small shared helper to avoid drift.
- **`PATCH /reports/{report_id}`** — `response_model=ReportDetail`. Body: `ReportPatchRequest` (optional `patient`/`products`/`events` dicts/lists and `reviewer_notes`). Calls `report_service.patch_report(db, report_id, payload.model_dump(exclude_none=True), actor=str(user.user_id))`, i.e. it passes only the fields the client actually set. Then re-fetches the bundle and re-serializes the same way as `GET`.
- **`POST /reports/{report_id}/reprocess`** — No response_model (raw `dict`). Locally imports `build_intake_pipeline` (again a deferred import) and re-enqueues the Celery pipeline for an existing report, returning `{"status": "reprocessing_queued"}`. Useful for re-running AI extraction/triage after a manual edit or pipeline fix.

### backend/app/api/v1/reviewer.py

Reviewer workflow actions: queue listing, approve, request follow-up, mark duplicate. No router `prefix` (mixed paths), tag `reviewer`. All endpoints require `require_role(UserRole.reviewer, UserRole.admin)`.

- **`GET /reviewer/queues`** — Query param `queue` (default `"new"`, plain string param, not declared via `Query()`). No response_model (raw `dict`). Calls `report_service.get_queue(db, queue)` and returns `{"queue": queue, "reports": [ReportListItem.model_validate(r) for r in reports]}`. Imports `ReportListItem` locally inside the function body rather than at module top (only local import in this file that isn't for circular-import avoidance — `report.py`'s other schemas are already imported at top-level, so this looks like an oversight/inconsistency rather than a necessity).
- **`POST /reports/{report_id}/approve`** — `response_model=ReportDetail`. Body: `ApproveRequest` (`reviewer_notes: str | None`). Calls `report_service.approve_report(db, report_id, payload.reviewer_notes, actor=str(user.user_id))`, then rebuilds and returns `ReportDetail` the same way as in `reports.py`.
- **`POST /reports/{report_id}/request-followup`** — `response_model=FollowUpOut`. Body: `RequestFollowupRequest` (`missing_field`, `question_text`). Calls `report_service.request_followup(db, report_id, payload.missing_field, payload.question_text, actor=str(user.user_id))`.
- **`POST /reports/{report_id}/mark-duplicate`** — `response_model=ReportDetail`. Body: `MarkDuplicateRequest` (`duplicate_of_report_id: UUID`). Calls `report_service.mark_duplicate(db, report_id, payload.duplicate_of_report_id, actor=str(user.user_id))`, then rebuilds/returns `ReportDetail`.
- Note: this router and `reports.py` both mount handlers under the `/reports/...` path prefix (this file mounts them without a shared `prefix=` and instead hardcodes `/reports/{report_id}/approve` etc. per-route), while `GET /reports/{report_id}` (detail) lives in `reports.py` and `POST /reports/{report_id}/approve` etc. live here — the "reports" resource's endpoints are split across two files rather than consolidated in one.

### backend/app/api/v1/router.py

Aggregates every versioned sub-router into a single `api_router`, in this include order: `health`, `auth`, `intake`, `reports`, `reviewer`, `followups`, `export`. This `api_router` is presumably mounted under `/api/v1` (or similar) by the top-level FastAPI app (not in scope here). No logic beyond composition.

### backend/app/api/v1/__init__.py

Empty package marker (file exists but has no content) — makes `app.api.v1` importable as a package.

### backend/app/api/__init__.py

Empty package marker (file exists but has no content) — makes `app.api` importable as a package.

## Database Models

All models inherit from `Base` (`DeclarativeBase`) defined in `db/base.py`, use SQLAlchemy 2.0 `Mapped`/`mapped_column` typed declarative style, and use Postgres-specific `UUID` and `JSONB` column types from `sqlalchemy.dialects.postgresql`. Every table uses a UUID primary key generated client-side via `default=uuid.uuid4` (not a DB-side `gen_random_uuid()`). As noted above, there are **no `relationship()` declarations anywhere** — every association below is a bare foreign key column, and callers must query/join manually.

### backend/app/db/models/enums.py

Defines every enum used across the schema, all as `str`-mixin `enum.Enum` subclasses (so they serialize as plain strings in JSON and compare equal to their string value):

- `UserRole`: patient, caregiver, healthcare_professional, reviewer, admin
- `ConsentStatus`: not_requested, granted, declined, withdrawn
- `ReporterType`: patient, caregiver, healthcare_professional, hospital, pharmacy, field_team
- `SourceChannel`: chat, manual_form, upload
- `SessionStatus`: active, awaiting_user, completed, abandoned
- `ChatSender`: user, agent, system
- `ChatMessageType`: text, question, disclaimer, emergency_warning
- `ReportStatus`: draft, submitted, in_review, needs_followup, ready_for_review, approved, exported
- `SeriousnessFlag`: non_serious, serious, urgent
- `CompletenessBand`: pv_ready, minor_followup, incomplete_usable, needs_major_followup
- `Sex`: male, female, other, unknown
- `AgeUnit`: years, months, days
- `Outcome`: recovered, recovering, not_recovered, recovered_with_sequelae, fatal, unknown
- `FollowUpStatus`: pending, answered, expired

Each is mapped to a corresponding Postgres native `ENUM` type (e.g. `user_role`, `report_status`) via SQLAlchemy's `Enum(EnumClass, name="...")` in the individual model files, and those exact Postgres enum type names/values are what's baked into the initial migration.

### backend/app/db/models/user.py

Table `users` — application accounts (patients, caregivers, HCPs, reviewers, admins).

- `user_id: UUID` — PK, default `uuid4`.
- `role: UserRole` — required, Postgres enum `user_role`.
- `name: String(200)` — required.
- `email: String(320)` — required, **unique + indexed** (`unique=True, index=True`).
- `phone: String(30)` — nullable.
- `organization: String(200)` — nullable.
- `consent_status: ConsentStatus` — required, default `not_requested`, enum `consent_status`.
- `consent_at: DateTime(timezone=True)` — nullable.
- `password_hash: String(255)` — required (auth is local password-hash based, not delegated to a third party).
- `created_at` / `updated_at: DateTime(timezone=True)` — server-side `now()` default; `updated_at` also has `onupdate=func.now()`.

No relationships. `Report.reported_by_user_id` is a bare FK to `users.user_id` elsewhere.

### backend/app/db/models/report.py

Table `reports` — the central entity: one adverse-event report, populated incrementally by the intake pipeline and edited by reviewers.

- `report_id: UUID` — PK.
- `reporter_type: ReporterType` — required, enum `reporter_type`.
- `source_channel: SourceChannel` — required, enum `source_channel` (chat/manual_form/upload).
- `original_text: Text` — required, defaults to `""` (the raw reporter narrative before AI structuring).
- `status: ReportStatus` — required, default `draft`, enum `report_status` (draft → submitted → in_review → needs_followup → ready_for_review → approved → exported).
- `seriousness_flag: SeriousnessFlag | None` — enum `seriousness_flag`, set presumably by a triage agent.
- `triage_categories: JSONB` — required list, default `[]` — free-form categorization from the triage step.
- `completeness_score: Integer | None` — numeric completeness score.
- `completeness_band: CompletenessBand | None` — enum `completeness_band`, bucketed completeness.
- `duplicate_of_report_id: UUID | None` — **self-referential FK** to `reports.report_id`, set when a reviewer marks this report as a duplicate of another.
- `reported_by_user_id: UUID | None` — FK to `users.user_id`; nullable because unauthenticated reporters can submit.
- `follow_up_required: Boolean` — required, default `False`.
- `generated_narrative: Text | None` — the AI-generated narrative summary (from a narrative agent, presumably `narrative_agent.py`).
- `show_emergency_warning: Boolean` — required, default `False` — flag surfaced to the reporter mid-chat if the AI detects an emergency.
- `reviewer_notes: Text | None`.
- `created_at`, `updated_at: DateTime(timezone=True)` — server default `now()`, `updated_at` auto-updates.
- `submitted_at: DateTime(timezone=True) | None`.

Every other clinical/child table (`Patient`, `Product`, `Event`, `FollowUp`, `IntakeSession`, `ChatMessage`, `AuditLog`) carries a `report_id` FK pointing back to this table — `Report` is the hub of a one-to-many star schema, but because there are no ORM `relationship()`s, `report_service` must query each child table by `report_id` explicitly.

### backend/app/db/models/patient.py

Table `patients` — de-identified patient demographic details for a report. One row is expected per report (1:1 in practice, though the FK doesn't enforce uniqueness — `report_id` has no `unique=True`, so the schema would technically allow multiple `Patient` rows per report).

- `patient_id: UUID` — PK.
- `report_id: UUID` — FK to `reports.report_id`, required.
- `initials: String(10) | None` — de-identified patient initials, not full name (privacy-by-design).
- `age: Numeric | None`, `age_unit: AgeUnit | None` (years/months/days).
- `sex: Sex | None` (male/female/other/unknown).
- `weight_kg: Numeric | None`.
- `country: String(100) | None`, `state: String(100) | None`.
- `identifiable_patient_flag: Boolean` — required, default `False` — presumably flags if PII slipped into the report despite de-identification intent, for reviewer attention.
- `ai_confidence: Numeric | None` — confidence score from the extraction agent for this record.

### backend/app/db/models/product.py

Table `products` — a drug/product implicated in the report. Many-to-one with `Report` (a report can list multiple suspect/concomitant products).

- `product_id: UUID` — PK.
- `report_id: UUID` — FK to `reports.report_id`, required.
- `product_name: String(300)` — required.
- `dose`, `route`, `frequency: String(100) | None`.
- `start_date`, `stop_date: Date | None`.
- `lot_number: String(100) | None`.
- `indication: String(300) | None`.
- `suspect_flag: Boolean` — required, default `True` (defaults to treating a listed product as a suspect drug rather than concomitant).
- `ai_confidence: Numeric | None`.

Note: this is the only child model file that does **not** import any enum from `enums.py` (no `Enum` column) — it's the one child table without a constrained/categorical field.

### backend/app/db/models/event.py

Table `events` — the adverse event(s) themselves. Many-to-one with `Report`.

- `event_id: UUID` — PK.
- `report_id: UUID` — FK to `reports.report_id`, required.
- `event_term: String(300)` — required (the reported adverse event term, e.g. a MedDRA-style term).
- `event_description: Text` — required, defaults to `""`.
- `event_start_date`, `event_end_date: Date | None`.
- `outcome: Outcome | None` — enum `outcome` (recovered/recovering/not_recovered/recovered_with_sequelae/fatal/unknown).
- `hospitalized: Boolean | None`.
- `seriousness_criteria: JSONB` — required list, default `[]` (structured list of which regulatory seriousness criteria applied, e.g. hospitalization, death, disability).
- `ai_confidence: Numeric | None`.

### backend/app/db/models/followup.py

Table `followups` — tracks a reviewer's request for missing information and the reporter's response.

- `followup_id: UUID` — PK.
- `report_id: UUID` — FK to `reports.report_id`, required.
- `missing_field: String(100)` — required (which field the follow-up is chasing).
- `question_asked: Text` — required.
- `response_received: Text | None`.
- `status: FollowUpStatus` — required, default `pending`, enum `followup_status` (pending/answered/expired).
- `date_requested: DateTime(timezone=True)` — server default `now()`.
- `date_completed: DateTime(timezone=True) | None`.

Populated by `report_service.request_followup` (via the reviewer `/request-followup` endpoint) and updated by `report_service.respond_followup` (via the `/followups/{id}/respond` endpoint).

### backend/app/db/models/intake_session.py

Table `intake_sessions` — tracks one chat-intake conversation's state machine, one-to-one with a `Report` at creation time (a session is created alongside a report by `intake_service.create_session`).

- `session_id: UUID` — PK.
- `report_id: UUID` — FK to `reports.report_id`, required.
- `reporter_type: ReporterType` — required, enum `reporter_type`.
- `channel: SourceChannel` — required, enum `source_channel`.
- `status: SessionStatus` — required, default `active`, enum `session_status` (active/awaiting_user/completed/abandoned).
- `current_slot: String(50) | None` — which structured "slot" (e.g. product name, event date) the chat agent is currently trying to fill.
- `slots_filled: JSONB` — required dict, default `{}` — accumulated structured answers gathered during the chat.
- `consent_given_at: DateTime(timezone=True) | None`.
- `started_at`, `last_activity_at: DateTime(timezone=True)` — server default `now()`; `last_activity_at` also auto-updates (`onupdate=func.now()`).
- `completed_at: DateTime(timezone=True) | None`.

### backend/app/db/models/chat_message.py

Table `chat_messages` — every individual message in an intake chat, one-to-many with both `IntakeSession` and `Report`.

- `message_id: UUID` — PK.
- `session_id: UUID` — FK to `intake_sessions.session_id`, required.
- `report_id: UUID` — FK to `reports.report_id`, required (denormalized alongside `session_id` — since `IntakeSession` already has `report_id`, this is a redundant-but-convenient direct link, presumably to simplify querying all messages for a report without joining through sessions).
- `sender: ChatSender` — required, enum `chat_sender` (user/agent/system).
- `content: Text` — required.
- `message_type: ChatMessageType` — required, default `text`, enum `chat_message_type` (text/question/disclaimer/emergency_warning).
- `extracted_fields_delta: JSONB | None` — nullable, presumably records what structured fields the extraction agent pulled out of this specific message.
- `created_at: DateTime(timezone=True)` — server default `now()`.

### backend/app/db/models/audit_log.py

Table `audit_log` — described in its own docstring as an "immutable, insert-only audit trail. Never update or delete rows."

- `audit_id: UUID` — PK.
- `report_id: UUID | None` — FK to `reports.report_id`, nullable (so audit events not tied to a specific report are possible).
- `action: String(100)` — required (e.g. `"export"`, and presumably `"approve"`, `"patch"`, etc. set elsewhere in `report_service`).
- `actor: String(200)` — required — a free-text string, not an FK to `users`; in practice populated with `str(user.user_id)` or a literal role/string like `"reporter"`/`"reviewer"` (see `export.py` observation above about a hardcoded actor value).
- `before_value`, `after_value: JSONB | None` — nullable snapshots for diffing.
- `timestamp: DateTime(timezone=True)` — server default `now()`.

### backend/app/db/models/__init__.py

Re-exports all eight model classes (`User`, `IntakeSession`, `ChatMessage`, `Report`, `Patient`, `Product`, `Event`, `FollowUp`, `AuditLog`) via `__all__`. Its main structural purpose is to be imported (`from app.db import models`) purely for its side effect of registering every model class on `Base.metadata` — this is exactly what `db/migrations/env.py` does (`from app.db import models  # noqa: F401`) so that Alembic's autogenerate can see the full schema.

### backend/app/db/base.py

Defines the SQLAlchemy engine, session factory, and declarative base used everywhere else.

- `engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)` — reads the DB connection string from `app.config.settings`; `pool_pre_ping=True` guards against stale/dropped connections.
- `SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)` — the session factory used by `app/dependencies.py:get_db`.
- `class Base(DeclarativeBase): pass` — the shared declarative base every model subclasses.

### backend/app/db/__init__.py

Empty package marker.

## Migrations

### backend/app/db/migrations/env.py

The Alembic environment script that wires Alembic to this app's config and models rather than using a separate hardcoded connection string.

- Imports `app.config.settings`, `app.db.base.Base`, and `app.db.models` (the side-effecting import that registers all tables).
- Overrides `sqlalchemy.url` at runtime with `settings.DATABASE_URL` (`config.set_main_option(...)`) — meaning `alembic.ini`'s own `sqlalchemy.url` (which is left blank) is never actually used; the real connection string always comes from application settings/environment, so migrations run against whatever `DATABASE_URL` the app itself is configured with.
- `target_metadata = Base.metadata` enables `--autogenerate`.
- Standard offline (`run_migrations_offline`, emits SQL without a live DB connection, `literal_binds=True`) and online (`run_migrations_online`, uses `NullPool` so it doesn't hold a pooled connection open) modes, dispatched based on `context.is_offline_mode()`.

### backend/app/db/migrations/script.py.mako

The Mako template Alembic uses to scaffold new revision files (`alembic revision`). Standard boilerplate: docstring with `${message}`, `revision`/`down_revision`/`branch_labels`/`depends_on` placeholders, and empty `upgrade()`/`downgrade()` functions. Nothing app-specific here.

### backend/app/db/migrations/versions/f207ca926c33_initial_schema.py

The single existing migration (`down_revision = None`, i.e. this is the root of the migration chain) — auto-generated by Alembic and creates the entire initial schema described in the Database Models section above, in this table-creation order:

1. **`users`** — with a unique index `ix_users_email` on `email`.
2. **`reports`** — including its self-referential FK (`duplicate_of_report_id` → `reports.report_id`) and its FK to `users.user_id` (`reported_by_user_id`).
3. **`audit_log`** — FK to `reports.report_id` (nullable).
4. **`events`** — FK to `reports.report_id`.
5. **`followups`** — FK to `reports.report_id`.
6. **`intake_sessions`** — FK to `reports.report_id`.
7. **`patients`** — FK to `reports.report_id`.
8. **`products`** — FK to `reports.report_id`.
9. **`chat_messages`** — FK to both `reports.report_id` and `intake_sessions.session_id`.

Every enum column is created as a native Postgres `ENUM` type inline (e.g. `user_role`, `report_status`, `reporter_type`, `source_channel`, `consent_status`, `seriousness_flag`, `completeness_band`, `outcome`, `followup_status`, `session_status`, `chat_sender`, `chat_message_type`, `age_unit`, `sex`) — matching exactly the enum classes in `db/models/enums.py`. All JSONB columns (`triage_categories`, `before_value`/`after_value`, `seriousness_criteria`, `slots_filled`, `extracted_fields_delta`) use `postgresql.JSONB`. Timestamp columns with `server_default=sa.text('now()')` match the `func.now()` defaults in the models. `downgrade()` drops all nine tables in reverse dependency order (children before `reports`, `reports` before `users`, and the `ix_users_email` index dropped just before the `users` table itself).

No later migrations exist yet — this is the only revision in `versions/`, so the live schema, if up to date, equals exactly this file's `upgrade()`.

### backend/alembic.ini

The Alembic CLI configuration file (not a migration itself). Key settings:

- `script_location = app/db/migrations` — tells the `alembic` CLI where to find `env.py`, `script.py.mako`, and `versions/` (paths are relative to `backend/`, where `alembic.ini` lives).
- `sqlalchemy.url =` — deliberately left **blank**; as noted above, `env.py` overwrites this at runtime from `settings.DATABASE_URL`, so this file's own (empty) value is never used directly by the app's migration flow, only as a placeholder for tools that might read `alembic.ini` in isolation.
- `prepend_sys_path = .` — ensures `backend/` is on `sys.path` so `app.*` imports resolve when Alembic is invoked as a CLI.
- Logging config sections (`[loggers]`, `[handlers]`, `[formatters]`, etc.) set up standard root/sqlalchemy/alembic loggers at `WARN`/`WARN`/`INFO` levels respectively, writing to stderr with a simple `generic` format.

## Pydantic Schemas

### backend/app/schemas/auth.py

Auth request/response contracts, used by `api/v1/auth.py`.

- `SELF_REGISTERABLE_ROLES` — a module-level constant set `{UserRole.patient, UserRole.caregiver, UserRole.healthcare_professional}`. Defined here but **not referenced anywhere in `auth.py` (the route)** in this file set — it's presumably consulted inside `services/auth_service.register_user` to restrict which roles can self-register (i.e. blocking `reviewer`/`admin` self-signup), but that's outside the scope of the files reviewed; a future maintainer should confirm it's actually enforced somewhere, since it's easy to define a constant like this and forget to wire it in.
- `RegisterRequest` — `email: EmailStr`, `password: str` (`min_length=8`), `name: str`, `role: UserRole`, optional `organization`, `phone`. Used by `POST /auth/register`.
- `LoginRequest` — `email: EmailStr`, `password: str`. Used by `POST /auth/login`.
- `UserOut` — `user_id`, `email`, `name`, `role: UserRole`, `organization | None`, `consent_status: str`; `from_attributes=True` so it can be built straight from a `User` ORM instance. Used as the response model for `/auth/register`, `/auth/me`, and nested inside `TokenResponse`.
- `TokenResponse` — `access_token: str`, `token_type: str = "bearer"`, `user: UserOut`. Used as the response model for `/auth/login`.

### backend/app/schemas/intake.py

Chat-intake request/response contracts, used by `api/v1/intake.py`.

- `CreateSessionRequest` — `reporter_type: ReporterType`, `channel: SourceChannel = SourceChannel.chat`. Body for `POST /intake/sessions`.
- `CreateSessionResponse` — `session_id`, `report_id`, `requires_consent: bool = True`, `first_question: str | None = None`. Response for `POST /intake/sessions` (though as noted, `first_question` is always left `None` by that specific handler).
- `ConsentRequest` — `consent_given: bool`. Body for `POST /intake/sessions/{id}/consent`.
- `ChatMessageOut` — `message_id`, `sender: ChatSender`, `content`, `message_type: ChatMessageType`, `created_at`; `from_attributes=True`. Used inside `PostMessageResponse`, `SessionDetailResponse`, and reused from `schemas/report.py` inside `ReportDetail.messages`.
- `PostMessageRequest` — `content: str`. Body for `POST /intake/sessions/{id}/messages`.
- `PostMessageResponse` — `user_message: ChatMessageOut`, `agent_message: ChatMessageOut`, `session_status: SessionStatus`, `is_complete: bool`, `show_emergency_warning: bool = False`. Response for the same endpoint.
- `SessionDetailResponse` — full session state: `session_id`, `report_id`, `reporter_type`, `status`, `current_slot`, `consent_given_at`, `messages: list[ChatMessageOut]`. Response for `GET /intake/sessions/{id}`.
- `CompleteSessionResponse` — `report_id`, `status: str`. Defined but **not referenced by any endpoint** in `intake.py` (no route uses it as a `response_model` or return type) — likely either vestigial or intended for a "complete session" endpoint that doesn't currently exist / was removed.
- `ManualIntakeRequest` — `reporter_type`, optional `pasted_note`, optional `structured_fields: dict | None`. Body for `POST /intake/manual`. As noted in the routes section, `structured_fields` is accepted here but ignored by the handler.
- `ManualIntakeResponse` — `report_id`, `status: str`. Response for `POST /intake/manual`.

### backend/app/schemas/report.py

The reviewer-facing report schemas — the largest schema file, used by `api/v1/reports.py`, `api/v1/reviewer.py`, and `api/v1/export.py` (indirectly, via `report_service`).

- `PatientOut` — mirrors the `Patient` model's clinical fields (no `patient_id`/`report_id` exposed): `initials`, `age`, `age_unit`, `sex`, `weight_kg`, `country`, `state`, `identifiable_patient_flag`, `ai_confidence`. `from_attributes=True`.
- `ProductOut` — mirrors `Product` including `product_id`: `product_name`, `dose`, `route`, `frequency`, `start_date`, `stop_date`, `lot_number`, `indication`, `suspect_flag`, `ai_confidence`. `from_attributes=True`.
- `ProductUpdate` — a partial-update shape (`product_name`, `dose`, `route`, `frequency`, `indication`, `suspect_flag`, all optional) — defined but **not directly referenced by any route** in this file set (`ReportPatchRequest.products` is typed as `list[dict] | None`, not `list[ProductUpdate] | None`), so this schema appears to be unused/aspirational at the API layer, though `report_service.patch_report` might use it internally.
- `EventOut` — mirrors `Event`: `event_id`, `event_term`, `event_description`, `event_start_date`, `event_end_date`, `outcome`, `hospitalized`, `seriousness_criteria: list[str]`, `ai_confidence`. `from_attributes=True`.
- `FollowUpOut` — mirrors `FollowUp`: `followup_id`, `missing_field`, `question_asked`, `response_received`, `status: str` (note: typed as plain `str`, not `FollowUpStatus`, unlike most other enum fields in this file which keep the enum type), `date_requested`, `date_completed`. `from_attributes=True`. Response model for `/followups/{id}/respond` and `/reports/{id}/request-followup`.
- `ReportListItem` — the summary shape for queue listings: `report_id`, `reporter_type`, `status`, `seriousness_flag: str | None` (also plain `str`, not the enum, inconsistent with `status`/`reporter_type` in the same class which do keep their enum types), `triage_categories: list[str]`, `completeness_score`, `completeness_band`, `created_at`. `from_attributes=True`. Response model (as list) for `GET /reports` and used inside `GET /reviewer/queues`.
- `ReportDetail` — the full report shape: all `Report` scalar columns (`report_id` through `submitted_at`) plus nested `patient: PatientOut | None`, `products: list[ProductOut]`, `events: list[EventOut]`, `followups: list[FollowUpOut]`, `messages: list[ChatMessageOut]` (imported from `schemas/intake.py`). `from_attributes=True`. Response model for `GET /reports/{id}`, `PATCH /reports/{id}`, `POST /reports/{id}/approve`, `POST /reports/{id}/mark-duplicate`.
- `ReportPatchRequest` — the reviewer edit payload: `patient: dict | None`, `products: list[dict] | None`, `events: list[dict] | None`, `reviewer_notes: str | None`. Notably these are **untyped dicts**, not nested Pydantic models (unlike the `*Out` classes) — so field-level validation of a reviewer's edits to patient/product/event data is not enforced by FastAPI/Pydantic at all; it must happen (or not) inside `report_service.patch_report`. This is the main type-safety gap in the schema layer.

### backend/app/schemas/reviewer.py

Reviewer-action request bodies, used by `api/v1/reviewer.py` and `api/v1/followups.py`.

- `ApproveRequest` — `reviewer_notes: str | None = None`. Body for `POST /reports/{id}/approve`.
- `RequestFollowupRequest` — `missing_field: str`, `question_text: str`. Body for `POST /reports/{id}/request-followup`.
- `MarkDuplicateRequest` — `duplicate_of_report_id: UUID`. Body for `POST /reports/{id}/mark-duplicate`.
- `RespondFollowupRequest` — `response_text: str`. Body for `POST /followups/{id}/respond` (in `followups.py`, a different router file, but the schema lives in `reviewer.py` since a reporter's follow-up response is conceptually the counterpart to a reviewer's follow-up request).

### backend/app/schemas/__init__.py

Empty package marker (file exists but has no content) — makes `app.schemas` importable as a package; individual schema modules are imported directly by routes (e.g. `from app.schemas.auth import ...`) rather than being re-exported from here.

## Cross-Cutting Observations for Maintainers

- **No ORM relationships anywhere.** Every FK is a bare column; all joins across `Report`/`Patient`/`Product`/`Event`/`FollowUp`/`ChatMessage`/`IntakeSession` are done by hand in the service layer. This is a deliberate-looking but fragile pattern — adding a new child table or query path means writing another manual query rather than traversing `report.patient` etc.
- **Repeated column-flattening pattern.** `reports.py` (`get_report`, `patch_report`) and `reviewer.py` (`approve`, `mark_duplicate`) all repeat the exact same `ReportDetail(**{c.name: getattr(report, c.name) for c in report.__table__.columns}, patient=..., products=..., events=..., followups=..., messages=...)` block four times. A shared `build_report_detail(bundle)` helper (likely belongs in `report_service`) would reduce duplication and the risk of the four copies drifting apart.
- **Reports resource split across two router files.** `GET /reports`, `GET /reports/{id}`, `PATCH /reports/{id}`, `POST /reports/{id}/reprocess` live in `reports.py`; `POST /reports/{id}/approve`, `POST /reports/{id}/request-followup`, `POST /reports/{id}/mark-duplicate` live in `reviewer.py`; `GET /reports/{id}/export` lives in `export.py`. All three files independently declare their own local `REVIEWER_ROLES = (UserRole.reviewer, UserRole.admin)` tuple rather than sharing one constant.
- **`export.py`'s audit log hardcodes `actor="reviewer"`** instead of the authenticated user's id, unlike every other reviewer action which records `actor=str(user.user_id)`.
- **`ManualIntakeRequest.structured_fields` is accepted but discarded** by the `/intake/manual` handler.
- **`intake.py`'s `POST /intake/sessions/{id}/messages` and `GET /intake/sessions/{id}` have no auth dependency at all** (not even the optional one used elsewhere in the file) — session access is effectively gated only by knowledge of the `session_id` UUID.
- **`ReportPatchRequest`'s nested fields (`patient`, `products`, `events`) are untyped `dict`/`list[dict]`**, unlike the strongly-typed `*Out` response schemas — so reviewer edits bypass Pydantic field validation; `ProductUpdate` exists but isn't wired up to enforce shape on the `products` field.
- **`FollowUpOut.status` and `ReportListItem.seriousness_flag` are typed `str`** rather than their corresponding enums (`FollowUpStatus`, `SeriousnessFlag`), inconsistent with sibling fields in the same classes that do use the enum type — functionally harmless (str-backed enums serialize identically) but inconsistent for anyone generating a typed client from the OpenAPI schema.
- **`CompleteSessionResponse` (in `schemas/intake.py`) appears unused** by any current endpoint.
- **Single Alembic migration only.** The entire schema lives in one autogenerated `initial schema` revision; there is no evolution history yet, so any future schema change will be the first real test of the upgrade/downgrade path.
- **`alembic.ini`'s `sqlalchemy.url` is intentionally blank** and overridden by `env.py` from `settings.DATABASE_URL` — running raw `alembic` commands without the app's environment configured correctly would fail or silently target the wrong database if `DATABASE_URL` isn't set.
