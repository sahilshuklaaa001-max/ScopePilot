# ScopeTwin scenarios

ScopeTwin saves independent scenarios against an immutable project version. A scenario records user-authored assumptions about existing decision nodes and an explicitly edited graph. The system does not invent graph relationships, confirm assumptions, change requirements or call an AI provider. Users can add, change and remove potential components and directed relationships in the scenario editor.

The report compares components and relationships with the base graph; it identifies unique direct and indirect reachable components for each assumed decision. Cycles are traversal-safe. Duplicate node IDs, duplicate edges, invalid endpoints and removed question decision nodes are rejected. Disconnected components are retained. Reachability describes modeled potential consequences, not demonstrated implementation impact.

The displayed dependency-readiness change uses the ScopeGate dependency dimension documented in `SCOPEGATE.md`. It is a heuristic, not a probability. Two scenarios can be compared when they have the same base version.

Owner-authorized endpoints:

- `POST /api/projects/{project_id}/scenarios`: provide `base_version`, `name`, `assumptions` and `graph`.
- `GET /api/projects/{project_id}/scenarios`: list scenarios and their computed reports.
- `GET /api/projects/{project_id}/scenarios/{scenario_id}/compare/{other_id}`: compare scenarios from the same base.
- `POST /api/projects/{project_id}/scenarios/{scenario_id}/apply`: provide `expected_version`. The base must still be current; the operation creates a new immutable version and recalculates question priorities.

Applying a scenario preserves original evidence, requirement classifications, clarification history and the edited brief. Its assumptions remain visibly hypothetical and are recorded on the new snapshot; the project owner must review potential relationships and scope with the client. Scenarios based on older versions cannot be applied over newer work.
