# Backend Agents & Workers Subsystem

This document explains, file by file, the `backend/app/agents/` and `backend/app/workers/` subsystems of SafeSignal AI. Together these directories implement the "AI pipeline" that turns a reporter's free-text description of a suspected adverse drug reaction into a structured, triaged, reviewer-ready pharmacovigilance (PV) case.

The four directories divide responsibility cleanly:

- **`agents/`** — one Python module per pipeline stage (`empathy_agent`, `extraction_agent`, `validity_agent`, `triage_agent`, `followup_agent`, `narrative_agent`). Each module is a thin wrapper: it picks a system prompt, picks a tool schema (if any), and calls a shared LLM client helper. `agents/client.py` is the one place that actually talks to the model provider.
- **`agents/prompts/`** — one module per agent holding that agent's system prompt as a single string constant. Pure data, no logic.
- **`agents/tools/`** — one module per structured-output agent holding a JSON-schema "tool" definition (name, description, `strict` flag, `input_schema`). These are the provider-agnostic schemas that `client.py` forces the model to call, which is what guarantees the agent gets back well-formed JSON instead of free text it would otherwise have to parse.
- **`workers/`** — Celery wiring. `celery_app.py` configures the Celery application and broker; `chains.py` composes the individual pipeline tasks into one ordered chain; `pipeline_tasks.py` defines the actual `@celery_app.task` functions, each of which loads a `Report` from Postgres, calls into one `agents/*.run()` function, writes the result back to the database, and appends an `AuditLog` row.

**Important finding — the LLM provider is currently OpenAI, not Anthropic/Claude.** The task that produced this document assumed a "Claude-powered" pipeline, and the most recent *commit* (`f6b3daf`) does show an Anthropic-based implementation (`import anthropic`, `anthropic.Anthropic(...)`, model `"claude-sonnet-5"`, Claude-style prompt caching via `cached_system()`, and `output_config={"effort": ...}`). However, every file this document covers is currently **modified but uncommitted**, and the working-tree version of `agents/client.py`, `config.py`, `.env.example`, `requirements.txt`, and `workers/pipeline_tasks.py` has been rewritten to call **OpenAI's Chat Completions API** instead (`from openai import OpenAI`, `OPENAI_API_KEY`/`OPENAI_MODEL` settings defaulting to `gpt-4o`, OpenAI-shaped `tool_choice`/`tools`, and `openai.RateLimitError` etc. for retry classification). So the repository is mid-migration in the **Anthropic → OpenAI** direction (the opposite of what "Claude-powered" would suggest), and the code documented below is the OpenAI version currently on disk. Prompts, tool schemas, Celery wiring, and the six agent `run()` signatures are unaffected by this migration — only `client.py`'s internals, `config.py`'s settings names, and the exception types imported in `pipeline_tasks.py` changed.

---

## backend/app/agents/client.py

**Purpose:** the single module that talks to the LLM provider. Every agent goes through one of its two exported functions instead of constructing its own API client.

- **`MODEL`** — module-level constant, `settings.OPENAI_MODEL` (default `"gpt-4o"`, see `config.py`). Used by both call helpers below.

- **`get_client() -> OpenAI`** — `@lru_cache(maxsize=1)`, i.e. a memoized singleton with no arguments. Constructs `OpenAI(api_key=settings.OPENAI_API_KEY, max_retries=2)` on first call and returns the same instance afterward. The docstring explains the reason for laziness: the OpenAI SDK validates the API key eagerly at construction time, so building the client at import time would crash the whole app (FastAPI process *and* every Celery worker process) if `OPENAI_API_KEY` is unset — deferring construction means only the first actual LLM call fails, not app/worker startup.

- **`_to_openai_tool(tool: dict) -> dict`** — converts the repo's provider-agnostic tool schema (a flat dict with `name`, `description`, `strict`, `input_schema` — see `agents/tools/*.py`) into OpenAI's nested function-calling shape: `{"type": "function", "function": {"name", "description", "parameters": input_schema, "strict"}}`. This is the seam that keeps the six tool-definition files provider-agnostic even though only OpenAI is wired up today.

