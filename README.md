# ScopePilot

**Clarity before commitment.** ScopePilot helps freelancers and delivery teams turn ambiguous client requests into reviewable project briefs. Unanswered decisions can affect checkout, notifications, refunds or other downstream work; ScopePilot makes those *potential* consequences visible before a team commits to scope. Built by Hard Red Coders for CodeElite Pune.

> **Current AI status:** Production Gemini generation was unavailable. On 16 December 2026, the team verified ASI:One live analysis and a valid clarification returned HTTP 200 on deployed commit `00dde5c`; broader reliability and fallback remain unverified. The interactive demo works without an AI credential and is explicitly labelled demo data. It records demo answers without AI reanalysis; a person can manually match an answer to a requirement. `/health` does not test a provider. Do not represent demo output as live AI analysis.

## What is implemented

- **Analysis and requirements:** live provider integration is implemented, subject to provider availability. Requirements are confirmed, unclear or missing, with filters, evidence and client questions. Missing information must not receive invented evidence.
- **EvidenceGuard:** checks exact quotations against the original request or recorded clarification, displays source matches and flags possible interpretation conflicts. A match is not proof that an interpretation is correct; conflict checks are heuristic.
- **ImpactGraph:** interactive directed graph of unresolved decisions and potentially affected components, with inspector, explanations, accessible text summary and prioritized questions. Edges are potential relationships, not confirmed scope.
- **ClarifyLoop:** records responses and, in live mode, requests an updated analysis while retaining the original request and clarification history. Demo mode records answers and supports explicitly reviewed manual resolution. Existing edited briefs are preserved for manual review.
- **ScopeTwin:** users build independent hypothetical scenarios based on a saved version, edit components and explicit relationships, compare computed direct and indirect impacts, then optionally apply a scenario as a new version. Assumptions remain hypothetical and do not automatically confirm requirements.
- **ScopeGate:** calculates an explainable readiness heuristic, blockers and recommendations; manages owner-suggested and source-backed client-confirmed acceptance criteria. Suggestions are starting points, not client confirmation.
- **ScopeLock:** owners share a saved snapshot through an expiring review link; reviewers approve confirmed requirements or request revisions. An owner can create an approved baseline only for the current version, with all requirements confirmed and approved, no open questions, and an active review link.
- **Workspace:** editable project brief, proposed deliverables checklist, question copying, Markdown export, explicit save, project restoration, version comparison and reopening historical decisions. Demo and live results use the same workspace.

## Architecture

```mermaid
flowchart LR
    U[Owner browser] -->|same-origin HTTPS| F[React workspace]
    R[Reviewer browser] -->|review capability| F
    F -->|relative /api requests| API[FastAPI]
    API --> E[Evidence and clarification checks]
    API --> G[NetworkX graph and readiness]
    API --> P[Project, scenario and review services]
    API -->|live mode only| AI[Gemini or OpenAI provider]
    P --> DB[(SQLite locally / PostgreSQL in production)]
    E --> API
    G --> API
```

React, TypeScript, Vite, Tailwind CSS, Lucide and React Flow power the frontend. FastAPI, Pydantic, NetworkX, SQLAlchemy and Alembic power the backend. The root multi-stage Docker image builds the frontend and serves its static files through FastAPI. Separate development servers remain supported.

### Data and version lifecycle

A project stores an original request, demo flag, current version and owner capability digest. Each saved `project_versions` row contains a snapshot of analysis, brief, checklist data, criteria and applied scenario metadata. Updates use an expected version; conflicting concurrent saves return 409. Historical snapshots are append-only **through the application API**; this is not protection against a database administrator changing rows directly. Scenario application and historical decision reopening create new versions. Reopening preserves existing classifications and the edited brief; a person must review them.

Scenarios reference a base version. Review links reference a project version and store a token digest, expiry and revocation state. Review actions are unique per link and requirement. An approved baseline references a reviewed version; later versions do not change that snapshot. PostgreSQL is recommended for persistent production storage; SQLite is convenient for local development.

## Algorithms

**Question priority** is `2 Ã— criticality + min(5, unique reachable affected components)`, where criticality is 1â€“3. Traversal follows directed edges, is cycle-safe and counts each reachable component once. The score is a ranking, not a probability.

