# AI Usage Disclosure

This project was developed with a combination of human engineering and AI-assisted coding support. The AI assistant was used to:

- inspect the starter scaffold and map the required assignment workstreams;
- generate and refine the core agent logic, typed handoff models, and retrieval scaffolding;
- draft supporting tests and implementation checks for the job-analysis pipeline;
- help structure the project documentation and final delivery checklist.

The assistant was not used to fabricate evaluation claims, fake client outcomes, or hidden credentials. All implementation decisions were reviewed and verified by the human author before being retained.

One incorrect suggestion that was identified and corrected: an earlier retrieval pass treated the sample data as if it were a universal dataset and proposed a naive single-solution retriever without variant coverage. That was replaced with a configurable, reproducible multi-variant retriever and explicit tests so the project matches the assignment requirements.

The human author remains fully responsible for all code, outputs, deployment decisions, and submission artifacts.
