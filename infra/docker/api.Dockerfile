# Builds the web app, then serves it and the API from one container.
FROM node:20-slim AS web
WORKDIR /app/apps/web
COPY apps/web/package*.json ./
RUN npm install --no-audit --no-fund
COPY apps/web/ ./
RUN npx vite build

FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY agent agent
COPY apps/api apps/api
COPY rag rag
COPY mcp_servers mcp_servers
COPY evals evals
COPY worker worker
COPY data data
RUN pip install --no-cache-dir -e ".[postgres]"
COPY --from=web /app/apps/web/dist apps/web/dist
COPY apps/web/legacy apps/web/legacy
ENV GIGBID_DATA_DIR=/data
VOLUME ["/data"]
EXPOSE 8000
CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
