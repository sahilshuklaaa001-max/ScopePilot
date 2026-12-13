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
- Still incomplete: project selection/version history UI, preservation of unsaved request drafts, PostgreSQL verification, deployment configuration and documentation. Cookie-based ownership currently ties access to the browser; a secure recovery or transfer mechanism needs design. Do not treat this milestone as complete.
- Local database setup: configure `DATABASE_URL`, then run `python -m alembic upgrade head` from `backend`; local HTTP also requires `COOKIE_SECURE=false`. Production cookies require HTTPS and `COOKIE_SECURE=true`.

## Open risks

- Real AI provider availability and quotas require continued verification.
- Production PostgreSQL behavior and review-link security require explicit tests before deployment.
- The existing contract cannot directly reopen a removed question; preserve compatibility while adding a project-version workflow.
