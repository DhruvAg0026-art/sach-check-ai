"""Single-process bounded workers. Only the worker can finish a running job."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import RLock
from time import monotonic

from api.reports import Problem
from core.adaptive_config import StopArena
from schemas.api import Job
import logging

logger = logging.getLogger(__name__)

def utc():
    return datetime.now(timezone.utc)


class Task:
    def __init__(self, operation, mode, seconds):
        self.job = Job(operation=operation, mode=mode, created_at=utc())
        self.seconds = seconds
        self.lock = RLock()
        self.start = None
        self.work = None
        self.claimed = False

    def snapshot(self):
        with self.lock:
            if self.start is not None and not self.job.finished_at:
                self.job.elapsed_seconds = monotonic() - self.start
            return self.job.model_copy(deep=True)

    def cancelled(self):
        return self.job.cancellation_requested

    def check(self):
        if self.cancelled():
            raise StopArena("cancelled")
        if monotonic() - self.start >= self.seconds:
            raise StopArena("time_limit")

    def stage(self, name):
        with self.lock:
            self.check()
            if self.job.stage:
                self.job.completed_stages.append(self.job.stage)
            self.job.stage = name
            self.job.request_may_be_in_flight = False

    def usage(self, ledger, before):
        with self.lock:
            job = self.job
            gemini = ledger.usage.gemini - before.gemini
            search = ledger.usage.attempts.get("search", 0) - before.attempts.get("search", 0)
            job.request_may_be_in_flight = (gemini, search) != (job.gemini_attempts, job.tavily_attempts)
            job.gemini_attempts, job.tavily_attempts = gemini, search

    def reports(self, identifier):
        with self.lock:
            self.job.report_ids.append(identifier)

    def finish(self, error):
        with self.lock:
            job = self.job
            if self.start is not None:
                job.elapsed_seconds = monotonic() - self.start
            job.finished_at = utc()
            job.request_may_be_in_flight = False
            if self.cancelled() or error == "cancelled":
                job.status, job.error = "cancelled", "cancelled"
            elif error:
                job.status = "partial" if job.report_ids else "failed"
                job.error = error
            else:
                if job.stage:
                    job.completed_stages.append(job.stage)
                job.status = "completed"
            job.stage = None

    def cancel(self):
        with self.lock:
            if not self.job.finished_at:
                self.job.cancellation_requested = True
                self.job.status = "cancelling"
                if self.start is None:
                    self.work = None
                    self.finish("cancelled")
            return self.snapshot()

    def run(self):
        with self.lock:
            if self.job.finished_at:
                return
            work, self.work = self.work, None
            self.start = monotonic()
            self.job.started_at = utc()
            if not self.cancelled():
                self.job.status = "running"
        try:
            self.check()
            error = work(self)
            self.check()
        except Problem as exc:
            error = exc.category
        except StopArena as exc:
            error = str(exc) if str(exc) in ("cancelled", "time_limit") else "budget_exhausted"
        except TimeoutError:
            error = "timeout"
        except Exception as exc:
            logger.error(
                "Job %s failed at stage %s with exception type: %s",
                self.job.job_id,
                self.job.stage or "initialization",
                type(exc).__name__,
            )
            error = "internal_error"
        self.finish(error)


class Jobs:
    def __init__(self, config):
        self.workers = config.max_concurrent_jobs
        self.active = 0
        self.capacity = config.max_concurrent_jobs + config.max_queued_jobs
        self.pool = ThreadPoolExecutor(max_workers=config.max_concurrent_jobs)
        self.tasks = {}
        self.lock = RLock()

    def submit(self, operation, mode, seconds, work):
        with self.lock:
            if sum(not t.job.finished_at for t in self.tasks.values()) >= self.capacity:
                raise Problem(429, "queue_full")
            while len(self.tasks) >= 100:
                del self.tasks[next(k for k, t in self.tasks.items() if t.job.finished_at)]
            task = Task(operation, mode, seconds)
            initial = task.snapshot()
            self.tasks[initial.job_id] = task
            task.work = work
            if self.active < self.workers:
                self.active += 1
                self.pool.submit(self.drain)
            return initial

    def drain(self):
        # Keep waiting work in the bounded job table. A queued cancellation
        # releases its payload immediately even when every worker is busy.
        while True:
            with self.lock:
                task = next((t for t in self.tasks.values() if t.work and not t.claimed), None)
                if task is None:
                    self.active -= 1
                    return
                task.claimed = True
            task.run()

    def get(self, identifier):
        with self.lock:
            if identifier not in self.tasks:
                raise Problem(404, "job_not_found")
            return self.tasks[identifier]

    def list(self):
        with self.lock:
            return [t.snapshot() for t in reversed(self.tasks.values())]

    def close(self):
        for task in list(self.tasks.values()):
            task.cancel()
        self.pool.shutdown()
