# Retrieval variants

`variants.py` holds V0, V1, V2, V3, V4 and V8 with one shared signature; `rag/retriever.py` picks
the shipped one from `agent/config.yaml` (`retrieval.variant`). Compare them with
`python -m evals.runners.rag_eval`; results and the shipping decision are in `docs/RESULTS.md`.
`retrieval.py` holds the lexical scoring primitives used by the Portfolio MCP server.
