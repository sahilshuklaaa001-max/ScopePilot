# Round 3 progress

## Milestone 0 — development environment

- Created `round3/development` in an isolated worktree from fetched `origin/codex/integration` at `4dc0f32`.
- Round 2 branches and worktrees remain separate. No remote push or deployment is authorized.
- Baseline audit: 47 backend tests and frontend production build passed before this branch was created.

## Milestone 1 — in progress: persistent project architecture

Implement owner-authorized projects, transactional immutable version snapshots, optimistic concurrency, SQLite local support and PostgreSQL-compatible migrations. Follow with ScopeLock, ScopeGate and ScopeTwin.

- Added capability-token generation, hashing and constant-time verification helpers; focused test passed (1 test).
- Added SQLAlchemy project and append-only version tables, Alembic migration, hashed owner capabilities in HTTP-only scoped cookies, transactional optimistic version compare-and-swap endpoints, and SQLite tests for ownership, immutable versions and concurrent saves.
- Added explicit project saving and restoration of the latest project in the same browser. Browser testing saved a demo, edited its brief and checklist, saved a second version, and restored those edits after refresh. The UI warns about unsaved changes.
- Verification: 50 backend tests passed (one pytest cache-permission warning); frontend TypeScript and production build passed. Browser restoration was tested with an isolated local SQLite database; no real AI provider was used.
- Question labels are persisted with each new snapshot so clarification history remains readable after restoration; legacy snapshots default to an empty label map.
- Project snapshots also preserve the current request draft separately from the immutable original request; older snapshots restore the original request as the draft. Unsaved changes still require an explicit save.
- Added browser-local saved-project selection and read-only version history. Browser testing created a second demo, reopened the first, inspected version 1 and verified that its version 2 brief and checklist were intact. Only project identifiers are stored in browser storage; owner capabilities stay in HTTP-only cookies.
- Updated the Docker image to include and run migrations and the Render configuration to require a database URL. The image built and passed a disposable local startup, migration, health and project create/read smoke test; no deployment was attempted.
- Still incomplete: cross-site cookie testing and production deployment verification. Cookie-based ownership currently ties access to the browser; a secure recovery or transfer mechanism needs design. A draft with no analysis cannot yet be saved. Do not treat this milestone as complete.
- Local database setup: configure `DATABASE_URL`, then run `python -m alembic upgrade head` from `backend`; local HTTP also requires `COOKIE_SECURE=false`. Production cookies require HTTPS and `COOKIE_SECURE=true`.

## Milestone 2 — in progress: ScopeLock

- Added a migration and version-bound, expiring reviewer capabilities, storing only token hashes. Reviewers can approve confirmed requirements or request revisions; repeated identical actions are idempotent and stale versions reject new actions. Owners can revoke links and record an immutable baseline after all requirements are confirmed and approved with no open questions.
- Added owner and reviewer interfaces. An isolated browser test created a demo link, approved a confirmed requirement, requested a revision for an unclear requirement, verified the recorded actions, and revoked the link. One disposable local test link was displayed during testing and was immediately revoked; no API key was involved.
- Verification: 52 backend tests passed, including concurrent duplicate actions, expiry, revocation, stale approvals and baseline guards; frontend TypeScript and production build passed. Only SQLite was tested.
- Added owner-visible baseline metadata, version comparisons including evidence and graph changes, and historical decision reopening as a new optimistic version. Reopening preserves existing requirements, evidence and edited brief, restores recorded historical paths, recalculates priorities, and warns that related scope still needs manual review. A browser test verified comparison; backend tests cover reopening, duplicate/cyclic paths, immutable prior versions and ID conflicts.
- Browser testing also reopened a previously resolved demo decision from an earlier snapshot, recorded a revised answer and explicitly revised the selected requirement while retaining both earlier and newer evidence. Remaining: stronger review security/concurrency testing and PostgreSQL verification. See `docs/SCOPELOCK_API.md`.

## Milestone 3 — ScopeGate in progress

