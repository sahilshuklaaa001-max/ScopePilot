# ScopePilot

**Clarity before commitment.** ScopePilot turns client requests into structured project briefs and highlights how unresolved decisions may affect downstream project components. Built by Hard Red Coders for CodeElite Pune.

## Features

- **ImpactGraph:** directed dependencies, potential impacts and question priority (`2 × criticality + min(5, distinct reachable components)`).
- **EvidenceGuard:** exact-source quotation checks and review of uncertain interpretations.
- **ClarifyLoop:** incorporate client answers while preserving the original request and clarification history.
- Requirements dashboard, editable project brief, checklist and Markdown export. Demo mode is labelled and uses `docs/sample-response.json`.

## Architecture and stack

The React, TypeScript, Vite and Tailwind frontend uses React Flow and Lucide. It calls the Python FastAPI backend, which uses Pydantic, NetworkX and Gemini or OpenAI. There is no database; the client retains the current analysis for clarification. The contract and sample payload are in `docs/API_CONTRACT.md` and `docs/sample-response.json`.

## Local setup

Use Node.js 20 or later and Python 3.12 or 3.13. From the repository root, in PowerShell:

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Privately set GEMINI_API_KEY in backend/.env; never commit it.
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

## Configuration

| Variable | Location | Purpose |
| --- | --- | --- |
| `AI_PROVIDER` | Backend | `gemini` or `openai` |
| `GEMINI_API_KEY` | Backend secret | Required when Gemini is selected |
| `GEMINI_MODEL` | Backend | `gemini-3.5-flash` was tested with this integration |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Backend | Alternative provider credentials and model |
| `AI_TIMEOUT_SECONDS` | Backend | Positive provider request timeout |
| `CORS_ORIGINS` | Backend | Comma-separated exact frontend origins, without trailing slash |
| `VITE_API_BASE_URL` | Frontend build | Public backend origin, e.g. `https://your-api.onrender.com` |

Vite embeds `VITE_` variables in public browser code. Never put API keys there. Real `.env` files are ignored; production keys belong only in the backend host's secret environment settings.

## Deployment

The root `render.yaml` prepares a Docker web service and a static site. Connect a repository containing this branch to Render, create a Blueprint, and supply `GEMINI_API_KEY` and the exact deployed frontend origin as `CORS_ORIGINS` privately in Render. Set the static site's `VITE_API_BASE_URL` to the backend HTTPS origin, then build or redeploy the frontend. Verify `/health`, submit a synthetic live analysis, and test clarification before sharing the URL. The frontend build runs from the repository root because it imports `docs/sample-response.json`.

## Known limitations

- EvidenceGuard verifies quotations and uses conservative heuristics; quotation matches and conflict warnings do not prove semantic correctness. Review results before treating scope as agreed.
- The stateless clarification contract accepts answers only for questions present in the previous analysis. Once a decision is resolved and its question removed, that old question ID cannot be revised directly; start a new analysis or retain the decision for review until a revision workflow is agreed.
- Drafts and checklist state are held in browser memory and are lost on reload. Demo clarification records sample answers without live AI analysis.
- Provider output and model availability depend on account access, quota and service availability. `GET /health` does not verify AI connectivity.