- **`call_structured_tool(*, system_prompt, user_content, tool, temperature=0.2, max_tokens=4096) -> dict`** — the workhorse used by four of the six agents. Builds a two-message conversation (`system`, `user`) and calls `chat.completions.create()` with `tools=[_to_openai_tool(tool)]` and `tool_choice` **pinned to the specific function name** — `{"type": "function", "function": {"name": tool["name"]}}` — never `"auto"`. The docstring is explicit about why: forcing the exact tool name guarantees the response contains `tool_calls` instead of a free-text reply, and because every tool schema sets `strict: True` with `additionalProperties: False`, the arguments are guaranteed to validate against the schema. It then reads `response.choices[0].message.tool_calls[0].function.arguments` and `json.loads()`s it. If `message.tool_calls` is falsy, it raises `RuntimeError(f"Expected a tool call for {tool['name']}, got: {message.content}")` — a defensive check for a state the forced `tool_choice` should make unreachable, but the code doesn't assume that.

- **`call_text(*, system_prompt, user_content, temperature=0.4, max_tokens=2048) -> str`** — the free-text counterpart, used only by `narrative_agent`. Same two-message shape, no `tools`/`tool_choice`, returns `(response.choices[0].message.content or "").strip()`.

**Fits into the pipeline as:** the only file that imports the OpenAI SDK directly (aside from `pipeline_tasks.py`, which imports the bare `openai` package just for its exception classes — see below). `extraction_agent`, `followup_agent`, `triage_agent`, and `validity_agent` all call `call_structured_tool`; `narrative_agent` calls `call_text`; `empathy_agent` bypasses both helpers and calls `get_client()` directly (see next section) because it needs to inject a running chat transcript rather than a single `user_content` string.

**Observations:**
- No retry/backoff logic lives here beyond the SDK's own `max_retries=2`; task-level retries are handled separately in `workers/pipeline_tasks.py` via Celery's `autoretry_for`.
- Temperatures are not centralized — each agent module picks its own value when calling into `client.py` (0.1 for extraction/validity/triage, 0.3 for follow-up, 0.4 for narrative, 0.6 for empathy), so there's no single "creativity" knob for the whole pipeline.
- `get_client()`'s `lru_cache` has no arguments, so if `settings.OPENAI_API_KEY` changes at runtime (e.g. a test monkey-patches `settings`), the cached client will not pick up the new key unless the cache is explicitly cleared.
- No streaming is used anywhere in this file — every call is a blocking, full-response request. `empathy_agent`, which drives the live reporter-facing chat, would be the most natural candidate for streaming but currently returns the whole message at once.
- As noted in the intro, the version on disk lost the Claude-specific `cached_system()` prompt-caching helper and `output_config={"effort": ...}` parameter that existed in the last commit; there is no equivalent explicit caching mechanism wired up for the OpenAI path.

---

## backend/app/agents/empathy_agent.py

**Purpose:** drives the reporter-facing intake chat — phrases the next question to ask and does a lightweight keyword check for medical-emergency language. This is the one agent module **not** invoked by the Celery pipeline; it's meant to be called synchronously from a chat/intake API endpoint (not among the files reviewed here) while the reporter is actively typing, before a `Report` is finalized and handed to the async pipeline.

- **`EMERGENCY_KEYWORDS`** — a hardcoded list of lowercase phrases: `"can't breathe"`, `"cannot breathe"`, `"difficulty breathing"`, `"trouble breathing"`, `"chest pain"`, `"fainted"`, `"fainting"`, `"passed out"`, `"unconscious"`, `"severe allergic"`, `"throat closing"`, `"anaphylaxis"`, `"suicidal"`.

- **`detect_emergency_language(text: str) -> bool`** — lowercases `text` and checks whether any keyword is a substring (`keyword in lowered`). Pure string matching, no LLM call. Not invoked anywhere else within this file — presumably consumed by the (out-of-scope) chat endpoint to short-circuit and surface an emergency warning immediately, independent of / in addition to the LLM-driven conversation.

- **`generate_next_message(*, transcript: list[dict], next_slot_name: str, next_slot_description: str, user_just_said: str) -> str`** — the actual chat-turn generator. Builds an `instruction` string that embeds what the reporter just said and which single "slot" of information to ask about next (the docstring notes a deterministic slot state machine elsewhere has already decided *which* slot comes next; this function only decides *how to phrase* the question). Assembles `messages = [system, *transcript, instruction-as-user]` and calls `get_client().chat.completions.create(model=MODEL, max_tokens=512, temperature=0.6, messages=messages)` directly — bypassing both `call_structured_tool` and `call_text` in `client.py`, since neither helper supports splicing an arbitrary prior transcript into the message list. Returns the stripped response text.