- Added a deterministic weighted readiness engine and dashboard with completeness, evidence, decision resolution, acceptance criteria and dependency-risk dimensions. Empty or unidentified data scores zero where appropriate; graph priority is recalculated and the score is explicitly labelled a heuristic, not a probability.
- Added requirement-linked owner-suggested and client-confirmed acceptance criteria. Confirmed claims require exact source quotations, with an explicit warning that quotation matches do not prove correct interpretation. Criteria persist in versioned project snapshots and are included in comparisons.
- Tests cover fixed scoring, empty projects, recalculation, forged evidence and orphaned criteria. The complete backend suite passed 57 tests; frontend type checking and the production build passed. Browser testing displayed the demo score, added a suggested criterion, saved it and restored it after refresh. See `docs/SCOPEGATE.md` for weights and limits.
- Remaining: broader end-to-end and PostgreSQL testing.

## Milestone 4 — ScopeTwin in progress

- Added independent, immutable scenarios based on saved project versions. Users explicitly edit potential components and directed relationships, document assumptions, compare modeled impacts and apply a scenario only as a new version. Application preserves evidence, classifications, clarification history and edited briefs, and keeps assumptions visibly hypothetical.
- The service checks owner access, graph references and duplicate edges, handles cycles and disconnected components, reports direct and indirect reachable components, compares alternatives and recalculates existing priority and ScopeGate dependency scores.
- The full backend suite passed 60 tests, including scenario isolation, cycles, duplicate edges, invalid references, comparison, authorization, stale and concurrent application. Frontend type checking and the build passed. Browser testing created a demo scenario with a potential invoice component and relationship, saved and applied it, verified ImpactGraph priority recalculation, and confirmed that the edited brief and checklist remained intact.
- Remaining: broader scenario comparison and responsive browser tests, PostgreSQL concurrency, integrated judge workflow, and final reliability work. The frontend build currently reports a bundle-size warning.

## Milestone 5 — reliability in progress

- Added a 2 MiB default request-body limit, including streamed bodies, and a configurable per-process, per-network-peer limit for analysis and clarification. Errors retain CORS headers and report safe messages and `Retry-After` where applicable. This is not distributed and may group users behind a proxy; production needs an appropriate trusted edge limiter.
- Disabled Gemini and OpenAI SDK automatic retries so quota errors are not retried invisibly. ScopePilot retries transient 5xx failures once with a bounded delay and reports timeouts and provider errors without provider details or credentials.
- The complete backend suite passed 67 tests, including streaming size limits, rate-limit responses, CORS, quota behavior, bounded transient retries and safe error messages. Tests used mocked providers; no live AI call was made.
- Remaining: comprehensive error/retry browser checks, distributed rate limiting before production, broader request/graph limits, responsive review, PostgreSQL verification and the integrated demo journey.

## Milestone 6 — integrated demo in progress

- Added an explicit manual demo resolution flow. A person selects the recorded answer and requirement and attests to the match; no AI inference is claimed. Revising a previously confirmed requirement requires an additional acknowledgment, preserves earlier evidence and warns about possible contradictions.
- Added a project-journey guide and a brief-page indicator for an approved saved baseline. Unsaved changes are explicitly excluded from that approval.
- Browser testing followed an isolated demo through recorded answers, two manual resolutions, an edited brief, a version-bound review of all four requirements, and creation of an approved baseline. The brief identified the approved saved version and warned that later unsaved edits were excluded. A separate demo verified reopening a historical decision and explicitly recording a revised answer with both prior and new evidence. The demo review link was revoked after the test.
- Four focused frontend tests passed for manual resolution and preservation, and the complete backend suite passed 67 tests. The frontend build passed with a bundle-size warning. No live AI was used in these demo tests.
- Remaining: complete cross-module journey in one browser session including ScopeTwin and ScopeGate, responsive and failure/retry checks, PostgreSQL testing and final deployment-readiness review.

## Open risks

- Real AI provider availability and quotas require continued verification.
- Production PostgreSQL behavior and review-link security require explicit tests before deployment.
- Reopening relies on a historical snapshot that contains the question. Related requirement classification is not inferred and requires manual review.

## Latest verification

- A disposable local PostgreSQL container passed migrations, owner access, concurrent duplicate review actions, concurrent scenario application, stale-review rejection and revocation (1 integration test).
- The backend Docker image built, and a disposable local container passed startup migration, health, and project create/read checks.
- At a 375-pixel viewport, overview, ScopeTwin, ScopeGate, ImpactGraph and Project Brief showed no page-level horizontal overflow. A controlled outage preserved an edited brief and retry succeeded; the connection error is now clearer.
- Fixed checklist reset and flagged missing confirmed acceptance criteria as readiness blockers. Deferred ImpactGraph loading removed the frontend bundle-size warning. The full backend suite passed 67 tests, four focused frontend tests passed, and the production build passed before this documentation update.
- Remaining: production-host and cross-site cookie verification, broader security and integration review, and a complete cross-module journey in one session. No deployment or push was performed.

