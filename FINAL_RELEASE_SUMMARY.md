# ScopePilot — Final Release Summary

## Product and problem

ScopePilot helps freelancers and delivery teams turn ambiguous client requests into editable, evidence-backed project briefs. Its dependency intelligence highlights how unresolved client decisions may potentially affect downstream components before work is committed.

## Implemented features

- Requirement analysis with confirmed, unclear and missing classifications; filters and source evidence.
- EvidenceGuard exact quotation checks and heuristic conflict warnings; matching text does not prove interpretation.
- ImpactGraph interactive directed dependencies, inspector, ranked questions and accessible text summary.
- ClarifyLoop answer history, live reanalysis integration and explicitly reviewed manual demo resolution; original evidence and edited briefs are preserved for review.
- ScopeTwin hypothetical scenario creation, graph editing, impact comparison and application as a new version. Assumptions remain unconfirmed.
- ScopeGate deterministic weighted readiness dimensions, blockers, recommendations and requirement-linked owner-suggested or source-backed client-confirmed criteria.
- ScopeLock expiring version-bound review links, approvals, revision requests, revocation and approved baselines.
- Saved versioned projects, comparison and historical decision reopening; editable brief, checklist, copy controls and Markdown export. Demo data is labelled.
- Gemini, OpenAI and ASI:One adapters, with opt-in availability fallback. Live provider availability is not established.

## Three Round 3 commitments

1. **ScopeTwin** models user-authored alternatives independently of a saved project. Direct and indirect reachable impacts are calculated from explicit edges; applying a scenario makes a new version without confirming assumptions.
2. **ScopeGate** combines requirement completeness (30%), evidence coverage (20%), decision resolution (20%), client-confirmed acceptance coverage (20%) and dependency risk (10%). The result is a heuristic, not a probability.
3. **ScopeLock** shares a specific saved snapshot with a bearer review capability. A current version with confirmed requirements, no open questions and approvals for all requirements can become a baseline through an active review link.

## Technical architecture

React, TypeScript, Vite, Tailwind, Lucide and React Flow provide the frontend. FastAPI, Pydantic, NetworkX, SQLAlchemy and Alembic provide API, validation, graph calculations and persistence. SQLite supports local development; PostgreSQL supports production. A multi-stage Docker image serves the built frontend and API on one origin. Owner access uses an HttpOnly capability cookie; review links use separate expiring tokens. Snapshots are append-only through the application API, with optimistic concurrency checks.

Question priority is `2 × criticality + min(5, unique reachable affected components)`, with criticality 1–3. Traversal follows directed edges and avoids double counting.

## Release reference and ASI timeout

Latest application commit: `00dde5c0525092a0be715d89645f1f723c2424c2` on `round3/development`. ASI uses `ASI_TIMEOUT_SECONDS` (default 90 seconds, maximum 300); Gemini and OpenAI retain `AI_TIMEOUT_SECONDS`. This is an SDK HTTP operation timeout, not an overall deadline. SDK retries are disabled; a bounded 5xx retry and optional fallback can increase elapsed time.

On 16 December 2026, application commit `00dde5c` was deployed on Render. Live ASI analysis returned HTTP 200, and a valid clarification returned HTTP 200 after the timeout fix. The exact cause of the earlier timeout remains unconfirmed. Automated provider tests were mocked.

## Recorded verification

- Latest backend suite after the timeout change: 91 passed, 2 PostgreSQL tests skipped because a test database was not configured. Earlier, 92 passed with disposable PostgreSQL enabled. Provider tests were mocked.
- Frontend TypeScript and production build passed; 4 frontend tests passed. Windows clean clone completed frontend installation/build and backend installation/migrations; 5 API contract tests passed in the clone.
- Combined Docker image built and started, serving the frontend and health endpoint.
- Demo browser checks covered evidence, scenario comparison/application, manual clarification, readiness, approvals, baseline, version comparison/reopening, restoration and Markdown export. A separate browser could review but was denied owner history; revision request and revocation were checked.
- Harmless HTML-shaped text appeared literally without an `img[onerror]` element in tested requirement, scenario, acceptance criterion and reviewer-comment displays. This is not a complete security audit.
- Eight primary screens showed no page-level horizontal overflow at 375px in an earlier check. Keyboard activation of New Analysis was observed; comprehensive accessibility and focus visibility remain unverified.

## Limitations and roadmap

Production Gemini generation was reported unavailable. The ASI timeout fix was verified with one live valid clarification; fallback behavior and broader provider reliability remain unverified. The demo does not perform live AI analysis. Evidence and conflict checks are not semantic guarantees. Browser-bound owner access has no recovery or cross-device account system; review links are transferable bearer secrets. Per-process limits are not a shared edge defense. Historical decisions require manual review of related requirements and the brief.

Short term: verify an authorized live provider, finish keyboard/focus and cross-browser security testing, configure trusted edge limiting, and complete production acceptance checks. Long term: explore account recovery, richer collaboration, stronger audit workflows and expanded accessibility/security automation. These are proposals, not completed features.

Implementation was developed with AI assistance and reviewed through the documented tests; results do not guarantee correctness. See README.md and ROUND3_PROGRESS.md for setup and detailed evidence.


## Production verification — 16 December 2026

The team reported the following results for deployed application commit `00dde5c`:

- Live ASI:One analysis returned HTTP 200. ClarifyLoop kept ambiguous answers unresolved, and valid clarification returned HTTP 200 after the 90-second timeout fix.
- ScopeGate readiness changed from 22/100 to 32/100. ScopeTwin saved and compared two independent scenarios.
- ScopeLock recorded a client approval and a revision request, and blocked premature baseline approval. Version history displayed saved versions 1 and 2.

These results do not establish full baseline approval, structural scenario changes, complete security coverage or production fallback reliability. Those remain outstanding production checks.
