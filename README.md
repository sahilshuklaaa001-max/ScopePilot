# ScopePilot

ScopePilot helps turn client requests into editable project briefs, with dependency intelligence highlighting how unresolved decisions could affect other project components. Built by Hard Red Coders for CodeElitePune Hackathon Round 2.

## Repository

- `frontend/` — Sahil's React, TypeScript, Vite, Tailwind CSS and React Flow workspace.
- `backend/` — Digant's Python, FastAPI, Pydantic and NetworkX workspace.
- `docs/API_CONTRACT.md` — shared endpoint and JSON schema contract; agree on changes before implementing them.
- `docs/sample-response.json` — realistic analysis response for independent frontend development.

This foundation contains no application implementation or installed dependencies. The frontend can import or fetch the sample JSON locally while the backend is being built. Analysis and clarification use the same response shape.

## Planned setup

Install Node.js and npm for frontend development and Python 3 for backend development. Application setup commands and dependency manifests will be added when each workspace is implemented. Do not commit API keys: keep local credentials in ignored environment files and provide a secret-free example when configuration is introduced.

## Team focus

- **Sahil:** frontend, UI/UX, interactive graph and product experience.
- **Digant:** backend, AI integration, evidence verification, graph algorithms and API development.

The target deadline is 8 December 2026, 10 AM IST. Core features are ImpactGraph, EvidenceGuard and ClarifyLoop; their implementation is outside this foundation.
