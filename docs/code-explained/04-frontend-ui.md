# Frontend UI: Components and Routes

SafeSignal AI's frontend serves two distinct user journeys from a single React Router tree defined in `frontend/src/App.tsx`.

The **public reporter flow** lets a patient, caregiver, or healthcare professional report a suspected adverse event without logging in: `LandingPage` → `IntakeStartPage` (pick reporter type) → `ConsentPage` (per-session consent) → `IntakeChatPage` (conversational intake, agent-driven) → `SummaryPage` (thank-you), with a parallel manual-entry path for clinicians: `IntakeManualFormPage` → `SubmittedConfirmationPage`. `LoginPage` and `RegisterPage` sit alongside this flow for account creation/sign-in (mainly used by reviewer staff, since `RoleGuard` gates the reviewer area).

The **reviewer flow** is authenticated and role-gated: `RoleGuard` (in `frontend/src/lib/roleGuard.tsx`) only allows `reviewer`/`admin` roles into `DashboardLayout`, which renders a queue sidebar and hosts `QueuePage` (list view, filtered by queue name) and `ReportDetailPage` (single-report triage/approval workspace).

Components are organized into three folders that map to these journeys: `components/chat/*` and `components/intake/*` are shared by the public intake pages, while `components/reviewer/*` are shared across `QueuePage` and `ReportDetailPage`. `NonDiagnosticDisclaimer` is the one component reused across almost every public page (Landing, ConsentPage, IntakeChatPage, IntakeManualFormPage, SummaryPage). All data fetching goes through TanStack Query hooks (`useQuery`/`useMutation`) calling thin wrapper functions in `frontend/src/api/*.ts`, which all share a single Axios instance (`frontend/src/api/client.ts`) that attaches a bearer token from `localStorage` on every request. Shared types live in `frontend/src/lib/types.ts`; auth state lives in `frontend/src/lib/auth-context.tsx`.

## Chat Components

### components/chat/ChatMessageBubble.tsx
**Purpose:** Renders a single chat message as either a centered disclaimer line or a left/right-aligned speech bubble.

**Props:** `{ message: ChatMessage }` (from `lib/types.ts`: `message_id`, `sender`, `content`, `message_type`, `created_at`).

**Behavior:** If `message.message_type === "disclaimer"`, renders small centered gray text instead of a bubble. Otherwise checks `message.sender === "user"` to right-align (blue background) vs left-align (white/bordered, for agent/system messages). Content is rendered with `whitespace-pre-wrap` to preserve newlines.

**Dependencies:** Only the `ChatMessage` type; no API or hook calls. Used exclusively by `ChatWindow`.

**Observations:** The `ChatMessage.message_type` union in `types.ts` includes `"emergency_warning"` as a valid value, but `ChatMessageBubble` has no branch for it — such a message would silently fall through to the default agent-bubble rendering rather than being visually distinguished. The actual emergency UI is instead driven out-of-band by `ChatWindow`'s `showEmergencyWarning` prop / `EmergencyWarningBanner`, so this message type may be vestigial or reserved for future use.

### components/chat/ChatWindow.tsx
**Purpose:** The full chat UI shell — scrollable message list, typing indicator, emergency banner, and the message-composer form.

**Props (`ChatWindowProps`):** `messages: ChatMessage[]`, `onSend: (content: string) => void`, `isSending: boolean`, `isComplete: boolean`, `showEmergencyWarning: boolean`.

**State:** Local `draft` (string, the composer textbox value) via `useState`; a `bottomRef` (`useRef<HTMLDivElement>`) used to auto-scroll.

**Behavior:** A `useEffect` scrolls `bottomRef` into view (smooth) whenever `messages` or `isSending` changes, keeping the latest message/typing indicator visible. `handleSubmit` guards against empty/whitespace-only drafts, `isSending`, and `isComplete`, then calls `onSend(draft.trim())` and clears the draft. The message list container has `max-h-[55vh] overflow-y-auto`. When `isComplete`, the input placeholder changes to "This report has been submitted." and the input/button are disabled.

**Dependencies:** Renders `ChatMessageBubble` (one per message), `TypingIndicator` (while `isSending`), and conditionally `EmergencyWarningBanner` (when `showEmergencyWarning`). Used only by `IntakeChatPage`, which supplies live data via TanStack Query.

