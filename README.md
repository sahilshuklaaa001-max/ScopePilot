# ScopePilot

**Clarity before commitment.** ScopePilot turns client requests into structured project briefs and highlights how unresolved decisions may affect downstream project components. Built by Hard Red Coders for CodeElite Pune.

## Features

- **ImpactGraph:** directed dependencies, potential impacts and question priority (`2 × criticality + min(5, distinct reachable components)`).
- **EvidenceGuard:** exact-source quotation checks and review of uncertain interpretations.
- **ClarifyLoop:** incorporate client answers while preserving the original request and clarification history.
- Requirements dashboard, editable project brief, checklist and Markdown export. Demo mode is labelled and uses `docs/sample-response.json`.
- **ScopeLock (in progress):** share a saved version through an expiring review link, record requirement-level actions, and create an approved baseline when all requirements are confirmed and reviewed. See `docs/SCOPELOCK_API.md` for current limits.
- **ScopeGate:** deterministic, explainable readiness dimensions and requirement-linked acceptance criteria. See `docs/SCOPEGATE.md` for the formula and limitations.
- **ScopeTwin:** isolated, user-authored graph scenarios with potential impact comparisons and explicit application as a new version. See `docs/SCOPETWIN.md`.

## Architecture and stack

The React, TypeScript, Vite and Tailwind frontend uses React Flow and Lucide. It calls the Python FastAPI backend, which uses Pydantic, NetworkX, SQLAlchemy and Gemini or OpenAI. Projects use immutable, versioned snapshots with owner authorization; SQLite supports local development and PostgreSQL is intended for production. The existing analysis contract and sample payload are in `docs/API_CONTRACT.md` and `docs/sample-response.json`.

## Local setup

Use Node.js 20 or later and Python 3.12 or 3.13. From the repository root, in PowerShell:

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Privately set GEMINI_API_KEY in backend/.env; never commit it.
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
# Set VITE_API_BASE_URL=http://127.0.0.1:8000 in frontend/.env.local
npm run dev -- --host 127.0.0.1 --port 5173
```

If `py -3` cannot find Python, use the installed Python executable directly. Open `http://127.0.0.1:5173/`; backend health is at `http://127.0.0.1:8000/health`. Start the backend from `backend/` so it loads `.env`, and restart it after configuration changes. Run `python -m pytest` in `backend/` and `npm run build` in `frontend/`.

With Node.js 24 or later, run the focused demo-resolution tests from `frontend/` with `node --test tests/demoResolution.test.mjs`.

## Configuration

| Variable | Location | Purpose |
| --- | --- | --- |
| `AI_PROVIDER` | Backend | `gemini` or `openai` |
| `GEMINI_API_KEY` | Backend secret | Required when Gemini is selected |
| `GEMINI_MODEL` | Backend | `gemini-3.5-flash` was tested with this integration |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Backend | Alternative provider credentials and model |
| `AI_TIMEOUT_SECONDS` | Backend | Positive provider request timeout |
| `MAX_REQUEST_BYTES` | Backend | Maximum request body in bytes; default 2 MiB |
| `AI_REQUESTS_PER_MINUTE` | Backend | Per-process analysis and clarification limit per network peer; default 12 |
| `CORS_ORIGINS` | Backend | Comma-separated exact frontend origins, without trailing slash |
| `DATABASE_URL` | Backend | Local SQLite URL or private PostgreSQL connection URL |
| `COOKIE_SECURE` | Backend | `false` for local HTTP only; `true` for HTTPS |
| `VITE_API_BASE_URL` | Frontend build | Public backend origin, e.g. `https://your-api.onrender.com` |

Vite embeds `VITE_` variables in public browser code. Never put API keys there. Real `.env` files are ignored; production keys belong only in the backend host's secret environment settings.

The built-in limiter is an in-memory, per-process safeguard and uses the socket peer rather than untrusted forwarded headers. Behind a shared proxy it may group users together; across workers or replicas it is not a shared quota. Configure an appropriate trusted edge rate limiter before production deployment. Provider SDK automatic retries are disabled; ScopePilot retries a transient server failure once and does not automatically retry quota errors.

## Deployment

The root `Dockerfile` builds the frontend and serves it through FastAPI on the same origin. In Render, use a Docker web service with repository root as the build context (clear the previous `backend` root directory) and `./Dockerfile` as the Dockerfile path. Set `CORS_ORIGINS` to the exact HTTPS origin of this combined service, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`, `AI_PROVIDER=gemini`, and the existing `GEMINI_MODEL`; configure `DATABASE_URL` and `GEMINI_API_KEY` privately. Keep the Neon-provided TLS query parameters in `DATABASE_URL`. The frontend uses relative API URLs; do not set a frontend API URL in the Docker build. The container runs migrations before starting. Existing browser projects on another origin cannot automatically transfer their owner cookies or local project IDs. Verify the service and review flow after an authorized deployment. The previous separate static site is not needed for this architecture; do not remove it until the replacement has been verified.

## Known limitations

- EvidenceGuard verifies quotations and uses conservative heuristics; quotation matches and conflict warnings do not prove semantic correctness. Review results before treating scope as agreed.
- The stateless clarification contract accepts answers only for questions present in the previous analysis. A saved historical question can be reopened as a new project version through Version history; related requirements and the brief still need manual review.
- Save a project explicitly to preserve its analysis, brief and checklist; unsaved edits are lost on reload. Project access currently depends on an HTTP-only owner cookie and an identifier remembered in the same browser. Clearing browser storage or cookies can make projects inaccessible. Demo clarification records answers without AI analysis; a person may explicitly match an answer to a requirement and must review any revision or possible contradiction.
- Provider output and model availability depend on account access, quota and service availability. `GET /health` does not verify AI connectivity.
