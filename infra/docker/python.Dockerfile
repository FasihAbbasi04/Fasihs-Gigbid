# Shared image for the worker and the MCP servers.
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
ENV GIGBID_DATA_DIR=/data
VOLUME ["/data"]
