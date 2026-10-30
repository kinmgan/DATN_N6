"""Entrypoint 2: ARQ worker.  `python -m app.run_worker` (make run-worker)."""

from arq import run_worker

from app.workers.arq_worker import WorkerSettings

if __name__ == "__main__":
    run_worker(WorkerSettings)