**ScopeGate readiness** combines five integer dimensions: confirmed requirement completeness (30%), exact evidence coverage (20%), resolved identified questions (20%), source-backed client-confirmed acceptance coverage (20%) and dependency risk (10%). Each dimension uses integer percentages; the weighted sum is divided by 100 and rounded down. For open questions, dependency risk is `floor(100 Ã— (11 âˆ’ highest priority) / 11)`; no open questions score 100 only when decision history exists, otherwise 0. No requirements also yields dependency risk 0. A high score is not a probability of success or a guarantee of completeness. See [ScopeGate details](docs/SCOPEGATE.md).

## API

Interactive OpenAPI documentation is available at `/docs` when the backend runs. Exact analysis and clarification schemas are in [API contract](docs/API_CONTRACT.md); [sample response](docs/sample-response.json) is demo data. Domain details: [ScopeTwin](docs/SCOPETWIN.md), [ScopeGate](docs/SCOPEGATE.md), [ScopeLock](docs/SCOPELOCK_API.md).

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Process health; does not verify AI or database readiness. |
| `POST /api/analyze`, `POST /api/clarify` | Analyze an original request; incorporate answers into a prior analysis. |
| `POST /api/readiness` | Calculate readiness for an analysis and acceptance criteria. |
| `POST /api/projects`, `GET /api/projects/{project_id}` | Create a saved project; retrieve its current version. |
| `GET /api/projects/{project_id}/versions`, `POST /api/projects/{project_id}/versions` | List snapshots; append a snapshot with `expected_version`. |
| `GET /api/projects/{project_id}/compare`, `POST /api/projects/{project_id}/reopen-decision` | Compare two versions; reopen a historical question as a new version. |
| `GET /api/projects/{project_id}/scenarios`, `POST /api/projects/{project_id}/scenarios` | List or create user-authored scenarios. |
| `GET /api/projects/{project_id}/scenarios/{scenario_id}/compare/{other_id}`, `POST /api/projects/{project_id}/scenarios/{scenario_id}/apply` | Compare scenarios; apply one as a new version. |
| `GET /api/projects/{project_id}/review-links`, `POST /api/projects/{project_id}/review-links` | List review metadata or create a version-bound link. |
| `POST /api/projects/{project_id}/review-links/{link_id}/revoke`, `POST /api/projects/{project_id}/review-links/{link_id}/baseline` | Revoke a link; record an approved baseline. |
| `GET /api/projects/{project_id}/baselines` | List approved baseline references. |
| `GET /api/reviews/{link_id}`, `POST /api/reviews/{link_id}/actions` | Read the shared version; submit an approval or revision request using `X-Review-Token`. |

## Security and ownership

A project owner receives a project-path-scoped HttpOnly capability cookie; its digest, not the token, is stored. Production requires `COOKIE_SECURE=true` and normally `COOKIE_SAMESITE=lax`. Cookie-authenticated mutations check an allowed `Origin`; server clients can use `X-Project-Owner` instead. Ownership is browser-bound: clearing cookies or browser storage or moving to another origin can make projects inaccessible. There is no account recovery system.

A review link is a bearer capability, not identity verification. Anyone holding it can access the shared snapshot until expiry or revocation. The browser uses a URL fragment and sends its secret in `X-Review-Token`; share only with the intended reviewer. Duplicate identical actions are idempotent, conflicting repeats and stale saves return 409. Do not log or disclose tokens, database URLs or API keys.

Request bodies are bounded. AI calls have an in-memory per-process peer limit; project creation, review-link creation and reviewer submissions have separate 60-per-minute per-process peer limits. These safeguards are not shared across replicas and may group users behind a proxy. Configure a trusted edge rate limiter for production. Browser XSS fixture testing remains incomplete; no security mechanism guarantees correctness.

## Clean-clone local setup

Prerequisites: Git, Python 3.12 or 3.13, Node.js 20+ and npm. Use the same hostname (`127.0.0.1`) in both services. The backend requirements include pytest. No provider key is needed for the labelled demo.

Clone the repository and choose the intended branch:

```bash
git clone https://github.com/sahilshuklaaa001-max/ScopePilot.git
cd ScopePilot
git checkout round3/development
```

