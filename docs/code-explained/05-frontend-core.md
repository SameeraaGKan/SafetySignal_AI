# Frontend Core: API Client, Shared Lib, App Entry, Build Config

This covers the plumbing that every route/page in the SafeSignal AI frontend sits on top of. `frontend/src/api/` is a thin, typed wrapper around Axios — one module per backend resource (`auth`, `intake`, `reports`, `reviewer`, `export`), all funneled through a single configured `apiClient` instance in `api/client.ts`. `frontend/src/lib/` is the shared infrastructure those API modules and the page components depend on: `auth-context.tsx` holds the logged-in `User` and exposes `login`/`logout`, `roleGuard.tsx` gates whole route subtrees on the current user's role, `queryClient.ts` configures the single TanStack Query cache used app-wide, and `types.ts` defines the shared TypeScript shapes (mirroring the backend's Pydantic schemas) that both the `api/` and `lib/` layers, and every page component, import. `main.tsx` and `App.tsx` are the composition root: `main.tsx` mounts the React tree and wraps it in `QueryClientProvider` → `BrowserRouter` → `AuthProvider`, and `App.tsx` declares the actual route table, including the one `RoleGuard`-protected subtree (`/reviewer/*`).

The `VITE_API_BASE_URL` env var is the thread connecting all of this to the backend. It's defined in the root `.env.example` (`VITE_API_BASE_URL=http://localhost:8000/api/v1`), loaded into the `frontend` container via `env_file: .env` in `docker-compose.yml`, and because Vite only inlines client-exposed env vars that start with `VITE_`, it becomes available at build/dev time as `import.meta.env.VITE_API_BASE_URL`. `api/client.ts` reads exactly that value (falling back to `http://localhost:8000/api/v1` if unset) to construct the Axios instance's `baseURL` — every request issued by any `api/*.ts` module is relative to that base.

## API Client Modules

### frontend/src/api/client.ts

The single shared Axios instance and the root of the API layer; every other `api/*.ts` file imports `apiClient` (and `export.ts` imports `API_BASE_URL`) from here rather than constructing its own HTTP client.

- Exports `API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"`.
- Exports `apiClient = axios.create({ baseURL: API_BASE_URL })`.
- Registers a request interceptor that reads `localStorage.getItem("safesignal_token")` on every outgoing request and, if present, sets `config.headers.Authorization = \`Bearer ${token}\``. This is the *only* place the JWT is attached to requests — no module manually sets an `Authorization` header.
- No response interceptor exists. There is no centralized 401-handling (e.g. auto-logout on token expiry/invalidation) or global error normalization — each caller (or React Query) sees the raw Axios error/rejection. This is worth a maintainer's attention: if the backend ever returns a 401 for an expired token, nothing here proactively logs the user out or redirects to `/login`; `AuthProvider`'s bootstrap effect (see below) only clears the token on the initial `me()` call failing, not on later requests.

### frontend/src/api/auth.ts

Typed wrappers for the three auth endpoints; consumed by `lib/auth-context.tsx` and the login/register pages.

