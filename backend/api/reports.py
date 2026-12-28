"""Only schema-checked reports in fixed local directories can cross the API."""
import hashlib
import os
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from dotenv import dotenv_values

from core.api_config import ROOT
from engines.arena_orchestrator import save
from schemas.adaptive import ArenaReport
from schemas.api import ReportInfo
from schemas.benchmark import BenchmarkReport
from schemas.repair import RepairReport
from schemas.verification import VerificationReport

KINDS = {
    "arena": ("generated_arena", ArenaReport),
    "verification": ("generated_verifications", VerificationReport),
    "repair": ("generated_repairs", RepairReport),
    "benchmark": ("generated_benchmarks", BenchmarkReport),
}
MAX_BYTES = 16 * 1024 * 1024


class Problem(Exception):
    def __init__(self, status, category):
        self.status, self.category = status, category


def linked(path):
    return path.is_symlink() or path.is_junction()


class Reports:
    def __init__(self, root=ROOT):
        self.root = root.resolve()
        self.env = {**dotenv_values(root / ".env"), **os.environ}
        self.keys = [v for k, v in self.env.items() if k.endswith("_API_KEY") and v]

    def guard(self, report):
        text = report.model_dump_json()
        if any(key in text for key in self.keys) or re.search(
            r"AIza[\w-]{30,}|tvly-[\w-]{12,}|(?i:bearer\s+[a-z0-9_.-]{12,}|api[_-]?key\s*[=:]\s*\S+)", text
        ):
            raise Problem(422, "unsafe_report")

    def write(self, report, path):
        self.guard(report)
        save(report, path)

    def directory(self, kind):
        directory = self.root / KINDS[kind][0]
        if linked(directory) or directory.resolve() != directory:
            raise Problem(404, "report_not_found")
        return directory

    def read(self, path, kind, private=False):
        if (linked(path) or not path.is_file() or path.stat().st_nlink != 1
                or (not private and path.resolve().parent != self.directory(kind)) or path.stat().st_size > MAX_BYTES):
            raise ValueError("Invalid file")
        raw = path.read_bytes()
        identifier = hashlib.sha256(kind.encode() + b"\0" + path.name.encode() + b"\0" + raw).hexdigest()
        data = KINDS[kind][1].model_validate_json(raw)
        self.guard(data)
        return ReportInfo(report_id=identifier, operation=kind), data

    def scan(self, operation=None):
        for kind in KINDS:
            if operation and operation != kind:
                continue
            try:
                for path in self.directory(kind).glob("*.json"):
                    try:
                        yield self.read(path, kind)
                    except (ValueError, OSError, Problem, RuntimeError, TypeError):
                        continue
            except (OSError, Problem, RuntimeError):
                continue

    def get(self, identifier, operation=None):
        for info, report in self.scan(operation):
            if info.report_id == identifier:
                return info, report
        raise Problem(404, "report_not_found")

    @contextmanager
    def output(self, kind, job):
        directory = self.directory(kind)
        directory.mkdir(exist_ok=True)
        # Keep mutable checkpoints private. Publish the final or last partial
        # checkpoint with an exclusive hard link, never replacing a report.
        with TemporaryDirectory(dir=directory) as work:
            path = Path(work) / "checkpoint.json"
            try:
                yield path
            finally:
                if path.exists():
                    dest = self.directory(kind) / (uuid4().hex + ".json")
                    self.read(path, kind, private=True)
                    os.link(path, dest)
                    path.unlink()
                    info, _ = self.read(dest, kind)
                    job.reports(info.report_id)
