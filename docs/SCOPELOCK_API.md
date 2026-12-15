# ScopeLock API

All owner endpoints require the project's HTTP-only owner cookie or `X-Project-Owner` capability. Cookie-authenticated writes require an allowed `Origin`. The capability must not be logged or stored in browser-accessible storage.

| Endpoint | Behavior |
| --- | --- |
| `POST /api/projects/{project_id}/review-links` | Body: `version_number` and `expires_in_hours` (1–168). Returns a review ID, expiry and secret token once. |
| `GET /api/projects/{project_id}/review-links` | Lists metadata and recorded actions, never tokens. |
| `POST /api/projects/{project_id}/review-links/{link_id}/revoke` | Revokes access; existing actions remain recorded. |
| `GET /api/reviews/{link_id}` | Requires `X-Review-Token`; returns only the shared snapshot, actions and current-version status. |
| `POST /api/reviews/{link_id}/actions` | Requires `X-Review-Token`; accepts `requirement_id`, `action` (`approve` or `request_revision`) and `comment`. A revision requires a comment. |
| `POST /api/projects/{project_id}/review-links/{link_id}/baseline` | Owner records a baseline for the reviewed current version when every requirement is confirmed and approved and there are no outstanding questions. |
| `GET /api/projects/{project_id}/baselines` | Owner lists baseline version numbers and approval timestamps. |
| `GET /api/projects/{project_id}/compare?from_version=1&to_version=2` | Owner compares requirements, evidence, questions, graph, deliverables, objective, brief and clarification history. |
| `POST /api/projects/{project_id}/reopen-decision` | Owner supplies `expected_version`, `source_version` and `question_id`; a new snapshot restores the historical question and its recorded downstream paths. |

The frontend puts the secret in the URL fragment, sends it only in the review header, and removes the fragment from the address bar after loading. Reviewers must reopen their original link after a refresh. Only token hashes are stored on the server. Links expire and can be revoked. Duplicate identical actions return the existing action; conflicting repeats return 409. New actions and baselines against older versions return 409. Creating a baseline from a revoked or expired review link also returns 409. Unclear or missing requirements cannot be approved as confirmed scope.

Reopening preserves the original request, clarification history, classifications and edited brief. It recalculates priorities and warns the owner to review potentially affected requirements and the brief manually; it does not infer which confirmed requirement corresponds to the decision. If a historical node or edge ID now has different contents, reopening fails instead of overwriting it. A newly reopened version is not covered by an older baseline.

**Incomplete:** Selected PostgreSQL concurrent review and scenario tests passed locally; broader cross-browser and production-host testing remain required. A review link is a bearer capability: anyone holding it can access the shared version until expiry or revocation. This is not a substitute for identity verification.
