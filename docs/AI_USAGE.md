# AI Usage Disclosure

This project was developed with a combination of human engineering and AI-assisted coding support. The AI assistant was used to:

- inspect the starter scaffold and map the required assignment workstreams;
- generate and refine the core agent logic, typed handoff models, and retrieval scaffolding;
- draft supporting tests and implementation checks for the job-analysis pipeline;
- help structure the project documentation.

# Problems
One incorrect suggestion that was identified and corrected: an earlier retrieval pass treated the sample data as if it were a universal dataset and proposed a naive single-solution retriever without variant coverage. That was replaced with a configurable, reproducible multi-variant retriever and explicit tests so the project matches the assignment requirements.

 An internal compliance note "needs a human policy review" was being written into the
  client-facing cover letter. Removed.