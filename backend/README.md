# ScopePilot Backend

FastAPI, Pydantic v2, and NetworkX backend for ScopePilot, implementing `../docs/API_CONTRACT.md`.

## Architecture

- `app/main.py` — FastAPI app, CORS middleware, and contract-compliant `ErrorResponse` exception handlers (`400`, `422`, `500`, `502`).
- `app/config.py` — Environment-based configuration (`AI_PROVIDER`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `AI_TIMEOUT_SECONDS`, `CORS_ORIGINS`).
- `app/schemas/api.py` — Strict Pydantic models matching `docs/API_CONTRACT.md` (`extra="forbid"`).
- `app/schemas/validation.py` — Cross-field semantic validation for IDs, graph references, and evidence sources.
- `app/services/ai_client.py` — Gemini (`google-genai`) and OpenAI (`openai`) structured-output clients with prompt-injection boundaries and timeouts.
- `app/services/evidence_guard.py` — Deterministic case-sensitive substring verification; strips unverified quotes and downgrades unsupported claims to `missing`.
- `app/services/impact_graph.py` — NetworkX `DiGraph` validation, edge deduplication, self-edge removal, and cycle-safe BFS reachability.
- `app/services/prioritizer.py` — Deterministic priority scoring (`2 * criticality + min(5, reachable_affected_components)`) and tie-breaking by ascending question `id`.
- `app/services/brief_generator.py` — Confirmed-only deliverables checklist and structured project brief (unconfirmed fields marked `"To be confirmed."`).
- `app/services/analyzer.py` — Orchestrates `/api/analyze` and stateless `/api/clarify`.

## Setup & Run

```powershell
cd backend
python -m pip install -r requirements.txt
copy .env.example .env
# Set AI_PROVIDER and the matching provider key in .env; never commit .env.
uvicorn app.main:app --reload --port 8000
```

Interactive API docs are available at `http://localhost:8000/docs`.

Use `AI_PROVIDER=openai` with `OPENAI_API_KEY` and `OPENAI_MODEL`, or `AI_PROVIDER=gemini` with `GEMINI_API_KEY` and `GEMINI_MODEL`. Only the selected provider needs credentials. Set `CORS_ORIGINS` to a comma-separated list of frontend origins. The frontend uses `VITE_API_BASE_URL` for a separately hosted API; Vite variables are public and must never contain credentials.

Evidence matching and conflict warnings are conservative review aids, not guarantees of semantic correctness. Clarification currently retains prior decisions and questions when a draft omits them; reviewers must confirm whether they are resolved.

## Testing

```powershell
cd backend
pytest -v
```
