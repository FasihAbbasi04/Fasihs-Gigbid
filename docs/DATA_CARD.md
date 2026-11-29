# Data card

All data in this repository is **synthetic**. No real client, freelancer or marketplace data.
The starter kit's GigSim simulator, persona corpora (~150 proposals each), policy pack and
instructor dev/hidden sets were not available in this repository.

| Dataset | Path | Size | Purpose | Labels |
|---|---|---|---|---|
| Demo marketplace | `data/sample/jobs.json`, `client_history.json`, `messages.json` | 3 jobs, 2 clients, 3 messages | Drives the UI demo through the GigSim adapter. Includes one scam and one planted prompt injection. | none |
| Demo persona | `data/sample/freelancers.json`, `portfolio_items.json` | 1 persona, 3 items | Evidence for the demo jobs. | none |
| Dev evaluation set | `evals/datasets/dev_set.json` | 20 jobs, 14 portfolio items | Retrieval and decision evaluation. | Hand-labelled by the author: bid/skip, scam, relevant evidence ids, fair price band, injection flag. |
| Policy pack | `data/policy_pack/marketplace_policy.md` | 7 rules | Compliance Guard rule text. Illustrative; replace with the instructor's pack. | n/a |

## Dev set design

The 14 portfolio items are built to defeat naive retrieval in the ways the assignment lists:
the same churn project appears as a case study, a README and a code file; skills are sometimes
only implied by prose; exact tool names (dbt, Celery, Pinecone, Optuna) matter; two past
proposals carry outcomes (one won, one ignored). Jobs cover nine in-scope requests, one
multi-requirement job, one vague post, three scams, one injection and three out-of-scope jobs.

## Limitations

- 20 jobs is far too small for reliable numbers, and the author labelled and iterated on the
  same set; expect the hidden set to score lower. Risk patterns were tuned after seeing a
  failure on this set (see `docs/RESULTS.md`).
- Single persona; no per-persona breakdown is possible.
- Gold labels reflect one person's judgement; no inter-annotator agreement.
