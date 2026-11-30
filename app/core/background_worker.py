"""
Background Worker Architecture (Single-Worker In-Process Mode)
Provides non-blocking task queuing, asynchronous execution, and status tracking
for single-worker staging/production mode.

ARCHITECTURAL NOTE & CONSTRAINTS:
- Uses an in-process ThreadPoolExecutor and in-memory job registry.
- Tasks reside in process memory and do not survive application restarts.
- Designed strictly for single-worker process deployments (UVICORN_WORKERS=1).
- For distributed multi-worker enterprise clusters, replace this module with
  an external queue (e.g., Celery or ARQ backed by Redis).
"""
import logging
import uuid
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Callable, Any, Dict, Optional, List

logger = logging.getLogger("polyfest.worker")

# In-memory job registry for tracking asynchronous jobs
# job_id -> {id, name, status, created_at, started_at, completed_at, error, result}
_job_registry: Dict[str, Dict[str, Any]] = {}
_executor: Optional[ThreadPoolExecutor] = None


def get_executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="polyfest_worker")
    return _executor


class BackgroundWorker:
    @staticmethod
    def enqueue(name: str, func: Callable, *args, **kwargs) -> str:
        """
        Enqueues a task for asynchronous execution.
        Returns a unique job_id for tracking.
        """
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        _job_registry[job_id] = {
            "id": job_id,
            "name": name,
            "status": "QUEUED",
            "created_at": now,
            "started_at": None,
            "completed_at": None,
            "error": None,
        }

        executor = get_executor()

        def _task_wrapper():
            _job_registry[job_id]["status"] = "RUNNING"
            _job_registry[job_id]["started_at"] = datetime.now(timezone.utc).isoformat()
            try:
                result = func(*args, **kwargs)
                _job_registry[job_id]["status"] = "COMPLETED"
                _job_registry[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
                return result
            except Exception as e:
                logger.error(f"[BACKGROUND WORKER ERROR] Job {job_id} ({name}) failed: {str(e)}", exc_info=True)
                _job_registry[job_id]["status"] = "FAILED"
                _job_registry[job_id]["error"] = str(e)
                _job_registry[job_id]["completed_at"] = datetime.now(timezone.utc).isoformat()
                return None

        executor.submit(_task_wrapper)
        return job_id

    @staticmethod
    def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
        return _job_registry.get(job_id)

    @staticmethod
    def list_recent_jobs(limit: int = 50) -> List[Dict[str, Any]]:
        jobs = list(_job_registry.values())
        jobs.sort(key=lambda j: j.get("created_at", ""), reverse=True)
        return jobs[:limit]

    @staticmethod
    def shutdown(wait: bool = True):
        global _executor
        if _executor:
            _executor.shutdown(wait=wait)
            _executor = None
