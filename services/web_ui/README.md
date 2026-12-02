# Idea Studio — Step 4 web UI

Mussa owns this React/TypeScript client. It uses plain CSS and native controls;
there is no new component framework. Backend contracts remain Python/Pydantic.
Step 3 is merged on main (PRs #18, #20 and merge record #21). Step 4 introduces
the interface. Step 5 UI integration is implemented locally; real-model E2E is
NOT VERIFIED. Step 6 live AgenticOps remains pending. See the
[Step 5 record](../../docs/STEP5.md) for exact backend topology and limitations.
Read [the integration and handoff record](../../docs/UI_INTEGRATION.md) before
wiring additional endpoints. The user's follow-up authorized an authenticated
M1 evidence-search route reusing M6 contracts. No generation, model or verdict
algorithm is implemented by the interface.

## Run

Use Node 24 LTS and pnpm 11.25.0. From this directory:

```text
pnpm install --frozen-lockfile
pnpm dev
```

Open http://127.0.0.1:5173 . For real actions, start the existing gateway/profile
and evidence stack using the repository's Compose instructions. The dev server
proxies `/api` to `http://127.0.0.1:8000`; optional **server-only**
`GATEWAY_PROXY_TARGET` changes that destination. Internal service addresses and
credentials must never use Vite's `VITE_` client environment variables.

`public/config.js` contains only a same-origin public `/api` prefix. External
runtime API origins are rejected before sending credentials. A production host
must serve the built assets, rewrite application routes to `index.html` and
reverse proxy `/api` to M1 with TLS. Vite preview is a local build check, not a
production deployment. Containers/Kubernetes/Jenkins web deployment is Step 7.

Register a development account, sign in and save a profile to use real actions.
The backend issues opaque bearer sessions. Tokens remain in React memory;
refreshing the page requires signing in again. Logout revokes the session;
expiry/401 clears client state. Only theme/density preferences use localStorage.
There is no session refresh, password reset or email verification endpoint.

Registration requires 8–128 characters including a special character such as
$, @, # or &. Skills require 5–20 selections; interests allow up to 30. Both
fields have grouped searchable suggestions, removable bubbles and custom
entries saved only to that student's profile, never the shared suggestion list.
Existing accounts and legacy profiles remain accessible.

The live evidence library searches the retained corpus through M1 with source,
niche, publication-since and result-limit filters. Exact excerpts retain their
URLs/citation IDs and retrieval dates. Individual publication dates are not
returned by this API and are not invented.

The landing page's **Explore a labeled demo** opens `?mode=demo`. This is always
explicit, never a fallback after failure. All samples are `ui-preview.v1`, in
`src/fixtures/preview.ts`. Demo mode blocks the shared API client before fetch;
save/approval/challenge examples have no server effect. Exit demo to use a live
account. Real M7 citations are still available inside the live niche explorer.

## Check

```text
pnpm typecheck
pnpm lint
pnpm test
pnpm build
pnpm exec playwright install chromium
pnpm test:e2e
```

Set `UI_LIVE_API=1` to include the real gateway browser test. Use a disposable
local development stack: it registers a unique `ui-e2e-<uuid>@example.com`
account, writes a profile and draft/text versions, then tests persistence and
logout. It never runs generation, evidence search, a paid action or a real
verdict. Its after-test cleanup invokes the project's Python/SQLAlchemy to
remove only that exact generated account and its records. Supply a local
`TEST_DATABASE_URL` or the existing root `.env`; optional `UI_TEST_PYTHON`
selects the project Python. Never reset whole tables or volumes. Live API checks are
opt-in and do not claim that the current synthetic Step 2 workflow is AI-ready.

Browser tests cover 18 routes × dark/light × 360/768/1024/1440 widths, plus
keyboard dialogs, theme persistence/system changes, reduced-motion preference,
preview interactions, network failure and a separate real API journey. Axe
checks run at 360/1440 in both themes. This is automated coverage, not a claim
of a complete manual WCAG certification or cross-browser/device certification.
Screenshots use only synthetic/empty screens and go to ignored
`output/step4/screenshots/`; generated builds/reports/dependencies stay out of
Git. Browser traces/videos and automatic error-page snapshots are disabled to
avoid recording entered credentials. Tests use disposable credentials only.

## Design and implementation

The "Evidence Intelligence Studio" uses navy surfaces, mint actions and violet
preview states, with deliberate light-mode equivalents. Token definitions,
type scale, 4/8px spacing, radii, focus rings and reduced-motion rules live in
`src/styles/global.css`. Charts include text alternatives, every outcome has
a text label, tables scroll within a focusable region, and native dialogs
provide Escape, focus containment and restored focus. Verdict tabs support
Arrow/Home/End navigation. Mobile navigation replaces the desktop sidebar.
Theme selection supports light/dark/system; the synchronous initialization
script avoids a flash of the opposite theme. No external fonts/images/trackers
are loaded. Diagrams and icons are repo-native CSS/SVG.

`app/` owns routing, memory session, theme and shell. `features/` owns screens,
`components/` owns primitives and provenance displays, `services/` validates
runtime responses with Zod, `config/` declares readiness, `fixtures/` contains
presentation-only examples, and `tests/` plus `e2e/` verify boundaries/flows.
Canonical API shapes are not renamed to match decorative UI terminology.
Missing future outputs show dashes/unintegrated states rather than fake scores.

Human teammate approval and protected GitHub CI/review remain separate from
local AI-assisted implementation and verification. See the existing project
AI/progress log for the current publication checkpoint.