- `interface LoginPayload { email, password }` and `interface RegisterPayload { email, password, name, role: UserRole, organization?, phone? }`.
- `login(payload: LoginPayload): Promise<{ access_token: string; user: User }>` — `POST /auth/login`.
- `register(payload: RegisterPayload): Promise<User>` — `POST /auth/register`.
- `me(): Promise<User>` — `GET /auth/me`, used to rehydrate the session from a stored token on app boot.
- All three simply `await apiClient.<verb>(...)` and return `data`; none catch errors, so Axios's rejected promise (with `.response.status`/`.response.data` from FastAPI) propagates directly to the caller. Error surfacing is entirely the caller's responsibility (e.g. the login page presumably catches this to show a form error, and `AuthProvider`'s bootstrap effect catches the `me()` failure to clear a stale token).

### frontend/src/api/export.ts

Not an HTTP-calling module at all — it builds a downloadable URL string rather than issuing a request through `apiClient`.

- `exportUrl(reportId: string, format: "json" | "csv" | "pdf"): string` returns `` `${API_BASE_URL}/reports/${reportId}/export?format=${format}` ``, i.e. the fully-qualified URL for `GET /reports/{report_id}/export?format=...`.
- This is presumably used as an `<a href>`/`window.location` target so the browser handles the file download/streaming natively, bypassing Axios. **Notable gap**: because this bypasses `apiClient`, it also bypasses the request interceptor that attaches the `Authorization: Bearer <token>` header. If the backend's export endpoint requires auth, a plain link to this URL will fail (or need the backend to accept the token via a query param/cookie instead) — worth verifying against how the export endpoint actually authenticates.

### frontend/src/api/intake.ts

Wraps the multi-step intake/chat flow (create a session, give consent, exchange chat messages, fetch session state, or submit a one-shot manual report).

- `createSession(reporterType: string): Promise<CreateSessionResponse>` — `POST /intake/sessions` with body `{ reporter_type: reporterType, channel: "chat" }`. Returns `{ session_id, report_id, requires_consent }`.
- `giveConsent(sessionId: string, consentGiven: boolean): Promise<{ status: string; first_question?: ChatMessage }>` — `POST /intake/sessions/{sessionId}/consent` with body `{ consent_given: consentGiven }`.
- `postMessage(sessionId: string, content: string): Promise<PostMessageResponse>` — `POST /intake/sessions/{sessionId}/messages` with body `{ content }`. Returns `{ user_message, agent_message, session_status, is_complete, show_emergency_warning }` (both messages typed as `ChatMessage`).
- `getSession(sessionId: string)` — `GET /intake/sessions/{sessionId}`. **Notable gap**: this is the one function in the whole API layer with no declared return type (no `Promise<...>` annotation), so its result is implicitly `any` and callers get no compile-time shape checking.
- `manualIntake(payload: { reporter_type: string; pasted_note?: string }): Promise<{ report_id: string; status: string }>` — `POST /intake/manual`, the non-chat "paste a note" submission path.
- All functions destructure `{ data }` from the Axios response and return it directly; no try/catch, so errors surface as rejected promises to callers (typically consumed via React Query mutations in the intake pages).

### frontend/src/api/reports.ts

Wraps single-report fetch/update, used by the reviewer's report detail page.

- `getReport(reportId: string): Promise<ReportDetail>` — `GET /reports/{reportId}`.
- `patchReport(reportId: string, payload: Record<string, unknown>): Promise<ReportDetail>` — `PATCH /reports/{reportId}`. The payload is intentionally untyped (`Record<string, unknown>`) rather than a partial `ReportDetail`, so it accepts arbitrary partial-update bodies without compile-time field checking — flexible but means typos in field names during edits won't be caught until runtime/by the backend.
- Same error-propagation pattern as the other modules (no local catch).

### frontend/src/api/reviewer.ts

Wraps the reviewer-specific queue and report-action endpoints (approve, request follow-up, mark duplicate).

- `getQueue(queue: string): Promise<{ queue: string; reports: ReportListItem[] }>` — `GET /reviewer/queues`, passing `queue` as a query param (`{ params: { queue } }`).
- `approveReport(reportId: string, reviewerNotes?: string)` — `POST /reports/{reportId}/approve` with body `{ reviewer_notes: reviewerNotes ?? null }`. No return type is declared (implicit `any` from `data`).
- `requestFollowup(reportId: string, missingField: string, questionText: string)` — `POST /reports/{reportId}/request-followup` with body `{ missing_field: missingField, question_text: questionText }`. Also untyped return.
- `markDuplicate(reportId: string, duplicateOfReportId: string)` — `POST /reports/{reportId}/mark-duplicate` with body `{ duplicate_of_report_id: duplicateOfReportId }`. Also untyped return.
- Observation: this file mixes fully-typed functions (`getQueue`) with three functions that have no explicit return type — inconsistent with the stricter typing used in `auth.ts`/`reports.ts`/`intake.ts` (aside from `getSession`).

## Shared Lib

### frontend/src/lib/auth-context.tsx

Provides the app's authentication state via React Context — the single source of truth for "who is logged in" that `roleGuard.tsx` and any page needing the current user consumes via `useAuth()`.

- `AuthContextValue = { user: User | null; loading: boolean; login: (email, password) => Promise<User>; logout: () => void }`.
- **Storage mechanism**: the JWT is stored under the `localStorage` key `"safesignal_token"` (same key `api/client.ts`'s interceptor reads). There is no cookie or in-memory-only storage — the raw token sits in `localStorage`, which is readable by any JS on the page (a standard XSS-exposure tradeoff worth flagging for a security-conscious maintainer, versus e.g. an httpOnly cookie).
- **Bootstrap/session restore**: on mount, a `useEffect` checks `localStorage` for a token; if absent, it sets `loading=false` immediately (no user). If present, it calls `authApi.me()` to validate the token and fetch the current user, populating `user` on success, or removing the stale token from `localStorage` on failure (via `.catch`), and always ends with `setLoading(false)` in `.finally`. Until this resolves, `loading` stays `true`, which `roleGuard.tsx` uses to render a loading state rather than prematurely redirecting to `/login`.
- **Login flow**: `login(email, password)` calls `authApi.login({ email, password })`, then synchronously stores `access_token` into `localStorage` and calls `setUser(loggedInUser)`, then returns the user (so a page can e.g. redirect based on `user.role` right after awaiting `login(...)`).
- **Logout flow**: `logout()` just removes the token from `localStorage` and sets `user` to `null` — purely client-side/local, no call to a backend `/auth/logout` endpoint (consistent with a stateless-JWT design where the backend has no session to invalidate).
- `useAuth()` throws if called outside an `<AuthProvider>`, guarding against accidental use before the provider is mounted (an easy-to-hit mistake given `main.tsx` wraps `AuthProvider` *inside* `BrowserRouter`, but still above `App`, so it's safe in practice).
- Observation: no token expiry/refresh logic exists at all — a stored JWT is trusted until an API call fails with it. Combined with `api/client.ts` having no response interceptor, an expired token could cause silent per-request 401s on various pages without redirecting the user back to `/login` (only the initial bootstrap `me()` call clears the token).

### frontend/src/lib/queryClient.ts

Provides the single, app-wide `QueryClient` instance for TanStack Query, exported for `main.tsx` to feed into `QueryClientProvider`.

- `defaultOptions.queries.retry: 1` — queries retry once on failure by default (rather than the TanStack default of 3), presumably to fail faster in a form-heavy/interactive app.
- `defaultOptions.queries.refetchOnWindowFocus: false` — disables the default refetch-on-tab-focus behavior, likely to avoid surprising refetches while a reviewer is mid-edit on a report.
- No `staleTime`, `gcTime`, or mutation defaults are configured — those fall back to TanStack Query's own defaults (`staleTime: 0`, meaning queries are considered stale immediately and will refetch on every mount unless a page opts into a longer `staleTime` itself).

### frontend/src/lib/roleGuard.tsx

A route-level guard component (`RoleGuard`) used as a wrapper `<Route>` in `App.tsx` to protect the entire `/reviewer/*` subtree.

- Reads `{ user, loading }` from `useAuth()`.
- Renders `<div className="p-8 text-center text-slate-500">Loading...</div>` while `loading` is true (avoids flashing a redirect before the session-restore effect in `AuthProvider` finishes).
- If not `loading` and `user` is `null`, renders `<Navigate to="/login" replace />`.
- If `user` exists but `user.role` is not in the `allowedRoles` prop (`UserRole[]`), renders `<Navigate to="/" replace />` (bounces unauthorized-but-authenticated users to the landing page rather than showing a 403 page).
- Otherwise renders `<Outlet />`, letting React Router render the matched nested route.
- This is purely a client-side/UI guard — it hides routes in the SPA but provides no actual security boundary; the real enforcement must happen (and, per `docs/code-explained` conventions elsewhere in this repo, presumably does happen) on the backend via the JWT's role claim. Worth noting for anyone assuming `RoleGuard` alone is sufficient protection.
- Currently used with `allowedRoles={["reviewer", "admin"]}` for the `/reviewer` route tree in `App.tsx`; not applied anywhere else, so the public intake/consent flow is entirely unauthenticated by design.

### frontend/src/lib/types.ts

The shared TypeScript type definitions mirroring the backend's Pydantic response/request schemas; imported throughout `api/`, `lib/`, and the route components. No runtime logic — pure type/interface declarations.

- `UserRole` — string union: `"patient" | "caregiver" | "healthcare_professional" | "reviewer" | "admin"`.
- `User` — `{ user_id, email, name, role: UserRole, organization: string | null, consent_status: string }`.
- `ChatMessage` — `{ message_id, sender: "user" | "agent" | "system", content, message_type: "text" | "question" | "disclaimer" | "emergency_warning", created_at }`.
- `ReportListItem` — the summary shape used in reviewer queue listings: `{ report_id, reporter_type, status, seriousness_flag: string | null, triage_categories: string[], completeness_score: number | null, completeness_band: string | null, created_at }`.
- `PatientOut` — de-identified/limited patient demographics: `{ initials, age, age_unit, sex, weight_kg, country, state, identifiable_patient_flag: boolean, ai_confidence: number | null }` (all fields except the boolean flag are nullable, reflecting that this data is AI-extracted and often incomplete).
- `ProductOut` — suspect/concomitant drug info: `{ product_id, product_name, dose, route, frequency, start_date, stop_date, lot_number, indication, suspect_flag: boolean, ai_confidence: number | null }`.
- `EventOut` — the adverse event itself: `{ event_id, event_term, event_description, event_start_date, event_end_date, outcome, hospitalized: boolean | null, seriousness_criteria: string[], ai_confidence: number | null }`.
- `FollowUpOut` — a follow-up question/response record: `{ followup_id, missing_field, question_asked, response_received, status, date_requested, date_completed }`.
- `ReportDetail extends ReportListItem` — the full report used on the reviewer detail page, adding `source_channel, original_text, duplicate_of_report_id, follow_up_required: boolean, generated_narrative, show_emergency_warning: boolean, reviewer_notes, updated_at, submitted_at, patient: PatientOut | null, products: ProductOut[], events: EventOut[], followups: FollowUpOut[], messages: ChatMessage[]`. This is the single largest/most composite type in the file, aggregating essentially the entire report aggregate (patient + products + events + followups + chat transcript) in one response shape.
- Every `*_confidence`/AI-derived field is consistently modeled as nullable, reflecting that extraction confidence may be absent when a field wasn't AI-populated.

## App Entry Points

### frontend/src/main.tsx

The actual DOM mount point and provider composition root.

- Calls `ReactDOM.createRoot(document.getElementById("root")!).render(...)` against the `#root` div declared in `index.html`.
- Wraps the tree in `<React.StrictMode>`.
- Provider nesting order (outermost to innermost): `QueryClientProvider client={queryClient}` → `BrowserRouter` → `AuthProvider` → `App`. Because `AuthProvider` is nested inside `BrowserRouter`, `useAuth()` calls anywhere in `App`'s route tree work correctly, and because `QueryClientProvider` is outermost, both routing and auth logic (and any component) can use `useQuery`/`useMutation`.
- Imports `./index.css` here (not in `App.tsx`), which is what pulls Tailwind's base/components/utilities layers into the bundle.

### frontend/src/App.tsx

Declares the full client-side route table using React Router v6's `<Routes>`/`<Route>` element-tree API (not the newer data-router/loader API).

- **Public routes** (no guard): `/` → `LandingPage`; `/login` → `LoginPage`; `/register` → `RegisterPage`; `/intake` → `IntakeStartPage`; `/intake/manual` → `IntakeManualFormPage`; `/intake/manual/:reportId/confirmation` → `SubmittedConfirmationPage`; `/intake/:sessionId/consent` → `ConsentPage`; `/intake/:sessionId/summary` → `SummaryPage`; `/intake/:sessionId` → `IntakeChatPage`.
- **Guarded subtree**: a route with no `path` wraps `<RoleGuard allowedRoles={["reviewer", "admin"]} />` as its `element`; nested inside it, `/reviewer` renders `DashboardLayout` as a layout route, with `index` → `QueuePage` and `reports/:reportId` → `ReportDetailPage` as its children (rendered into `DashboardLayout`'s `<Outlet />`). Only `reviewer`/`admin` roles can reach anything under `/reviewer`; everyone else (unauthenticated or wrong role) is redirected per `RoleGuard`'s logic described above.
- **Catch-all**: `path="*"` redirects (`<Navigate replace />`) to `/`.
- **Route-order/matching note**: `/intake/:sessionId` is declared *after* the more specific `/intake/manual`, `/intake/manual/:reportId/confirmation`, `/intake/:sessionId/consent`, and `/intake/:sessionId/summary` routes. React Router v6 actually ranks routes by specificity regardless of declaration order (unlike v5), so this ordering is stylistic/for-readability rather than functionally required — but it's still worth preserving since it makes the specific-before-generic intent explicit to readers.
- No `<Suspense>`/lazy-loading is used — all route components are eagerly imported at the top of the file, so route-based code-splitting isn't happening here.

### frontend/src/index.css

The only global stylesheet, three lines of Tailwind directives plus one small global rule: `@tailwind base; @tailwind components; @tailwind utilities;` followed by a `body { @apply bg-slate-50 text-slate-900; }` rule that sets the app-wide default background/text color via Tailwind's slate palette. No CSS resets, custom properties, or font-face declarations beyond what Tailwind's `base` layer provides.

### frontend/src/vite-env.d.ts

A single triple-slash reference, `/// <reference types="vite/client" />`, which is what makes `import.meta.env.VITE_API_BASE_URL` (used in `api/client.ts`) and other Vite client globals (`import.meta.hot`, asset imports, etc.) type-check under TypeScript. Standard Vite scaffolding, unmodified from the default template.

## Build & Tooling Config

### frontend/package.json

Declares the project as `"safesignal-frontend"`, `private: true`, ESM (`"type": "module"`).

**npm scripts**:
- `dev` — `vite` (dev server with HMR; this is also what the Docker `frontend` service runs, via `npm run dev -- --host 0.0.0.0` in `docker-compose.yml`, so the container is bind-accessible rather than localhost-only).
- `build` — `tsc -b && vite build` (type-checks/builds project references first via `tsc -b`, then bundles for production with Vite/Rollup; note there's no separate `lint` or `typecheck` script — `build` is the only script that would surface type errors).
- `preview` — `vite preview` (serves the production build locally for smoke-testing).

**Dependencies by purpose**:
- *Framework*: `react` ^18.3.1, `react-dom` ^18.3.1.
- *Data fetching/cache*: `@tanstack/react-query` ^5.62.0 (backs `lib/queryClient.ts` and presumably every page's data loading/mutations).
- *HTTP*: `axios` ^1.7.9 (used exclusively inside `api/client.ts`; no other HTTP library in the project).
- *Routing*: `react-router-dom` ^6.28.0 (powers `App.tsx`'s `<Routes>` tree, `lib/roleGuard.tsx`'s `<Navigate>`/`<Outlet>`, and `main.tsx`'s `<BrowserRouter>`).

**Dev dependencies by purpose**:
- *Types*: `@types/react` ^18.3.17, `@types/react-dom` ^18.3.5.
- *Build tooling*: `vite` ^6.0.5, `@vitejs/plugin-react` ^4.3.4 (enables JSX/Fast Refresh via Babel), `typescript` ^5.7.2.
- *Styling*: `tailwindcss` ^3.4.17, `postcss` ^8.4.49, `autoprefixer` ^10.4.20.

No test runner (Jest/Vitest/RTL), linter (ESLint), or formatter (Prettier) is declared anywhere in `package.json` — there is currently no automated frontend test or lint tooling configured at all, which is worth flagging for anyone assuming CI enforces frontend code quality.

### frontend/tsconfig.json

Single (non-project-referenced, despite `build`'s `tsc -b` invocation — see note below) TypeScript config covering all of `src`.

- `target: "ES2020"`, `lib: ["ES2020", "DOM", "DOM.Iterable"]` — modern-browser-only output, no legacy transpilation target.
- `module: "ESNext"`, `moduleResolution: "bundler"` — resolution matches Vite's own bundler semantics (supports extensionless/`.ts` imports the way Vite expects) rather than Node's classic resolution.
- `allowImportingTsExtensions: true` combined with `noEmit: true` — TypeScript is used purely for type-checking here; Vite (via esbuild) does the actual transpilation/bundling, so `tsc` never emits `.js` output.
- `isolatedModules: true` — enforces that every file can be transpiled independently (a bundler/esbuild requirement, catches things like `export { type Foo }` ambiguities).
- `jsx: "react-jsx"` — uses the React 17+ automatic JSX runtime (no need to `import React` in every `.tsx` file for JSX to work, though `main.tsx` still does an explicit `import React from "react"` for `React.StrictMode`).
- `strict: true` — full strict-mode type checking is on.
- `noUnusedLocals: false`, `noUnusedParameters: false` — explicitly *loosened* from the stricter Vite template defaults, meaning unused variables/parameters will not fail the build. This likely explains why `api/reviewer.ts` and `api/intake.ts::getSession` can leave return types/params slightly looser without tooling friction.
- **No path aliases** (`paths`/`baseUrl`) are configured — all imports across the codebase (e.g. `../lib/types`, `./client`) use plain relative paths; there is no `@/` or similar alias.
- `include: ["src"]` — only the `src` directory is type-checked; config files themselves (`vite.config.ts`, `tailwind.config.js`) are not covered by this `tsconfig.json` (Vite config typically has its own implicit checking via the Vite CLI/its own ambient types).

### frontend/vite.config.ts

Minimal Vite configuration.

- `plugins: [react()]` — enables the official React plugin (JSX transform + Fast Refresh) via `@vitejs/plugin-react`.
- `server.host: true` — binds the dev server to all network interfaces (`0.0.0.0`), not just `localhost`. This is what makes the dev server reachable from outside the Docker container despite this config-level setting alone (the `docker-compose.yml` command also passes `--host 0.0.0.0` explicitly, and the container port `5173` is published) — belt-and-suspenders for container accessibility.
- `server.port: 5173` — matches the port published in `docker-compose.yml` (`"5173:5173"`) and the port `EXPOSE`d in the `Dockerfile`.
- **No proxy config** (`server.proxy`) is set up — the frontend dev server does not proxy `/api` calls to the backend; instead, `api/client.ts` talks directly cross-origin to whatever `VITE_API_BASE_URL` points at (`http://localhost:8000/api/v1` by default), relying on the backend's CORS configuration to allow it, rather than same-origin proxying.
- No `resolve.alias`, `build.outDir`, or other overrides — everything else is Vite's defaults.

### frontend/tailwind.config.js

- `content: ["./index.html", "./src/**/*.{ts,tsx}"]` — Tailwind's JIT scanner covers the HTML shell plus all TypeScript/TSX source files; nothing outside `src` (e.g. no `.mdx` or story files) is scanned.
- `theme.extend: {}` — completely empty; **no custom theme tokens** (colors, spacing, fonts, breakpoints) have been added. The app relies entirely on Tailwind's stock default palette/scale (e.g. the `slate` colors used in `index.css` and `roleGuard.tsx` are plain Tailwind defaults, not a custom brand palette). Worth flagging for anyone expecting a design-system layer here — there isn't one yet.
- `plugins: []` — none of Tailwind's official plugins (`@tailwindcss/forms`, `@tailwindcss/typography`, etc.) are installed/enabled.

### frontend/postcss.config.js

Bare-minimum PostCSS pipeline: `plugins: { tailwindcss: {}, autoprefixer: {} }`, i.e. Tailwind's own PostCSS transform followed by Autoprefixer for vendor-prefixing. No other PostCSS plugins (e.g. `postcss-import`, `postcss-nesting`) are configured.

### frontend/index.html

The single static HTML shell Vite serves and injects the bundle into.

- `<title>SafeSignal AI</title>` — static page title (no per-route title updates are wired up anywhere in the reviewed files; that would need to happen inside individual route components if desired).
- `<meta name="viewport" content="width=device-width, initial-scale=1.0" />` — standard responsive-viewport meta tag.
- `<div id="root"></div>` — the mount point `main.tsx` targets via `document.getElementById("root")`.
- `<script type="module" src="/src/main.tsx"></script>` — loads the entry module directly (Vite's dev-server rewrites/transforms this on the fly; the production build replaces it with the hashed bundle reference during `vite build`).
- No favicon `<link>`, no meta description/OG tags — minimal scaffolding, effectively the default Vite React-TS template shell with only the `<title>` customized.

### frontend/Dockerfile

Builds the frontend's dev-mode container image (this repo doesn't appear to have a separate production/multi-stage Dockerfile for the frontend — this one image is used for local/dev via `docker-compose.yml`).

- `FROM node:20-slim` — Node 20 on a slim Debian base.
- `WORKDIR /app`.
- `COPY package.json ./` then `RUN npm install` — **note**: only `package.json` is copied before `npm install`, not `package-lock.json`. Since no lockfile is copied in, `npm install` will resolve dependency versions fresh against the registry at build time (within the `^`-range constraints in `package.json`) rather than reproducing an exact locked dependency tree, which risks non-reproducible builds/version drift between environments if a transitive dependency publishes a new version. (If a `package-lock.json` exists in the repo, copying it in and using `npm ci` instead would be the more reproducible pattern.)
- `COPY . .` — copies the rest of the source in (largely superseded at runtime by the `docker-compose.yml` bind mount of `./frontend:/app`, which overlays the container's `/app` with the host source for hot-reload during `dev`).
- `EXPOSE 5173` — documents the dev server's port (actual publishing happens via `docker-compose.yml`'s `ports:` mapping).
- `CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]` — default command runs the Vite dev server bound to all interfaces; this is a dev-only image (no production build/`nginx`-serve stage), consistent with `docker-compose.yml`'s override to the same effective command.