**Fits into the pipeline as:** the conversational front door. `transcript` is presumably persisted chat history fed back in by the caller each turn (the API is stateless per the usual chat-completion pattern). Once intake is judged complete, the resulting `Report.original_text` becomes the input to `extraction_agent`, kicking off the Celery chain in `workers/chains.py`.

**Observations:**
- `EMERGENCY_KEYWORDS` is a blunt substring match with no synonym handling or negation awareness (e.g., it would match "fainted" inside "hasn't fainted"); it's a fast pre-filter, not a substitute for the LLM's own emergency-language handling described in the system prompt (see `prompts/empathy_intake.py`) or the triage agent's `show_emergency_warning` flag.
- Highest temperature (0.6) of all six agents — makes sense for natural-sounding conversational phrasing, but it's the one place in the pipeline where output isn't schema-constrained, so wording (not just tone) can vary run to run.
- The call is fully synchronous/blocking — the reporter waits for the entire response before seeing anything.

---

## backend/app/agents/extraction_agent.py

**Purpose:** the first LLM stage of the async pipeline — turns free-text narrative into structured PV fields.

- **`run(narrative_text: str) -> dict`** — the entire module. Calls `call_structured_tool(system_prompt=ENTITY_EXTRACTION_SYSTEM_PROMPT, user_content=narrative_text, tool=EXTRACT_PV_FIELDS_TOOL, temperature=0.1, max_tokens=4096)`. Lowest temperature among the structured agents (tied with validity/triage) since extraction should be as literal/deterministic as possible, and the largest `max_tokens` budget of any agent (the schema is the biggest: nested `patient` object plus `products[]` and `events[]` arrays).

**Fits into the pipeline as:** called by `extract_task` in `workers/pipeline_tasks.py`, the first node in the Celery chain built by `workers/chains.py`. Its return dict is used to upsert `Patient`, replace all `Product` rows, and replace all `Event` rows for the report (see `pipeline_tasks.py` below).

**Observations:** none specific to this file beyond what's covered under `client.py` and the tool/prompt files — it is a pure pass-through with no branching logic of its own.

---

## backend/app/agents/followup_agent.py

**Purpose:** given a list of missing PV fields, produce at most two gentle follow-up questions to send back to the reporter.

