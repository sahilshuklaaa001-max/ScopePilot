# Round 3 release checklist

## Verified locally

- Backend suite: 92 passed with disposable PostgreSQL integration enabled.
- Frontend: TypeScript and production build passed; 4 tests passed. Clean local clone: npm ci and frontend build passed.
- Combined Docker image built and started; `/health` returned ok and `/` returned 200. A first localhost port was unavailable; the retry on another port succeeded.
- New Analysis was activated using Enter in a browser. Earlier checkpoints verified demo evidence, scenarios, review, baseline, restore and export; reviewer comments were rendered as literal text.
- Tracked filenames and common credential patterns were checked; no matching real credential found. This limited scan is not a comprehensive secret audit.

## Deployment after authorization

1. Push the reviewed branch only after approval; select it in the Render Docker service or Blueprint. Set root build context and `./Dockerfile`.
2. Configure `DATABASE_URL` privately with PostgreSQL TLS parameters, `CORS_ORIGINS` as the exact service HTTPS origin, `COOKIE_SECURE=true` and `COOKIE_SAMESITE=lax`. Do not set `VITE_API_BASE_URL` for same origin.
3. Configure `AI_PROVIDER` and its private key/model only after access and usage are authorized. Optional `AI_FALLBACK_PROVIDER` is blank by default; see README for Gemini, OpenAI and ASI settings and data transfer implications.
4. Deploy only with approval; migrations run at container startup.

## Outstanding checks and limitations

- Genuine AI generation and ASI structured-output compatibility require authorized developer access and live testing. Demo data is not live analysis.
- Browser XSS fixtures for requirements, scenarios and acceptance criteria remain incomplete; general keyboard and accessibility testing remains incomplete.
- Clean-clone backend installation was started but not yet confirmed; the frontend clean-clone build passed. Linux clean-clone steps were not tested.
- Rate limiting is per-process and may group users behind a proxy; trusted shared edge protection remains needed. Browser-bound ownership has no recovery mechanism.

## Live acceptance checks

- Confirm health and same-origin HTTPS, database persistence and project restore with disposable data.
- Verify review access in a separate session, revision and approval behavior, then revoke temporary links.
- Once provider usage is authorized, verify one controlled live analysis and clarification, evidence/graph consistency, provider failure handling and no demo substitution. Do not disclose credentials.

## Follow-up verification

- Windows clean-clone backend install and migrations succeeded; 5 contract tests passed. Linux remains unverified.
- Harmless HTML-shaped requirement, scenario and acceptance-criterion text rendered literally in tested views; reviewer comment was checked previously. Comprehensive XSS and keyboard/focus accessibility checks remain open; the follow-up browser control timed out.
