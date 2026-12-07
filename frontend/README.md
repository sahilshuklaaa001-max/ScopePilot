# Frontend workspace

Run `npm install` and `npm run dev` from this directory. Demo data comes from `../docs/sample-response.json`; the shared contract is in `../docs/API_CONTRACT.md`.

API requests use the page origin by default. For a separately hosted backend, set `VITE_API_BASE_URL` to its public origin at build time (for example, in an ignored local `.env.local`). The backend must allow the frontend origin through CORS. Vite exposes `VITE_` variables to browsers: never put API keys or other secrets in them.
