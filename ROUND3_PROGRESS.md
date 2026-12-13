# Round 3 progress

## Milestone 0 — development environment

- Created `round3/development` in an isolated worktree from fetched `origin/codex/integration` at `4dc0f32`.
- Round 2 branches and worktrees remain separate. No remote push or deployment is authorized.
- Baseline audit: 47 backend tests and frontend production build passed before this branch was created.

## Next: persistent project architecture

Implement owner-authorized projects, transactional immutable version snapshots, optimistic concurrency, SQLite local support and PostgreSQL-compatible migrations. Follow with ScopeLock, ScopeGate and ScopeTwin.

## Open risks

- Real AI provider availability and quotas require continued verification.
- Production PostgreSQL behavior and review-link security require explicit tests before deployment.
- The existing contract cannot directly reopen a removed question; preserve compatibility while adding a project-version workflow.