**Observations:** This is a fully controlled/presentational component — it owns no server state, only the draft string, so it's easy to reuse or test. `isSending` disables the whole input rather than just the button, so a slow round-trip fully blocks any typing of the next message (no optimistic queuing).

### components/chat/EmergencyWarningBanner.tsx
**Purpose:** Static, alarming banner telling the reporter to call emergency services.

**Props:** None.

**Behavior:** Pure presentational `<div role="alert">` with a bold red border/background and hardcoded copy: "If this is a medical emergency, call emergency services now." plus an explanation that the tool cannot call for help.

**Dependencies:** None. Used by `ChatWindow` (conditionally, driven by `IntakeChatPage`'s `showEmergencyWarning` state) and directly by `ReportDetailPage` (conditionally, driven by `report.show_emergency_warning` from the API).

**Observations:** Uses `role="alert"` for accessibility (screen readers announce it immediately), a good practice given the safety-critical content. All copy is hardcoded English with no i18n hook.

### components/chat/NonDiagnosticDisclaimer.tsx
**Purpose:** Standing legal/safety disclaimer that the tool does not provide medical advice, shown on nearly every public page.

**Props:** None.

**Behavior:** Static amber-bordered box with fixed copy naming specific emergency symptoms (difficulty breathing, chest pain, severe allergic reaction, fainting, life-threatening symptoms) and instructing the user to call emergency services.

**Dependencies:** None. Used by `ConsentPage`, `IntakeChatPage`, `IntakeManualFormPage`, `LandingPage`, and `SummaryPage` — the most widely reused component in the whole app.

**Observations:** Distinct from `EmergencyWarningBanner`: this one is a low-key, always-shown disclaimer (amber), while the banner is a high-alert, conditionally-triggered warning (red). Both hardcode overlapping but not identical copy about emergencies, which is a minor duplication a future maintainer might want to consolidate.

### components/chat/TypingIndicator.tsx
**Purpose:** Animated three-dot "agent is typing" indicator.

**Props:** None.

**Behavior:** Renders three `<span>` dots with `animate-bounce` and staggered `animationDelay` (0s, 0.15s, 0.3s) via inline `style`.

**Dependencies:** None (pure CSS/Tailwind animation). Used by `ChatWindow` when `isSending` is true.

**Observations:** Straightforward and self-contained; no accessibility label (e.g., no `aria-label="Agent is typing"` or `role="status"`), so screen-reader users get no indication a response is pending.

## Intake Components

### components/intake/ReporterTypeSelector.tsx
**Purpose:** First-step chooser asking who is filing the report (patient, caregiver, or healthcare professional).

**Props:** `{ onSelect: (value: string) => void }`.

**Behavior:** Renders a hardcoded `OPTIONS` array of three buttons (`patient`, `caregiver`, `healthcare_professional`) as full-width, left-aligned option cards. Clicking a button calls `onSelect(opt.value)` — the component itself holds no selection state; it's a pure "pick one and fire a callback" list.

**Dependencies:** None internally. Used only by `IntakeStartPage`, which passes a handler that calls `intakeApi.createSession(reporterType)` and navigates on success.

**Observations:** The three option values line up with the `UserRole` string union in `lib/types.ts` (`"patient" | "caregiver" | "healthcare_professional"`), but the component itself types `value` as plain `string`, so there's no compile-time guarantee new options stay in sync with the backend-accepted reporter types.

## Reviewer Components

### components/reviewer/CompletenessScoreBadge.tsx
**Purpose:** Colored pill showing a report's AI-computed completeness score/band (e.g., "82% — PV-ready").

**Props:** `{ score: number | null; band: string | null }`.

**Behavior:** If either `score` or `band` is `null`, renders a neutral gray "Not yet scored" badge. Otherwise looks up a Tailwind color class from `BAND_COLORS` and a human label from `BAND_LABELS` keyed by `band` (`pv_ready`, `minor_followup`, `incomplete_usable`, `needs_major_followup`), falling back to raw `band` text and empty styling if the key is unrecognized.

**Dependencies:** None. Used by `QueueTable` (per row) and `ReportDetailPage` (report header).

**Observations:** If the backend ever introduces a new completeness band not present in `BAND_COLORS`/`BAND_LABELS`, the badge silently degrades to unstyled text with the raw snake_case band value rather than erroring — a soft-fail worth knowing about when adding new bands server-side.

### components/reviewer/ExportMenu.tsx
**Purpose:** Three buttons (CSV/JSON/PDF) that trigger a file download of a report export.

**Props:** `{ reportId: string }`.

**Behavior:** `downloadExport(reportId, format)` calls `apiClient.get('/reports/{id}/export', { params: { format }, responseType: 'blob' })`, then builds an object URL, programmatically clicks a hidden `<a download>` link, and revokes the URL. This happens directly on button click (no loading/disabled state during the download).

**Dependencies:** Imports `apiClient` directly from `api/client.ts` (bypassing a dedicated `reports`/`export` API wrapper). Used only by `ReportDetailPage`.

**Observations:** There is a separate `frontend/src/api/export.ts` exporting a `exportUrl(reportId, format)` helper that builds a plain GET URL string — but `ExportMenu` does not use it at all; it re-implements the request inline with `apiClient` + blob handling. This looks like dead/unused code in `api/export.ts` (or a leftover from an earlier simpler `<a href>` implementation) that a maintainer should reconcile. Also, clicking a button gives no visual feedback while the download request is in flight, and there's no error handling if the export request fails (the promise rejection is unhandled).

### components/reviewer/MissingInfoPanel.tsx
**Purpose:** Shows a report's follow-up questions split into "pending" (still awaiting reporter answer) and "answered".

**Props:** `{ followups: FollowUpOut[] }`.

**Behavior:** Filters `followups` into `pending` (status `"pending"`) and `answered` (anything else). If the list is empty, shows "No follow-up questions on file." Pending items are rendered in amber cards showing `missing_field: question_asked`; answered items are rendered in gray cards showing `missing_field — response_received`.

**Dependencies:** Only the `FollowUpOut` type. Used only by `ReportDetailPage`.

**Observations:** `response_received` can be `null` per the `FollowUpOut` type, but the component doesn't guard against that — an answered followup with a null response would render as `field — ` (empty trailing text) instead of a fallback like "(no response)".

### components/reviewer/NarrativeSideBySide.tsx
**Purpose:** Two-column comparison of the reporter's raw narrative text vs. the AI-generated pharmacovigilance (PV) narrative.

**Props:** `{ originalText: string; generatedNarrative: string | null }`.

**Behavior:** Simple responsive grid (`grid-cols-1 md:grid-cols-2`), left card "Human Story (raw)" with fallback text `(no narrative captured)` if empty, right card "Generated PV Narrative" with fallback `(not yet generated — pipeline may still be running)` if null.

**Dependencies:** None. Used only by `ReportDetailPage`.

**Observations:** The fallback copy about the "pipeline may still be running" directly ties this component's UX to `ReportDetailPage`'s polling behavior (`refetchInterval` keeps refetching every 2s until `generated_narrative` is populated) — a reader of this component alone wouldn't know that polling exists elsewhere; the connection is implicit.

### components/reviewer/QueueTable.tsx
**Purpose:** Tabular list of reports in a reviewer queue, each row linking to the report detail page.

**Props:** `{ reports: ReportListItem[] }`.

**Behavior:** Renders "No reports in this queue." if the array is empty. Otherwise a `<table>` with columns Reporter, Status, Seriousness, Completeness, Submitted. The Reporter cell is a `Link` to `/reviewer/reports/{report_id}` showing `reporter_type.replace("_", " ")`. Status is shown with `.replace("_", " ")` and `capitalize`. Submitted date uses `new Date(r.created_at).toLocaleString()` (browser-local formatting).

**Dependencies:** `react-router-dom`'s `Link`; `CompletenessScoreBadge` and `SeriousnessBadge` for the score/seriousness columns; the `ReportListItem` type. Used only by `QueuePage`.

**Observations:** Both `reporter_type.replace("_", " ")` and `status.replace("_", " ")` use single-argument `String.replace`, which only replaces the *first* underscore, not all of them (`replaceAll` or a `/_/g` regex would be needed for multi-underscore values like `needs_major_followup` if it ever appeared in these particular fields). For the specific values currently used (`healthcare_professional`, single-underscore statuses) this happens to work, but it's fragile if a multi-word snake_case value is introduced later — note `ReportDetailPage` correctly uses `/_/g` for `triage_categories` but not for `status`, so the pattern is inconsistently applied across the codebase.

### components/reviewer/ReviewerActionsBar.tsx
**Purpose:** The reviewer's action panel for a single report: approve, request follow-up, or mark as duplicate.

**Props:** `{ onApprove: (notes?: string) => void; onRequestFollowup: (missingField: string, questionText: string) => void; onMarkDuplicate: (duplicateOfReportId: string) => void; isBusy: boolean }`.

**State:** `notes` (reviewer notes textarea), `showFollowupForm`/`showDuplicateForm` (toggle visibility of two inline sub-forms), `missingField`/`questionText` (follow-up sub-form fields), `duplicateId` (duplicate sub-form field) — all local `useState`.

**Behavior:** A notes textarea sits above three buttons: "Approve" (calls `onApprove(notes || undefined)`, disabled while `isBusy`), "Request follow-up" (toggles a small form with two text inputs), and "Mark duplicate" (toggles a form with one text input for the duplicate report ID). Submitting either sub-form validates both fields are non-empty, calls the corresponding callback, clears the sub-form fields, and collapses the sub-form.

**Dependencies:** None beyond React state. Used only by `ReportDetailPage`, which wires the three callbacks to `reviewerApi.approveReport`, `reviewerApi.requestFollowup`, and `reviewerApi.markDuplicate` mutations.

**Observations:** The two sub-forms use plain `<input>` with no `<label>` elements (only `placeholder` text), which is an accessibility gap (placeholder text disappears once typing starts and isn't reliably announced by all screen readers). There's no client-side validation feedback (e.g., no error message if a user clicks "Send follow-up request" with an empty field — the button click simply no-ops).

### components/reviewer/SeriousnessBadge.tsx
**Purpose:** Colored pill for a report's triage seriousness flag (urgent / serious / non-serious).

**Props:** `{ seriousness: string | null }`.

**Behavior:** If `null`, shows a neutral "Not triaged" badge. Otherwise looks up a color class from `COLORS` (`urgent`→red, `serious`→orange, `non_serious`→slate) and displays `seriousness.replace("_", " ")` in uppercase styling, falling back to unstyled text for unrecognized values.

**Dependencies:** None. Used by `QueueTable` and `ReportDetailPage`.

**Observations:** Same soft-fail pattern as `CompletenessScoreBadge` — an unrecognized seriousness value renders with no color class rather than an error, so a new backend-introduced seriousness value would visually blend into the page until this component's map is updated.

### components/reviewer/StructuredFieldsPanel.tsx
**Purpose:** Displays the AI-extracted structured fields (patient, suspect product, primary event) with per-field confidence indicators.

**Props:** `{ patient: PatientOut | null; products: ProductOut[]; events: EventOut[] }`.

**Behavior:** Internally defines two helper components: `ConfidenceDot` (a colored dot — green ≥0.8, amber ≥0.5, red otherwise — with a `title` tooltip showing the raw confidence number; renders nothing if `confidence` is `null`) and `Field` (a label/value row, showing an em-dash placeholder when `value` is nullish). Picks `suspect = products.find(p => p.suspect_flag) ?? products[0]` and `primaryEvent = events[0]` to decide what to show (only the *first* matching or first-in-array product/event, not all of them). Renders rows for patient initials (with confidence), age+unit, sex, suspect product name (with confidence), dose, indication, event term (with confidence), outcome, and hospitalized (tri-state Yes/No/— based on `null`/`undefined` check).

**Dependencies:** `PatientOut`, `ProductOut`, `EventOut` types only. Used only by `ReportDetailPage`.

**Observations:** This panel only ever shows one product and one event even if a report has multiple suspect products or multiple adverse events recorded — for a multi-drug or multi-event case, reviewers would not see the additional entries anywhere in this panel (there's no "+N more" affordance or list). The hospitalized field's explicit `=== null || === undefined` check is more defensive than most other null checks in the codebase (which mostly rely on `??`/truthiness), presumably to correctly distinguish a real `false` from "unknown."

## Public Routes

### routes/public/ConsentPage.tsx
**Purpose:** Per-session consent gate shown before the chat intake begins.

**Route:** `/intake/:sessionId/consent`. Reads `sessionId` via `useParams`.

**State:** `checked` (consent checkbox), `submitting`, `error` — all local `useState`.

**Behavior:** Renders the consent copy, `NonDiagnosticDisclaimer`, and a checkbox that must be checked to enable "Continue". On continue, calls `intakeApi.giveConsent(sessionId, true)`; on success, navigates to `/intake/{sessionId}` (the chat page); on any thrown error, shows a generic "Something went wrong" message. No React Query — this is a plain async/await + local state pattern, unlike most other data-fetching pages.

**Dependencies:** `api/intake.ts` (`giveConsent`), `components/chat/NonDiagnosticDisclaimer`.

**Observations:** `giveConsent`'s response type includes an optional `first_question?: ChatMessage`, but `ConsentPage` discards this returned value entirely and just navigates — it relies on `IntakeChatPage`'s subsequent `getSession` call to fetch the persisted first question from the backend. This is a reasonable pattern but means the first agent question round-trips through an extra fetch rather than being carried forward in-memory. There is no `sessionId` guard rendering a "session not found" message if the param is missing beyond the no-op early return in `handleContinue`.

### routes/public/IntakeChatPage.tsx
**Purpose:** The main conversational intake screen where a reporter answers the agent's questions one at a time.

**Route:** `/intake/:sessionId`.

**Data fetching:** `useQuery(["intake-session", sessionId], () => intakeApi.getSession(sessionId!))`, `enabled: !!sessionId`. `useMutation` wraps `intakeApi.postMessage(sessionId!, content)`.

**State:** `showEmergencyWarning` (local `useState`, flipped to `true` once and never reset if a response sets `show_emergency_warning`).

**Behavior:** Shows a loading message while `sessionQuery.isLoading`, an error message if `isError`/no data. On success, renders `NonDiagnosticDisclaimer` and `ChatWindow`, passing `messages` from the query cache. On send, the mutation posts the message; on success it manually appends both the `user_message` and `agent_message` into the React Query cache via `queryClient.setQueryData` (an optimistic-cache-update pattern rather than refetching). If `data.is_complete`, it waits 800ms (presumably to let the user see the final agent message) then navigates to `/intake/{sessionId}/summary`. `isComplete` is derived as `sessionQuery.data.status === "completed" || !!sendMutation.data?.is_complete`.

**Dependencies:** `api/intake.ts`, `components/chat/ChatWindow`, `components/chat/NonDiagnosticDisclaimer`, `lib/types.ts` (`ChatMessage`), TanStack Query.

**Observations:** `intakeApi.getSession` has no declared return type (implicitly `any`/`Promise<any>`), so `sessionQuery.data.messages` and `.status` are not type-checked against `ChatMessage[]`/a status enum — a silent-typo risk. The manual `queryClient.setQueryData` cache splice assumes the shape of the cached session object (`prev.messages`) matches what `getSession` returns; if the backend session schema changes, this could silently produce a malformed array. There's no error UI/retry surfaced for a failed `postMessage` mutation (no `sendMutation.isError` branch is rendered), so a failed send currently fails silently from the user's perspective (the draft is already cleared and no bubble is added).

### routes/public/IntakeManualFormPage.tsx
**Purpose:** Alternate intake path for clinicians/hospitals to paste a clinical note directly instead of going through the chat.

**Route:** `/intake/manual`.

**State:** `note` (textarea), `reporterType` (select, default `healthcare_professional`), `submitting`, `error`.

**Behavior:** A `<select>` offers four reporter types (`healthcare_professional`, `hospital`, `pharmacy`, `field_team`) and a large `<textarea>` (10 rows) for the note. On submit, calls `intakeApi.manualIntake({ reporter_type, pasted_note: note })` and navigates to `/intake/manual/{report_id}/confirmation`; errors show a generic retry message.

**Dependencies:** `api/intake.ts` (`manualIntake`), `components/chat/NonDiagnosticDisclaimer`.

**Observations:** The four reporter-type option values (`hospital`, `pharmacy`, `field_team`) do not appear in the `UserRole` union in `lib/types.ts` (which only has `patient | caregiver | healthcare_professional | reviewer | admin`) — these are presumably backend-only `reporter_type` values distinct from account `UserRole`, but there's no shared type constraining the `<select>` options, so a mismatch with backend-accepted values wouldn't be caught at compile time.

### routes/public/IntakeStartPage.tsx
**Purpose:** Entry point of the chat intake flow — captures who is reporting and creates the backend session.

**Route:** `/intake`.

**State:** `error` (local `useState`).

**Behavior:** Renders `ReporterTypeSelector`; on selection, calls `intakeApi.createSession(reporterType)` and navigates to `/intake/{session_id}/consent`. On failure, shows a generic error message.

**Dependencies:** `api/intake.ts` (`createSession`), `components/intake/ReporterTypeSelector`.

**Observations:** `createSession`'s response also includes `report_id` and `requires_consent` (per `CreateSessionResponse`), but this page ignores both and unconditionally routes to the consent page — so even if the backend ever returns `requires_consent: false`, the UI would still force the user through `ConsentPage`. This is a possible drift point between frontend assumptions and backend contract.

### routes/public/LandingPage.tsx
**Purpose:** App's homepage / marketing entry point with two calls to action.

**Route:** `/`.

**Behavior:** Static page with a headline, description, a primary button linking to `/intake` ("I want to report a side effect") and a secondary text link to `/intake/manual` ("I'm a doctor or hospital — enter a case manually"), plus `NonDiagnosticDisclaimer` at the bottom. No state, no data fetching.

**Dependencies:** `react-router-dom` `Link`, `components/chat/NonDiagnosticDisclaimer`.

**Observations:** There is no visible link to `/login` or `/register` anywhere on the landing page — reviewers/staff must navigate to `/login` directly by URL. This may be intentional (public landing page is reporter-focused, staff use a bookmarked/shared login URL) but is worth flagging as a discoverability gap if that wasn't deliberate.

### routes/public/LoginPage.tsx
**Purpose:** Email/password login form, primarily for reviewer/admin staff (also usable by any registered reporter account).

**Route:** `/login`.

**State:** `email`, `password`, `error`, `submitting`.

**Behavior:** On submit, calls `login(email, password)` from `useAuth()`. On success, role-based redirect: `reviewer`/`admin` → `/reviewer`, everyone else → `/`. On failure, shows "Invalid email or password." Links to `/register`.

**Dependencies:** `lib/auth-context.tsx` (`useAuth`).

**Observations:** Inputs use `placeholder` text only with no associated `<label>` elements — an accessibility gap for screen-reader users (unlike `IntakeManualFormPage`/`RegisterPage`'s role selects, which are label-wrapped in some cases but not here either). Error handling collapses all failure modes (network error, wrong credentials, server error) into one generic message.

### routes/public/RegisterPage.tsx
**Purpose:** Account creation form for reporters (not for reviewer/admin roles).

**Route:** `/register`.

**State:** `form` (object: `name`, `email`, `password`, `role`, default role `caregiver`), `error`, `submitting`.

**Behavior:** On submit, calls `authApi.register(...)` directly (bypassing `auth-context`), then immediately calls `login(form.email, form.password)` from `useAuth()` to establish a session, then navigates to `/`. Role `<select>` only offers `patient`, `caregiver`, `healthcare_professional` (reviewer/admin accounts presumably provisioned out-of-band). Password field enforces `minLength={8}` via HTML validation only (no client-side confirmation-password field).

**Dependencies:** `api/auth.ts` (`register`) directly, plus `lib/auth-context.tsx` (`useAuth`, for `login` only).

**Observations:** `form.role as any` is cast to bypass TypeScript's `UserRole` typing when calling `authApi.register` — a minor type-safety shortcut since the `<select>` is already constrained to valid roles, but it means a future edit adding an invalid `<option>` value wouldn't be caught by the compiler. The generic "email may already be registered" error message is a guess/heuristic, not derived from the actual API error response.

### routes/public/SubmittedConfirmationPage.tsx
**Purpose:** Confirmation screen after a **manual** clinical-note submission.

**Route:** `/intake/manual/:reportId/confirmation`. Reads `reportId` via `useParams`.

**Behavior:** Static thank-you page with a green checkmark icon, confirmation copy mentioning "extraction and triage agents," optionally displays the `reportId`, and a link back to `/`.

**Dependencies:** `react-router-dom` (`Link`, `useParams`) only.

**Observations:** Nearly identical in structure/markup to `SummaryPage` (same checkmark icon, same layout, same "return to homepage" link) but for the manual-intake path instead of the chat path, and without `NonDiagnosticDisclaimer`. These two pages could plausibly be unified into one parameterized "confirmation" component; currently they're maintained as separate near-duplicates with slightly different copy.

### routes/public/SummaryPage.tsx
**Purpose:** Confirmation screen after completing the **chat-based** intake conversation.

**Route:** `/intake/:sessionId/summary`. Reads `sessionId` via `useParams`.

**Behavior:** Static thank-you page: green checkmark, "Thank you for your report" heading, copy about the safety team reviewing and possibly following up, optional `sessionId` reference display, `NonDiagnosticDisclaimer`, and a link back to `/`.

**Dependencies:** `react-router-dom` (`Link`, `useParams`), `components/chat/NonDiagnosticDisclaimer`.

**Observations:** Despite being the terminal page of the whole chat intake flow, it fetches no data (no summary of what was reported, no recap of extracted fields) — the user sees only a static acknowledgment with a reference ID, not any confirmation of report content. See also the duplication note under `SubmittedConfirmationPage`.

## Reviewer Routes

### routes/reviewer/DashboardLayout.tsx
**Purpose:** Shared shell (header + sidebar nav) for the entire authenticated reviewer area; hosts child routes via `<Outlet>`.

**Route:** Wraps `/reviewer` and `/reviewer/reports/:reportId` as a layout route (see `App.tsx`), itself wrapped by `RoleGuard`.

**Behavior:** Header shows the app name (linking back to `/reviewer`), the logged-in user's name (`user?.name` from `useAuth()`), and a "Log out" button calling `logout()`. Sidebar renders a hardcoded `QUEUES` list (`new`, `serious_urgent`, `missing_info`, `ready_for_review`, `duplicate_check`) as `NavLink`s pointing to `/reviewer?queue={key}`. Main content area renders `<Outlet />` for the nested route.

**Dependencies:** `lib/auth-context.tsx` (`useAuth`), `react-router-dom` (`Link`, `NavLink`, `Outlet`).

**Observations:** Although `NavLink` is used (which supports active-state styling via a function `className`), this component passes a static `className` string instead of a function checking `isActive` — so despite using `NavLink`, there is **no visual indication of which queue is currently selected** in the sidebar. Additionally, `NavLink`'s active-path matching is based on `pathname`, not query strings, so even if active styling were added naively (`className={({isActive}) => ...}`) it would not correctly distinguish between the five queues anyway, since they all share the `/reviewer` pathname and differ only by `?queue=` — this would need explicit comparison against `useSearchParams()` instead of relying on `NavLink`'s built-in matching.

### routes/reviewer/QueuePage.tsx
**Purpose:** Lists reports in a selected reviewer queue.

**Route:** Index route under `/reviewer` (i.e., `/reviewer` itself, or `/reviewer?queue=X`).

**Data fetching:** `useSearchParams()` to read `queue` (default `"new"`); `useQuery(["reviewer-queue", queue], () => reviewerApi.getQueue(queue))`.

**Behavior:** Shows a heading from `QUEUE_TITLES` (falls back to the raw queue key if unrecognized), loading text while `isLoading`, error text if `isError`, and renders `QueueTable` with `data.reports` once loaded.

**Dependencies:** `api/reviewer.ts` (`getQueue`), `components/reviewer/QueueTable`.

**Observations:** Clean, minimal page — good example of the loading/error/success three-state pattern that other pages (like `IntakeChatPage`) also follow, though `ExportMenu` and `ReviewerActionsBar` elsewhere in the app don't have equivalent per-action loading/error UI. `QUEUE_TITLES` duplicates the same five queue keys/labels already defined in `DashboardLayout`'s `QUEUES` array — the two lists are kept in sync manually rather than sharing a single source of truth.

### routes/reviewer/ReportDetailPage.tsx
**Purpose:** The reviewer's full workspace for a single report: narrative comparison, extracted fields, missing info, and review actions (approve / request follow-up / mark duplicate / export).

**Route:** `/reviewer/reports/:reportId`.

**Data fetching:** `useQuery(["report", reportId], () => reportsApi.getReport(reportId!), { enabled: !!reportId, refetchInterval: (query) => query.state.data?.generated_narrative ? false : 2000 })` — polls every 2 seconds until the AI-generated narrative appears, then stops polling. Three mutations: `approveMutation` (`reviewerApi.approveReport`), `followupMutation` (`reviewerApi.requestFollowup`), `duplicateMutation` (`reviewerApi.markDuplicate`) — each calls `invalidate()` (`queryClient.invalidateQueries(["report", reportId])`) on success to refetch fresh report state.

**Behavior:** Shows loading/error text, then a "Back to queue" link, `EmergencyWarningBanner` if `report.show_emergency_warning`, a header row with truncated report ID (`slice(0,8)`), `SeriousnessBadge`, `CompletenessScoreBadge`, and a status pill (`status.replace("_", " ")`, single-underscore replace only). Below that, a wrapped list of `triage_categories` pills (using `.replace(/_/g, " ")`, i.e. all underscores, unlike the status pill above). Then `NarrativeSideBySide`, a two-column grid of `StructuredFieldsPanel` and `MissingInfoPanel`, `ReviewerActionsBar` (wired to the three mutations), and an `ExportMenu` card. `isBusy` is `true` if any of the three mutations is pending, disabling relevant actions in `ReviewerActionsBar`.

**Dependencies:** `api/reports.ts` (`getReport`), `api/reviewer.ts` (`approveReport`, `requestFollowup`, `markDuplicate`), and nearly every component in `components/reviewer/*` plus `EmergencyWarningBanner` from the chat folder — this page is the primary consumer/integration point for the reviewer component set.

**Observations:** The polling strategy (stop once `generated_narrative` is present) is a reasonable way to reflect an async backend pipeline without websockets, but it means if the pipeline fails to ever populate `generated_narrative`, the page polls indefinitely every 2 seconds for as long as the tab stays open, with no visible retry-count or backoff. As noted under `QueueTable`, the status pill here uses a single (non-global) `.replace("_", " ")` while the triage-categories pills two lines below correctly use `.replace(/_/g, " ")` — an inconsistency within the same file. None of the three mutations render an error state if they fail (no `approveMutation.isError` etc. branch), so a failed approve/follow-up/duplicate action fails silently from the reviewer's point of view beyond the button re-enabling.

## Cross-cutting observations

- **Shared Axios client:** All API modules (`api/auth.ts`, `api/intake.ts`, `api/reports.ts`, `api/reviewer.ts`, `api/export.ts`) route through the single `apiClient` in `api/client.ts`, which injects the `Bearer` token from `localStorage["safesignal_token"]` on every request via an Axios request interceptor. There is no response interceptor — a 401 (e.g., expired token) is not globally handled/redirected to `/login`; each page's local error branch would just show a generic error message.
- **Auth persistence:** `AuthProvider` (`lib/auth-context.tsx`) rehydrates the user on mount by calling `authApi.me()` if a token exists in `localStorage`, clearing the token if that call fails. `RoleGuard` shows a loading state while this rehydration is in flight, preventing a flash of "redirect to /login" before the token is checked.
- **Consistent TanStack Query usage:** Every data-fetching page (`IntakeChatPage`, `QueuePage`, `ReportDetailPage`) follows the same `isLoading`/`isError`/success three-branch rendering pattern, except `ConsentPage`, `IntakeStartPage`, and `IntakeManualFormPage`, which use plain `useState` + `async/await` instead of `useMutation` for their one-shot POST actions — a deliberate-looking but unexplained inconsistency in data-layer style between "read" pages (Query) and "write-then-navigate" pages (manual async state).
- **No global toast/notification system:** Errors are rendered inline per-page as red text; there's no shared error/success toast component, so patterns like "silently failed mutation" (noted in `ReportDetailPage` and `IntakeChatPage`) have no fallback surface even if one were added later.