## Focused integration checkpoint

- In one isolated browser workspace, verified sample evidence, two ScopeTwin alternatives and comparison, scenario application, ScopeGate recalculation and criteria, manual demo clarifications, four reviewer approvals, baseline creation, refresh restoration, and Markdown export. The downloaded file contained the edited brief; the disposable review link was revoked.
- Fixed reviewer visibility of applied scenario assumptions, which are explicitly labelled hypothetical. Verified basic cross-project authorization, duplicate actions, expired and revoked links through backend tests.
- Backend: 68 passed, 1 skipped (opt-in PostgreSQL test not configured for this run). Frontend: production build and four focused tests passed. Earlier disposable PostgreSQL integration and Docker startup checks passed as recorded above. No live AI, deployment or push was used for this checkpoint.
- Remaining production work includes cross-site cookie and hosting verification, broader security review and an appropriate trusted edge rate limit. Goal remains paused.

## Same-origin deployment preparation

- Added a root multi-stage Dockerfile that builds the React app and serves it from FastAPI, with relative frontend API URLs. The Render Docker build context must be the repository root, with `./Dockerfile`; set `CORS_ORIGINS` to the combined service HTTPS origin, `COOKIE_SECURE=true`, and `COOKIE_SAMESITE=lax`.
- Local combined image built and ran. Root and direct frontend route returned 200, health returned ok, and an unknown API route returned 404. Browser testing on localhost verified demo project save and refresh restoration, version history, a review link and an approval. Secure-cookie behavior over HTTPS and actual Neon connectivity were not tested locally.
- Twenty-one focused tests passed, covering static routing, secure SameSite cookies, preservation of PostgreSQL TLS URL options, project authorization, review links and reliability. The previously recorded disposable PostgreSQL migration/concurrency test remains relevant; no production credentials were used.
- Existing browser owner cookies and local project identifiers are origin-bound and cannot automatically migrate from the old separate frontend origin. No deployment or push was performed.

## Round 3 interface improvement checkpoint

- ScopeTwin now has compact expandable component and advanced relationship editors, a React Flow preview of existing directed scenario relationships, and a responsive side-by-side comparison. Its colors distinguish added and modified nodes; removed components are listed separately. Assumptions remain hypothetical.
- ScopeGate shows the returned readiness score and five weighted dimensions with expandable explanations. A requirement-grounded owner-suggested draft can be refined into a measurable criterion; it is not client-confirmed and does not call AI. ScopeLock shows review counts and asks for confirmation before revoking a link or approving a baseline.
- Verification: TypeScript and production build passed; four demo resolution tests passed. Desktop browser inspection covered ScopeTwin, ScopeGate and ScopeLock on a restored demo project; a 390px ScopeGate viewport was visually inspected with the navigation open. This was not a complete new demo journey or a comprehensive mobile/keyboard test. The production build warns that the main bundle exceeds 500 kB after adding the React Flow preview.
- Remaining: complete workspace onboarding and meaningful project names, richer affected-node visualization and guided scenario creation, actionable readiness navigation, full review/version interface polish, cross-module visual consistency and end-to-end desktop/mobile regression. No backend behavior, deployment or remote branch was changed; Goal remains paused.

## Commercial interface refinement

- Compact workspace controls display accessible saved project titles when the browser can open them, with ID fallbacks. The demo action is prominently labelled. ScopeTwin places its dependency graph before scenario editing, highlights reachable impacts, retains added/modified/removed distinctions, and collapses advanced editors. Scenario comparison uses responsive columns.
- ScopeGate uses the backend score for its circular indicator, shows all weighted dimensions and explanations, and offers structured blockers, recommendations and module navigation. ScopeLock adds baseline cards, a review activity timeline, reviewer approval progress and contextual guidance. Version changes are grouped in responsive cards. ScopeTwin is loaded on demand, eliminating the prior build chunk warning.
- Verification: frontend TypeScript and production build passed without a size warning; all four existing frontend tests passed. Browser demo: created a workspace, inspected evidence, created/compared two scenarios, applied one, recorded answers and manually resolved one demo decision, checked readiness, created a private review and recorded an approval, restored the project and inspected the brief. The test review was revoked. ScopeGate at a 375px viewport showed no page-level overflow. Desktop screenshots were inspected in the browser but not saved as artifacts.
- Limits: the browser run did not complete every remaining decision, baseline approval or Markdown export, and mobile was not exhaustively reviewed across every section. Scenario graph positions use a simple grid; removed components are listed rather than rendered as ghost nodes. Production was not changed or deployed; the Goal remains paused.

