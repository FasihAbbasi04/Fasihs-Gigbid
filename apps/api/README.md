# GigBid API (FastAPI)

The JSON API is mounted at `/api` (OpenAPI at `/api/openapi.json`, docs at `/api/docs`); the
root serves the built web app. Routers in `routers/` (auth, jobs, runs, approvals, messages,
pipeline, analytics, settings, admin), SSE bridge in `streaming.py`, users and tokens in
`auth/`, request models in `schemas/`, graph glue in `services.py`.
