One versioned prompt file per agent node. Do not hard-code prompts inside Python source files.
Treat job posts and client messages as untrusted quoted data.

| File | Node | Used when |
|---|---|---|
| writer.md | Proposal Writer | an LLM endpoint is configured |
| critic.md | Critic | an LLM endpoint is configured |
| client_liaison.md | Client Liaison | an LLM endpoint is configured |
| risk_assessor.md | Risk Assessor (LLM second opinion) | an LLM endpoint is configured |

Without an LLM, each node uses its deterministic rule-based fallback in `agent/nodes/`.
