# Worker

`python -m worker.scout` runs saved searches on their schedules and starts a bid thread per new
bid-worthy job (it stops at the approval interrupt; nothing is sent). `--once --force` runs one
pass. Jobs are claimed in SQLite before processing, so a restart never re-analyses a job.
A simple loop is used instead of Celery/Redis to keep the local setup dependency-free.