## Production readiness checkpoint

- Production HTTPS cold start completed. In an isolated browser, a disposable demo project was created, saved and restored after refresh; a temporary review link opened the reviewer page and was revoked. A separate reviewer browser session and a full end-to-end journey were not tested.
- Frontend TypeScript and production build passed; four frontend tests passed. npm audit --omit=dev reported zero vulnerabilities. The existing in-process rate limiter covers AI endpoints only and is not a shared edge limit; broader security and abuse resistance remain unverified.
- Backend regression suite and independent security checks remain pending while local backend dependencies are being installed; Docker daemon was unavailable. No vulnerability fixes or AI provider changes were made. Goal remains paused; nothing pushed or deployed.
- Follow-up: after installing the existing dependencies in an ignored local virtual environment, the full backend suite passed: 72 passed, 1 skipped (PostgreSQL integration not configured). Independent adversarial tests and the complete browser journey are still outstanding.

## Independent security checkpoint

- Reproduced and fixed baseline creation from a revoked review link after approval; new baselines now require a non-revoked, unexpired link after the project lock. Existing baseline snapshots remain untouched.
- Two independent SQLite tests exercised cross-project version and baseline access, reviewer versus owner capabilities, revoked and expired review links, unauthorized baseline attempts, cookie-origin rejection, invalid version input, SQL-shaped and script-shaped text preservation, concurrent duplicate saves, and baseline snapshot preservation. Focused independent and existing security/reliability checks: 21 passed. Text preservation does not constitute a browser XSS test.
- pip-audit against backend production requirements reported no known vulnerabilities. PostgreSQL verification could not be repeated: Docker Desktop's Linux daemon was unavailable. Rate limiting remains per-process and restricted to AI endpoints; a trusted edge limiter and independent browser XSS testing remain outstanding. No public security testing, push, deployment or provider changes occurred.

## Focused abuse protection checkpoint

- Added separate per-process limits of 60 requests per minute per socket peer for project creation, review-link creation and reviewer actions, with 429 and Retry-After responses. Focused reliability and security tests passed: 12. This is not a shared or proxy-aware edge limit and can group users behind a proxy; trusted edge protection remains needed.
- PostgreSQL container testing was blocked because Docker Desktop's Linux daemon was unavailable. Browser XSS verification, the full integrated journey, and desktop/mobile checks were not completed in this checkpoint. No AI provider changes, push or deployment were made.

## PostgreSQL verification follow-up

- Started a disposable localhost-only PostgreSQL 16 container, ran the existing integration test successfully (1 passed), and stopped the container. The test covers migrations, project persistence, version history, concurrent scenario application, duplicate review actions and revocation; it does not independently establish approved-baseline integrity on PostgreSQL.
- Focused backend security/reliability suite: 12 passed, 1 PostgreSQL test skipped in the separate SQLite run. Frontend TypeScript/production build and four frontend tests passed. Existing per-peer 60/minute limits may group users behind a proxy and are not a shared edge limit.
- Browser XSS verification, complete end-to-end journey and full desktop/mobile checks were not completed in this checkpoint. No provider integration, push or deployment changes were made.

## Browser journey and baseline verification

- In a disposable local SQLite workspace, browser-tested demo project creation, evidence, ImpactGraph, two scenarios and comparison, scenario application, both manual demo clarifications, readiness and owner-suggested criteria, four reviewer approvals, baseline creation, review revocation, version comparison, historical decision reopening, refresh restoration and edited Markdown download. The downloaded file contained the edited text. Hypothetical assumptions remained visibly labelled. The reviewer used the same browser session; revision requests were not tested in this run.
- Added and passed a PostgreSQL test confirming an approved baseline still points to the original snapshot after a later version is saved (1 passed); disposable container stopped. At 375px, the brief page had no page-level horizontal overflow. Other modules and untrusted text rendering were not comprehensively tested at desktop/mobile widths; no XSS safety conclusion is claimed. No provider changes, deployment or push.

