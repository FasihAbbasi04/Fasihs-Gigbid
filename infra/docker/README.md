# Docker

- `api.Dockerfile`: builds the React app and serves it with the FastAPI API on port 8000.
- `python.Dockerfile`: shared image for the worker and the three MCP servers.

Run everything: `docker compose -f infra/docker-compose.yml up --build` (needs `../.env`).
Add `--profile local-models` to also start Ollama for the `local` model profile.

Not verified in this repository's development environment (Docker was not installed there);
the local, non-Docker path in the README is the tested one.
