# ScopeGate readiness heuristic

`POST /api/readiness` accepts `{ "analysis": <AnalysisResponse>, "acceptance_criteria": [...] }` and returns a deterministic score, dimension explanations, blockers, recommendations and high-impact open questions. It uses no AI call and works with labelled demo data. The result is a review aid, not a probability of project success or a guarantee that all requirements have been identified.

Each dimension is an integer from 0 to 100, rounded down. The overall score is `floor((30 × completeness + 20 × evidence + 20 × decisions + 20 × acceptance + 10 × dependency) / 100)`.

| Dimension | Reproducible calculation |
| --- | --- |
| Completeness | `floor(100 × confirmed requirements / all identified requirements)` |
| Evidence | `floor(100 × requirements with exact matching source quotations / all identified requirements)` |
| Decision resolution | `floor(100 × answered question IDs no longer open / union of open and answered question IDs)` |
| Acceptance | `floor(100 × confirmed requirements with a client-confirmed, source-matched criterion / all identified requirements)` |
| Dependency | For open questions, `floor(100 × (11 − highest recalculated priority) / 11)`. With no open questions, 100 only when a decision history exists; otherwise 0. |

Any zero denominator scores zero. An empty project scores zero for every dimension. Priority is recalculated from the actual graph as `2 × criticality + min(5, distinct reachable components)`; graph reachability represents potential effects. Open questions with priority at least 7 are shown as high-impact. Unidentified decisions, requirements and dependencies can still exist.

Criteria have a stable `id`, `requirement_id`, description, `origin` (`owner_suggested` or `client_confirmed`) and optional evidence. A client-confirmed claim requires a quotation exactly matching the original request or a recorded clarification. A quotation match is not proof that the criterion is a correct interpretation. Suggested criteria do not count toward acceptance coverage. Criteria tied to removed requirements are retained and flagged, but do not increase coverage. Criteria are saved in project snapshots; unsaved changes require an explicit save.
