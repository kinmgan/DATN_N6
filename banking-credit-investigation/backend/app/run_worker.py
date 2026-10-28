"""Entrypoint 2: ARQ worker.  Chạy: python -m app.run_worker  (hoặc: arq app.workers.arq_worker.WorkerSettings)"""
from arq import run_worker

from app.workers.arq_worker import WorkerSettings

if __name__ == "__main__":
    run_worker(WorkerSettings)
