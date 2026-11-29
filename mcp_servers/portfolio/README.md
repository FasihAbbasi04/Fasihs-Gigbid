# GigBid Portfolio MCP server

A read-only MCP server that lets any MCP host (Claude Desktop, Cursor, MCP Inspector) search a
freelancer's portfolio for evidence: case studies, repos, reviews and past proposals with
outcomes. Built with the official MCP Python SDK.

## Tools, resources, prompts

- `search_evidence(requirement, k=5, filters={type, outcome, freelancer_id, since})`: best items
  for ONE requirement, with type, source, date, outcome and score.
- `get_case_study(id)`, `list_skills()`
- Resources: `portfolio://case/{id}`, `portfolio://proposal/{id}`, `portfolio://skills`
- Prompts: *Answer a screening question from my portfolio*, *Show my best evidence for a job*,
  *Check a proposal claim*

## Use it with your own portfolio

Your portfolio is a JSON list of items like:

```json
{"evidence_id": "case-01", "type": "case_study", "title": "Churn model for a telecom",
 "summary": "Built a churn classifier with scikit-learn ...", "skills": ["Python", "scikit-learn"],
 "outcome": "delivered", "date": "2026-03-14", "source": "case study"}
```

Claude Desktop (`claude_desktop_config.json`), from a clone of this repository:

```json
{
  "mcpServers": {
    "gigbid-portfolio": {
      "command": "python",
      "args": ["-m", "mcp_servers.portfolio.server"],
      "cwd": "/path/to/Fasihs-Gigbid",
      "env": {"PORTFOLIO_PATH": "/path/to/my_portfolio.json"}
    }
  }
}
```

Streamable HTTP instead: `python -m mcp_servers.portfolio.server --http` →
`http://127.0.0.1:8101/mcp`. Inspect it: `npx @modelcontextprotocol/inspector python -m
mcp_servers.portfolio.server`.

Not yet published to PyPI; until then install from the repository as above.