**Windows PowerShell, terminal 1:**

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Linux, terminal 1:**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
```

Set the backend URL for the development server and run Vite:

```powershell
# Windows PowerShell
$env:VITE_API_BASE_URL='http://127.0.0.1:8000'
npm run dev -- --host 127.0.0.1 --port 5173
```

```bash
# Linux
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173` and select **Try Interactive Demo**. Backend health: `http://127.0.0.1:8000/health`. The copied example uses SQLite and disables secure cookies for local HTTP. If PowerShell blocks activation, invoke `.venv\Scripts\python.exe` directly. Start the backend from `backend/` so `.env` and the SQLite path resolve as shown. Restart after configuration changes.

## Environment and Docker

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy SQLite URL or private PostgreSQL URL; preserve Neon TLS parameters. |
| `COOKIE_SECURE`, `COOKIE_SAMESITE` | Set `false` only for local HTTP; production HTTPS uses `true` and `lax`. |
| `CORS_ORIGINS` | Comma-separated exact allowed frontend origins without trailing slashes. |
| `AI_PROVIDER` | `gemini`, `openai` or `asi`; choosing one does not establish provider availability. |
| `AI_FALLBACK_PROVIDER` | Optional different provider (`gemini`, `openai` or `asi`); blank disables fallback. Configure its backend key and model separately. Enabling it sends client data to that provider and can incur charges. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Backend-only Gemini secret and model; example model is a configuration example, not a current availability guarantee. |
| `ASI_API_KEY`, `ASI_MODEL` | Backend-only ASI:One developer key and model (default `asi1`). |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Backend-only alternative provider settings. |
| `AI_TIMEOUT_SECONDS` | Gemini/OpenAI SDK timeout; default 30 seconds. |
| `ASI_TIMEOUT_SECONDS` | ASI SDK timeout in seconds; default 90, maximum 300. |
| `MAX_REQUEST_BYTES` | Request body limit; default 2 MiB. |
| `AI_REQUESTS_PER_MINUTE` | Per-process AI request limit per socket peer; default 12. |
| `VITE_API_BASE_URL` | Frontend build-time backend origin for separate servers; omit for same-origin Docker deployment. |
| `PORT` | Backend listening port in the combined container; default 8000. |

Keep real `.env` files and secrets out of Git; Vite variables are public browser code. Configure provider keys privately in the backend environment; never put them in `VITE_` variables. See [backend example](backend/.env.example).

To run the combined image with Docker, from the repository root:

```bash
docker build -t scopepilot .
docker run --rm -p 8000:8000 -e COOKIE_SECURE=false -e CORS_ORIGINS=http://localhost:8000 scopepilot
```

Open `http://localhost:8000`. The container runs migrations on startup. Its default SQLite database is ephemeral unless persistent storage is configured; use PostgreSQL for production. Do not bake credentials into the image.

## Testing and verified results

```bash
# backend, with its virtual environment active
python -m pytest -q
# frontend
npm run build
node --test tests/*.test.mjs
```

The build includes TypeScript checking. PostgreSQL integration is opt-in: set `SCOPEPILOT_TEST_POSTGRES_URL` to a **dedicated disposable** PostgreSQL database before running `python -m pytest tests/test_postgres_integration.py -q`; migrations and test data are written there. Never use a production database.

Recorded checkpoints, not a claim of a fresh run: backend suite **72 passed, 1 skipped** before later targeted changes; subsequent focused security/reliability tests **21 passed**, then **12 passed** after rate-limit changes. A disposable PostgreSQL integration test and a separate approved-baseline integrity test each passed. Frontend build and **4 demo-resolution tests passed**. A browser demo reached comparison, manual clarification, approval, baseline, historical reopening, restore and Markdown export; reviewer isolation and a revision request were separately checked. [ROUND3_PROGRESS.md](ROUND3_PROGRESS.md) records dates, scope and remaining gaps.

## Production deployment

The prepared [Render Blueprint](render.yaml) uses a Docker web service and `/health`. Select the desired branch explicitly; set the build context to the repository root and Dockerfile path to `./Dockerfile`. Privately configure `DATABASE_URL` with the managed PostgreSQL TLS parameters and set `CORS_ORIGINS` to the exact combined HTTPS origin, `COOKIE_SECURE=true`, and `COOKIE_SAMESITE=lax`. Keep `VITE_API_BASE_URL` unset for the same-origin image. Configure provider secrets privately only when live AI is ready to test. The container migrates at startup; verify deployment, project restore and reviewer access with disposable data after deployment. Existing cookies and local project IDs cannot move automatically from a different origin. Do not assume the current production deployment includes later local commits.

## Known limitations and roadmap

