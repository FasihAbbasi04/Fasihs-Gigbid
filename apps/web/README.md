# GigBid web app (React + TypeScript, Vite)

- `src/app/`: one component per screen (inbox, job, studio, approvals, pipeline, messages, runs, analytics, settings, onboarding, login).
- `src/components/`: EvidenceHover, RunTimeline, Layout (degraded-mode banner), UI primitives.
- `src/lib/api/schema.d.ts`: **generated** from FastAPI's OpenAPI schema by `npm run gen:api`. Do not hand-edit.
- `tests/e2e/`: Playwright specs. Run with `python ../../tools/run_e2e.py` (or `npm run test:e2e`).

`npm run dev` serves on :5173 and proxies `/api` to the API on :8000. `npm run build` writes
`dist/`, which the API serves at http://127.0.0.1:8000.