## Reviewer isolation and mobile checkpoint

- Created a disposable review in the in-app browser and opened it in a separate Brave browser. The reviewer could view the shared version, and a direct request from that browser to owner version history returned 404. A revision request appeared in the owner's activity with the supplied text and one revision request. Revocation was submitted and confirmed in the UI.
- A harmless image/onerror-shaped reviewer comment appeared literally in the owner UI, with no corresponding img[onerror] element. Requirements, scenario descriptions and acceptance criteria were not tested with untrusted fixtures; this is not a general XSS verification.
- At a 375px viewport, Overview, Requirements, ImpactGraph, ClarifyLoop, ScopeTwin, ScopeGate, ScopeLock and Project Brief showed no page-level horizontal overflow. New Analysis navigation and full keyboard/accessibility behavior were not conclusively verified. No application code was changed; no regression tests were rerun.


## Provider investigation checkpoint

- The production unavailable message indicates the existing 5xx classification; current upstream cause remains unverified. Earlier minimal Gemini calls returned 503; no new billable provider calls were made.
- Added explicit 400/404 classifications and opt-in cross-provider fallback for timeout, 429 and 5xx only. Fallback is disabled by default; no demo substitution. Backend tests: 84 passed, 2 skipped; focused provider/reliability/hardening tests: 39 passed. All provider tests were mocked. ASI:One API compatibility is documented but not implemented or tested. No push or deployment.


## ASI:One adapter

- Added ASI as an optional primary or fallback provider using the OpenAI-compatible endpoint and separate server-side key/model. Existing schema and deterministic evidence processing remain in use. No live API requests were made. Backend tests: 90 passed, 2 skipped; ASI compatibility and account entitlement remain unverified.

## Release verification checkpoint

- Full backend suite with disposable PostgreSQL: 92 passed. Frontend production build and 4 tests passed. A local clean clone completed npm ci and frontend build; clean-clone backend installation was initiated but not confirmed in this checkpoint. Combined Docker image built, started, served `/` (200) and `/health` (ok). New Analysis was keyboard-activated with Enter.
- Common tracked credential-pattern scan returned no matches. Browser untrusted-text fixtures for requirements, scenarios and criteria and comprehensive keyboard accessibility remain outstanding. No live AI calls, push or deployment.

## Clean-clone and browser fixture follow-up

- Windows clean clone: backend virtual environment, dependencies and Alembic migrations completed; 5 API contract tests passed. Linux setup was not independently tested.
- Harmless HTML-shaped strings were displayed literally without an img/onerror element in requirement, scenario and acceptance-criterion views; reviewer comment had been checked previously. These checks do not prove general XSS safety.
- New Analysis keyboard activation was verified in the preceding checkpoint. A further keyboard/focus check timed out in the browser control; full focus visibility and accessible-label coverage remain outstanding. No application code was changed.


## ASI timeout release update

- Application commit `00dde5c0525092a0be715d89645f1f723c2424c2` adds `ASI_TIMEOUT_SECONDS` (default 90, maximum 300). The SDK operation timeout is not a total deadline; SDK retries remain disabled, with one bounded 5xx retry and optional fallback.
- Latest tests: backend 91 passed, 2 PostgreSQL tests skipped; frontend build and 4 tests passed. Provider tests were mocked. Production previously returned ASI 200 responses followed by a clarification timeout; at that checkpoint the fix had not yet been deployed or live verified; see the later production update below.


## Production verification — 16 December 2026

- Team-reported verification: application commit `00dde5c` deployed on Render. ASI:One live analysis returned HTTP 200. ClarifyLoop did not falsely resolve ambiguous answers; valid clarification returned HTTP 200 after the 90-second timeout fix.
- ScopeGate readiness increased from 22/100 to 32/100. ScopeTwin saved and compared two independent scenarios. ScopeLock recorded an approval and a revision request and blocked premature baseline approval. Saved versions 1 and 2 appeared in version history.
- Full production baseline approval, structural scenario changes, complete security coverage and provider fallback were not established by these results. Automated provider tests remain mocked.