- Live production Gemini is currently unavailable; provider authentication, model access, quota and generation must be verified separately. No demo result is a live AI result.
- Evidence and conflict heuristics do not establish semantic truth. A source-backed client-confirmed criterion is still a claim needing human review.
- Clarification only accepts questions present in the preceding analysis. Reopen a historical decision to revisit it; manually review requirements and brief afterward.
- Save explicitly. Browser-bound ownership has no identity, cross-device recovery or registration; review links are transferable bearer secrets.
- Project snapshots are immutable through the service API, not against privileged database writes. Security and rate-limit checks are not a substitute for a production security assessment. PostgreSQL TLS against the actual production database and comprehensive browser XSS fixtures have not been independently verified here.
- **Short term:** restore and verify a live AI provider; finish cross-browser XSS and mobile accessibility testing; add a trusted edge rate limiter and deployment smoke tests.
- **Long term:** explore reliable account recovery, collaboration and finer-grained audit workflows, richer scenario visualization and expanded automated accessibility and security coverage. These are proposals, not implemented features.

## Team and AI-assisted development

Git history identifies **Sahil** (`sahilshuklaaa001-max`) as author of the foundation, frontend workspace and subsequent integration, Round 3 and verification commits; **Digant Shukla** authored backend commits including API, analyzer, evidence and brief-generator changes. Commit authorship is evidence of recorded contributions, not a complete account of every person's work or review.

This project was developed with AI assistance, including Codex-assisted implementation, debugging, testing and documentation. AI-generated code and analysis require human review; recorded test results and limitations above describe what was actually checked rather than guaranteeing correctness.

## Provider availability and fallback

A prior production unavailable message corresponded to an upstream 5xx classification; its account-specific cause was not established. Earlier 503 responses included a minimal Gemini request, but do not establish the cause of the current outage. HTTP 429 maps to rate limit/quota, 401/403 to access, 400 to invalid request/schema, and 404 to model/endpoint availability; provider response bodies are not exposed. Timeouts and malformed output are reported separately.

Fallback is **disabled by default**. An operator who authorizes alternate-provider data transfer and charges may set `AI_FALLBACK_PROVIDER=openai` with `OPENAI_API_KEY` and a supported `OPENAI_MODEL`, or `AI_FALLBACK_PROVIDER=gemini` with `GEMINI_API_KEY` and `GEMINI_MODEL`. It is attempted only after a primary timeout, 429 or 5xx, and each provider retains its bounded retry policy. Configuration, authentication and malformed-output failures are not silently bypassed. A fallback response still passes the same validation and evidence checks. No demo response replaces a failed live response. Restart after changing backend environment variables. Verify provider account entitlement, model access, quota and costs privately before enabling it; no live fallback has been verified.

[Google structured output documentation](https://ai.google.dev/gemini-api/docs/structured-output) describes JSON schema support; [OpenAI model documentation](https://developers.openai.com/api/docs/models/gpt-4o-mini) documents Structured Outputs for the existing OpenAI example. ASI:One documents an [OpenAI-compatible API and structured data](https://docs.asi1.ai/documentation/getting-started/overview) and a separate [developer API key setup](https://docs.asi1.ai/documentation/getting-started/quickstart). ScopePilot implements the ASI:One OpenAI-compatible structured-output adapter, but live compatibility and account entitlement remain unverified; a Pro subscription is not evidence of developer API entitlement.

For ASI:One on Render, set `AI_PROVIDER=asi` for primary use, or set `AI_FALLBACK_PROVIDER=asi` for opt-in fallback, and configure `ASI_API_KEY` privately plus `ASI_MODEL=asi1` (or another entitled compatible model). Restart/redeploy only when authorized. Requests can incur charges and transfer client data. The reported production tests succeeded for analysis and one valid clarification; verify quota, broader structured-output behavior and reliability before relying on it.

ASI uses the OpenAI SDK with automatic retries disabled. The timeout is an HTTP operation timeout, not a hard end-to-end request deadline; one application retry for a 5xx and an optional fallback can extend total elapsed time. Proxy or hosting deadlines may be shorter. Clarification sends the original request, prior analysis and clarification history as well as new answers. After configuring `ASI_TIMEOUT_SECONDS`, restart or redeploy only with authorization and verify a live clarification; a later production clarification returned HTTP 200 after deployment; broader reliability remains unverified.