- **`run(missing_fields: list[str]) -> dict`** — builds `user_content = f"Missing fields, in priority order: {missing_fields}"` (note: this interpolates the Python list directly into an f-string, producing Python-repr syntax like `['field_a', 'field_b']`, not JSON — it's readable prose input for the model, not machine-parsed data). Calls `call_structured_tool` with `FOLLOWUP_QUESTION_SYSTEM_PROMPT`, `GENERATE_FOLLOWUP_QUESTIONS_TOOL`, `temperature=0.3`, `max_tokens=1024`.

**Fits into the pipeline as:** called inline from `score_completeness_task` in `workers/pipeline_tasks.py` — it is **not** its own node in the Celery chain (`workers/chains.py` never references it directly). It only runs when the completeness band indicates the case is missing information *and* there is a non-empty `missing` list.

**Observations:** because it's invoked inline inside `score_completeness_task` rather than as a dedicated Celery task, it does not get its own `autoretry_for` policy — see the `score_completeness_task` note under `pipeline_tasks.py` below for why that's a fragility worth flagging.

---

## backend/app/agents/narrative_agent.py

**Purpose:** the only free-text (non-tool-forced) pipeline agent — writes the final professional PV case-narrative paragraph read by a human reviewer.

- **`run(narrative_text: str, extracted_fields: dict) -> str`** — builds a `user_content` string embedding both the original reporter narrative and the extracted structured fields (rendered via plain `f"{extracted_fields}"`, i.e. Python dict repr, not `json.dumps`), then calls `call_text(system_prompt=NARRATIVE_GENERATION_SYSTEM_PROMPT, user_content=..., temperature=0.4, max_tokens=1024)`.

**Fits into the pipeline as:** the last LLM step, invoked by `generate_narrative_task`, the fifth node in the Celery chain. Its output is stored verbatim as `report.generated_narrative`.

**Observations:** passing `extracted_fields` via Python `repr`/`str()` formatting instead of `json.dumps(extracted_fields)` is a minor inconsistency worth a maintainer's attention — it works because the model can read Python-dict-shaped text nearly as well as JSON, but it's non-standard and would break if any extracted value contained characters that render differently between Python repr and JSON (e.g. embedded quotes).

---

## backend/app/agents/triage_agent.py

**Purpose:** classifies a case's seriousness and category for routing to a human PV reviewer.

- **`run(narrative_text: str, extracted_fields: dict) -> dict`** — same `user_content` pattern as `narrative_agent` (original narrative + `extracted_fields` interpolated via `f"..."`, i.e. Python repr, not JSON). Calls `call_structured_tool` with `SERIOUSNESS_TRIAGE_SYSTEM_PROMPT`, `TRIAGE_REPORT_TOOL`, `temperature=0.1`, `max_tokens=1536`.

**Fits into the pipeline as:** called by `triage_task`, the fourth Celery chain node. Its result populates `report.triage_categories`, `report.seriousness_flag`, and `report.show_emergency_warning`, and (see `pipeline_tasks.py` below) the same `seriousness_criteria_hit` list is stamped onto **every** `Event` row belonging to the report — the classification is report-level, not per-event.

**Observations:** same `extracted_fields` repr-vs-JSON inconsistency as `narrative_agent`.

---

## backend/app/agents/validity_agent.py

**Purpose:** determines whether a case has the four minimum elements of a valid individual case safety report (identifiable patient, identifiable reporter, suspect product, adverse event).

- **`run(narrative_text: str, extracted_fields: dict) -> dict`** — same pattern again (narrative + repr'd `extracted_fields`). Calls `call_structured_tool` with `CASE_VALIDITY_SYSTEM_PROMPT`, `CHECK_CASE_VALIDITY_TOOL`, `temperature=0.1`, `max_tokens=1024`.

**Fits into the pipeline as:** called by `validate_task`, the second Celery chain node, immediately after extraction. If the returned `is_minimum_viable_case` is falsy, `validate_task` sets `report.status = ReportStatus.needs_followup` — and that status then survives the rest of the chain untouched, because `persist_and_audit_task` (the final node) only re-derives status when it is *not already* `needs_followup` (see below).

**Observations:** `extract_task` (upstream) independently computes its own `identifiable_patient_flag = bool(initials or age)` heuristic on the `Patient` row — a second, simpler, non-LLM judgment of "is the patient identifiable" that can disagree with this agent's own (LLM-judged, and more holistic — it also considers the reporter relationship as a proxy) determination. Worth a maintainer's attention that there are two independent sources of truth for a similar question.

---

## backend/app/agents/__init__.py

**Purpose:** empty file; marks `agents/` as a regular Python package. No re-exports — every consumer imports directly from the submodule (e.g. `from app.agents import extraction_agent`), and `workers/pipeline_tasks.py` does exactly that: `from app.agents import extraction_agent, followup_agent, narrative_agent, triage_agent, validity_agent`.

---

## backend/app/agents/prompts/case_validity.py

**Purpose:** system prompt for `validity_agent`.

`CASE_VALIDITY_SYSTEM_PROMPT` instructs the model to check for the four minimum ICSR (individual case safety report) elements — identifiable patient, identifiable reporter, suspect product, adverse event — using the `check_case_validity` tool, and explicitly tells it to **be lenient**: partial information like "my mother" or "a new diabetes medicine" is sufficient to count as present. This leniency instruction is a deliberate product decision to avoid over-rejecting sparse-but-usable reports.

---

## backend/app/agents/prompts/empathy_intake.py

**Purpose:** system prompt for `empathy_agent`.

`EMPATHY_INTAKE_SYSTEM_PROMPT` sets the conversational persona and hard rules for the reporter-facing chat: ask about exactly one thing per message, no medical jargon ("medicine" not "product", "reaction" not "adverse event"), reassure the reporter they don't need to prove causality, keep messages to 1–3 sentences, and — notably — **if the user's message describes a medical emergency, the model's first sentence must gently urge them to call emergency services**, before anything else. This is the LLM-side counterpart to the `EMERGENCY_KEYWORDS` substring check in `empathy_agent.py` — two independent layers (a fast heuristic pre-filter and an instructed model behavior) both aimed at surfacing emergencies quickly. Also instructs the model never to diagnose or give medical advice, and never to acknowledge that it's following a script.

---

## backend/app/agents/prompts/entity_extraction.py

**Purpose:** system prompt for `extraction_agent`.

`ENTITY_EXTRACTION_SYSTEM_PROMPT` constrains extraction to only what's explicitly stated or unambiguously implied ("never infer or fabricate"), instructs `null` over guessing for absent fields, specifies ISO 8601 date normalization with relative-time descriptions (e.g. "last week") routed to free-text instead of null-date-with-guess, and defines the confidence-score semantics (1.0 for explicit statements, lower for paraphrased/inferred values) that populate each extracted field's `confidence` key in `EXTRACT_PV_FIELDS_TOOL`.

---

## backend/app/agents/prompts/followup_question.py

**Purpose:** system prompt for `followup_agent`.

`FOLLOWUP_QUESTION_SYSTEM_PROMPT` caps output at 1–2 questions ("completion rates drop sharply with more questions"), tells the model to prioritize case-critical fields (e.g. what medicine, when the reaction started) over administrative detail (e.g. lot number), and gives an explicit good/bad phrasing example contrasting a caring, plain-language question against a clinical/form-style one. Also instructs an empty `questions` array when nothing is missing.

---

## backend/app/agents/prompts/narrative_generation.py

**Purpose:** system prompt for `narrative_agent`.

`NARRATIVE_GENERATION_SYSTEM_PROMPT` specifies standard PV case-narrative style: third person, past tense, an example sentence pattern ("A 68-year-old female patient reportedly experienced..."), explicit inclusion of the reporter's relationship to the patient and outcome status, and an instruction to state missing information plainly rather than silently omitting it (e.g. "Concomitant medication information is pending."). Constrains output to one paragraph, 3–6 sentences, no headers/bullets/disclaimers/causality claims. Notably clarifies the audience is a trained PV reviewer, not the reporter — a different tone target than the empathy-agent prompt.

---

## backend/app/agents/prompts/seriousness_triage.py

**Purpose:** system prompt for `triage_agent`.

`SERIOUSNESS_TRIAGE_SYSTEM_PROMPT` explicitly frames the output as a **safety triage classification for routing to a human reviewer**, not a medical diagnosis and not a causality determination — an important liability/scope boundary repeated in similar form across the triage-related prompt and tool description. Lists the seriousness signals to check (death, hospitalization, life-threatening, disability, birth defect, other medically important condition) plus additional flags (ER visit, severe allergic reaction, overdose/misuse, pregnancy/lactation exposure, medication error). Handles duplicate/follow-up detection with a caveat: the model has no access to other cases, so it should only flag `duplicate_report`/`followup_report` when the narrative *itself* says so (e.g. "I'm reporting this again") — real cross-case duplicate detection is handled separately by `duplicate_service` in `persist_and_audit_task`. Also defines `show_emergency_warning` semantics, independent of the `seriousness_flag` classification.

---

## backend/app/agents/prompts/__init__.py

**Purpose:** empty file; marks `prompts/` as a package. Like `agents/__init__.py`, there is no re-export convenience module — every prompt constant is imported from its own submodule (e.g. `from app.agents.prompts.empathy_intake import EMPATHY_INTAKE_SYSTEM_PROMPT`).

---

## backend/app/agents/tools/extraction_tool.py

**Purpose:** the JSON-schema tool definition that forces `extraction_agent`'s structured output.

`EXTRACT_PV_FIELDS_TOOL` — `name: "extract_pv_fields"`, `strict: True`, `additionalProperties: False` throughout. Schema shape:
- `reporter_relationship`: enum of `self | parent | caregiver | spouse | healthcare_professional | other`.
- `patient`: object with `initials`, `age`, `age_unit` (enum `years|months|days|null`), `sex` (enum `male|female|other|unknown|null`), and a `confidence` float — all required (nullable types are expressed as `["string","null"]`-style unions rather than omitting from `required`, so the model must always emit the key, just possibly `null`).
- `products`: array of objects (`product_name`, `dose`, `route`, `frequency`, `start_date`, `stop_date`, `indication`, `suspect_flag` boolean, `confidence`) — `suspect_flag` distinguishes the suspect product from concomitant medications within the same array (there's no separate "concomitant products" array; that distinction lives in this flag).
- `events`: array of objects (`event_term`, `event_description`, `event_start_date`, `outcome` enum of standard PV outcome terms including `fatal`, `hospitalized` boolean, `confidence`).
- `concomitant_medications`: flat array of strings (separate from `products[]` — a simpler, unstructured list of other medicines mentioned, alongside the structured `products[]` array which can *also* contain non-suspect products via `suspect_flag: false`; this is a mild duplication/overlap in the schema worth noting).
- `medicine_stopped`, `improved_after_stopping`: nullable booleans — dechallenge signal fields.

Every nested object requires all its declared keys (nullable via type unions, not via omission from `required`) — this is what OpenAI's `strict: true` function-calling mode requires to guarantee schema-valid output.

---

## backend/app/agents/tools/followup_tool.py

**Purpose:** the JSON-schema tool definition for `followup_agent`.

`GENERATE_FOLLOWUP_QUESTIONS_TOOL` — `name: "generate_followup_questions"`, `strict: True`. Top-level `questions` array with `minItems: 0, maxItems: 2` (schema-level enforcement of the "never ask more than 2 things" rule from the prompt — a case where the prompt instruction and the schema constraint reinforce each other rather than relying on the model alone). Each question item is `{missing_field, question_text}`, both required, `additionalProperties: False`.

---

## backend/app/agents/tools/triage_tool.py

**Purpose:** the JSON-schema tool definition for `triage_agent`.

`TRIAGE_REPORT_TOOL` — `name: "triage_report"`. Fields:
- `triage_categories`: array of an enum with 10 values (`serious`, `non_serious`, `urgent_medical_concern`, `product_quality_complaint`, `medication_error`, `pregnancy_lactation_exposure`, `overdose_misuse`, `lack_of_efficacy`, `duplicate_report`, `followup_report`) — explicitly documented as multi-valued ("a report can carry multiple").
- `seriousness_flag`: single enum of `non_serious | serious | urgent` (distinct from `triage_categories`, which also has a `serious`/`non_serious` value — i.e. seriousness is represented twice, once as a dedicated flag and once potentially inside the categories array; the two are not schema-linked so they could theoretically disagree).
- `seriousness_criteria_hit`: array of an enum of the six regulatory seriousness criteria (`death`, `hospitalization`, `life_threatening`, `disability`, `birth_defect`, `other_medically_important`).
- `show_emergency_warning`: boolean, independent of the seriousness classification.
- `reasoning`: free-text string, one or two sentences.

All fields required, `additionalProperties: False`.

---

## backend/app/agents/tools/validity_tool.py

**Purpose:** the JSON-schema tool definition for `validity_agent`.

`CHECK_CASE_VALIDITY_TOOL` — `name: "check_case_validity"`. Four boolean flags (`identifiable_patient`, `identifiable_reporter`, `suspect_product_present`, `adverse_event_present`) plus a summary boolean `is_minimum_viable_case` and a `reasoning` string. Notably, `is_minimum_viable_case` is **not derived programmatically from the four booleans** anywhere in the code — the model is trusted to compute it itself and the schema just requires all five fields to be present; there's no code-level assertion that `is_minimum_viable_case == all(four flags)`, so a model response that contradicts itself (e.g. all four flags true but `is_minimum_viable_case: false`) would be accepted as-is by `validate_task`.

---

## backend/app/agents/tools/__init__.py

**Purpose:** empty file; marks `tools/` as a package. Same no-re-export pattern as `prompts/__init__.py` and `agents/__init__.py`.

---

## backend/app/workers/celery_app.py

**Purpose:** constructs and configures the single Celery application instance used by the whole pipeline.

- `celery_app = Celery("safesignal", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["app.workers.pipeline_tasks"])` — both the message broker and the result backend are the same Redis instance. `include` registers only `pipeline_tasks` (the module that actually defines `@celery_app.task` functions); `chains.py` doesn't need to be listed here because it doesn't define tasks, only composes already-registered ones.
- `celery_app.conf.update(...)`:
  - `task_serializer="json"`, `accept_content=["json"]`, `result_serializer="json"` — restricts payloads to JSON-safe values. This is compatible with the pipeline because every task's argument/return value is just a `report_id` string, and every agent's `run()` return value is a plain dict of JSON-serializable types.
  - `timezone="UTC"`, `enable_utc=True`.
  - `task_track_started=True` — enables the `STARTED` task state (useful for observing pipeline progress mid-flight, e.g. from an admin dashboard, though no such consumer is included in the reviewed files).
  - `broker_connection_retry_on_startup=True` — prevents the worker process from crashing if Redis isn't reachable yet at boot (a common race in `docker-compose` environments where Redis and the worker start concurrently).

**Fits into the pipeline as:** imported by every `pipeline_tasks.py` task (`@celery_app.task` decorator) and implicitly required for `chains.py`'s `chain(...)` objects to be dispatchable.

---

## backend/app/workers/chains.py

**Purpose:** composes the six pipeline task functions into one ordered Celery `chain`.

- **`build_intake_pipeline(report_id: str)`** — returns (but does not execute — the caller is expected to call `.apply_async()` or similar, which is not present in the reviewed files) a Celery `chain`:
  ```
  extract_task.s(report_id) | validate_task.s() | score_completeness_task.s()
    | triage_task.s() | generate_narrative_task.s() | persist_and_audit_task.s()
  ```
  The docstring spells out Celery chain semantics explicitly: each task's return value becomes the *first positional argument* of the next task. Since every task in this chain both accepts and returns `report_id` (a plain string), the chain is really just threading an identifier through six sequential stages — it does **not** pass rich agent output from one task to the next. Each task independently re-reads whatever state it needs from Postgres (see `_snapshot_fields` in `pipeline_tasks.py`), meaning the database, not the Celery chain's data flow, is the actual medium of communication between pipeline stages.

**Fits into the pipeline as:** the orchestration entry point — presumably called by a (not-reviewed) API route right after a report's intake chat concludes, to hand the finalized `Report` off to the async agent pipeline.

**Observations:** `followup_agent` is conspicuously absent from this chain — it's invoked inline from inside `score_completeness_task` rather than being its own chain node (see below), so it has no independent retry policy and its failure mode is coupled to `score_completeness_task`'s.

---

## backend/app/workers/pipeline_tasks.py

**Purpose:** defines the six Celery tasks that make up the async pipeline, each wrapping one pipeline stage: load the `Report`, call an agent, persist the result, write an `AuditLog`.

### Module-level setup

- Imports the bare `openai` package (not just via `agents/client.py`) purely to build `RETRYABLE_LLM_ERRORS = (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError)` — a tuple of exception classes considered transient/worth-retrying. This is a direct artifact of the Anthropic → OpenAI migration described in the intro; it would need to change again if the provider changes back.
- **`_parse_date(value: str | None) -> date | None`** — tries `date.fromisoformat(value)`, catches `ValueError` and silently returns `None` on a malformed string (no logging). If `extraction_agent` ever returns a date that isn't valid ISO 8601 despite the prompt's instruction, the date is dropped with no trace rather than surfaced as an error.

### Task-by-task

- **`extract_task(self, report_id) -> str`** — `@celery_app.task(bind=True, autoretry_for=RETRYABLE_LLM_ERRORS, retry_backoff=True, max_retries=3)`. Loads the `Report`, calls `extraction_agent.run(report.original_text)`, then:
  - **Patient**: fetches the existing `Patient` row for the report (or creates one — single row per report, "MVP" upsert), overwrites its columns from the returned `patient` dict, casts `age_unit`/`sex` through their enum types when present, and computes `identifiable_patient_flag = bool(p.get("initials") or p.get("age"))` — a simple heuristic distinct from (and potentially inconsistent with) `validity_agent`'s own LLM-judged `identifiable_patient` boolean computed later in `validate_task`.
  - **Products**: `db.query(Product).filter(...).delete()` then re-inserts every product from `fields.get("products", [])`. The inline comment calls this "clear and re-insert for MVP simplicity" — meaning re-running `extract_task` (e.g. on a Celery retry) destroys and rebuilds all `Product` rows for the report, so any foreign keys pointing at a specific `Product` row, or manual edits a reviewer made directly to a `Product` row between retries, would be lost.
  - **Events**: identical clear-and-reinsert pattern.
  - Writes an `AuditLog(action="field_extracted", actor="system:extraction_agent", after_value=fields)` — no `before_value` (there's no "before" state for a from-scratch extraction).
  - Commits and returns `report_id`.

- **`validate_task(self, report_id) -> str`** — same retry decorator. Builds a fields snapshot via `_snapshot_fields`, calls `validity_agent.run(...)`. If `result.get("is_minimum_viable_case", True)` is falsy, sets `report.status = ReportStatus.needs_followup` — note the default of `True` in `.get(...)` means a malformed/missing key from the model is treated as "valid" rather than triggering follow-up, a fail-open choice. Writes `AuditLog(action="validity_checked", ...)`.

- **`score_completeness_task(report_id) -> str`** — plain `@celery_app.task` with **no** `autoretry_for`, unlike the other LLM-calling tasks. Calls `completeness_service.score_report(db, report_id)` (external service, not covered here) to get `(score, band, missing)`, writes them to the report, and logs `AuditLog(action="completeness_scored", ...)`. Then, only if `band` is one of `minor_followup | incomplete_usable | needs_major_followup` **and** `missing` is non-empty, it calls `completeness_service.missing_field_descriptions(missing)` and `followup_agent.run(descriptions)` — an LLM call — inserting up to two `FollowUp` rows and setting `report.follow_up_required`. The `report` object is re-fetched a second time (`report = db.get(Report, report_id)`) partway through the function even though it was already loaded earlier — redundant (SQLAlchemy's identity map returns the same instance) but not incorrect.

- **`triage_task(self, report_id) -> str`** — retry-decorated like extraction/validation. Fields snapshot, `triage_agent.run(...)`, then sets `report.triage_categories`, `report.seriousness_flag` (enum-cast), `report.show_emergency_warning`. Then it **iterates every `Event` row for the report and stamps the same report-level `seriousness_criteria_hit` list onto each one** — the triage classification is inherently report-level (one LLM call per report, not per event), so if a report has multiple distinct events with genuinely different severities, they all end up carrying identical criteria. Writes `AuditLog(action="triage_classified", ...)`.

- **`generate_narrative_task(self, report_id) -> str`** — retry-decorated. Fields snapshot, `narrative_agent.run(...) -> str`, stores it verbatim on `report.generated_narrative`, logs `AuditLog(action="narrative_generated", after_value={"generated_narrative": narrative})`.

- **`persist_and_audit_task(report_id) -> str`** — plain `@celery_app.task`, no retry decorator, and (notably) **no LLM call** — this is pure database logic, the final chain node. Finalizes status:
  ```python
  if report.status not in (ReportStatus.needs_followup,):
      report.status = ReportStatus.ready_for_review if band in (pv_ready, minor_followup) else ReportStatus.needs_followup
  ```
  i.e. if `validate_task` already set `needs_followup`, that decision survives untouched here (the single-element-tuple `not in (X,)` is a slightly unusual spelling of `!=`, but behaves the same). Then calls `duplicate_service.find_candidates(db, report_id)` (external service, not covered here) and, if candidates are found and `"duplicate_report"` isn't already in `triage_categories`, appends it. Writes a final `AuditLog(action="status_change", before_value={"status": before_status}, after_value={"status": ..., "duplicate_candidates": [...]})` — this is the only task in the file that captures a `before_value`.

- **`_snapshot_fields(db, report_id) -> dict`** — shared helper used by `validate_task`, `triage_task`, and `generate_narrative_task` (not by `extract_task`, since extraction is what *creates* these rows). Re-reads `Patient`/`Product`/`Event` rows from Postgres into a reduced dict shape — notably **not** identical to what `extraction_agent` originally returned (it drops fields like `dose`'s sibling attributes beyond `product_name`/`dose`/`suspect_flag`, drops all `confidence` scores, drops `age_unit`, etc.). This function is the real mechanism by which "extracted fields" flow from one pipeline stage to the next — the Celery chain itself only ever passes `report_id` between tasks (see `chains.py`), so every downstream agent call is fed a **DB-derived re-summary** of the extraction, not the extraction agent's raw output.

**Fits into the pipeline as:** this file *is* the pipeline's execution logic — `chains.py` just orders these six functions, `celery_app.py` just configures the runtime they execute in, and `agents/*.py` just wrap the LLM calls each task makes.

**Observations:**
- Every task follows `db = SessionLocal(); try: ... finally: db.close()` with no explicit `db.rollback()` on exception — if a task raises partway through (e.g. mid-loop over `Product` inserts), whatever was `db.add()`-ed but not committed is discarded by `close()`, but there's no explicit rollback path or logging of a failed task's partial state.
- `score_completeness_task` and `persist_and_audit_task` are the only two tasks without `autoretry_for=RETRYABLE_LLM_ERRORS`. `persist_and_audit_task` makes no LLM call, so that's correct. `score_completeness_task`, however, *conditionally* calls `followup_agent.run(...)` (an LLM call, via `call_structured_tool`) — meaning a transient OpenAI error (rate limit, connection error, 5xx) during the follow-up-question generation step would fail the entire chain outright rather than being retried like the other four LLM-calling tasks. This is an inconsistency in the retry policy worth a maintainer's attention.
- `_parse_date`'s silent `None`-on-`ValueError` fallback and `validate_task`'s fail-open default (`result.get("is_minimum_viable_case", True)`) are both examples of the pipeline preferring silent degradation over raising — reasonable for an MVP but worth flagging as places where a malformed LLM response wouldn't surface as an error anywhere.

---

## backend/app/workers/__init__.py

**Purpose:** empty file; marks `workers/` as a Python package. No re-exports — `celery_app`, `chains.build_intake_pipeline`, and every task in `pipeline_tasks` are all imported directly from their submodules by callers.
