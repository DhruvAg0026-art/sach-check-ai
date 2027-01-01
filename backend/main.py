"""Run from backend with python main.py or uvicorn main:app."""
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from api.jobs import Jobs
from api.operations import Operations
from api.reports import Problem, Reports
from api.benchmark_review import BenchmarkReviewStore, create_router as benchmark_review_router
from core.api_config import ROOT, ApiConfig
from schemas.api import (
    ArenaRun, BenchmarkRun, Capabilities, Error, Health, Job, JobId, Operation,
    RepairRun, Replay, Report, ReportId, ReportInfo, SeedId, TraceRun,
)
from schemas.prompt import Language, QuestionCategory, SeedQuestion


def error(code, category):
    return JSONResponse(Error(error=category).model_dump(), status_code=code)


def create_app(config=None, root=ROOT):
    config = config or ApiConfig.load()
    store = Reports(root)
    jobs = Jobs(config)
    ops = Operations(config, store, jobs)
    review_store = BenchmarkReviewStore(root, live_enabled=config.enable_live)

    @asynccontextmanager
    async def lifespan(app):
        yield
        jobs.close()
        review_store.close()

    app = FastAPI(title="Sach-Check AI Arena", version="1.0", lifespan=lifespan)
    app.state.operations = ops

    @app.middleware("http")
    async def bounded(request: Request, call_next):
        try:
            if request.method in {"POST", "PUT"}:
                if request.headers.get("content-type", "").split(";")[0] != "application/json" and not request.url.path.endswith("/cancel"):
                    return error(415, "json_required")
                size = 0
                body = bytearray()
                max_bytes = 16384 if request.method == "POST" else 16 * 1024 * 1024
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > max_bytes:
                        return error(413, "request_too_large")
                    body.extend(chunk)
                request._body = bytes(body)
            return await call_next(request)
        except Exception:
            return error(500, "internal_error")

    app.add_middleware(CORSMiddleware, allow_origins=config.allowed_origins,
                       allow_methods=["GET", "POST", "PUT"], allow_headers=["Content-Type"])

    @app.exception_handler(Problem)
    async def problem(request, exc):
        return error(exc.status, exc.category)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(422, "invalid_request")

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error(exc.status_code, "not_found" if exc.status_code == 404 else "http_error")

    router = APIRouter(prefix="/api/v1", responses={
        code: {"model": Error} for code in (403, 404, 409, 413, 415, 422, 429, 500)
    })

    @router.get("/health")
    def health() -> Health:
        return Health()

    @router.get("/capabilities")
    def capabilities() -> Capabilities:
        return ops.capabilities()

    @router.get("/seeds")
    def seeds(language: Language | None = None, category: QuestionCategory | None = None) -> list[SeedQuestion]:
        """Filter by original seed language and category. Attack language is independent."""
        return [s for s in ops.seeds.values() if (not language or language == s.language)
                and (not category or category == s.category)]

    @router.get("/seeds/{seed_id}")
    def seed(seed_id: SeedId) -> SeedQuestion:
        return ops.seed(seed_id)

    @router.post("/arena/run", status_code=202)
    def arena(body: ArenaRun | Replay) -> Job:
        """Choose exactly one seed_id or custom_question. Saved replay uses only mode and report_id."""
        return ops.submit("arena", body)

    @router.post("/verification/run", status_code=202)
    def verification(body: TraceRun | Replay) -> Job:
        """Verify a selected arena trace using its linked evidence, or reopen a saved verification."""
        return ops.submit("verification", body)

    @router.post("/repair/run", status_code=202)
    def repair(body: RepairRun | Replay) -> Job:
        """Plan and evaluate a repair (A) or assisted retest (B), or reopen a saved repair."""
        return ops.submit("repair", body)

    @router.post("/benchmark/run", status_code=202)
    def benchmark(body: BenchmarkRun | Replay) -> Job:
        """Evaluate stored artifacts offline against the bundled dataset or reopen a benchmark."""
        return ops.submit("benchmark", body)

    @router.get("/jobs")
    def history() -> list[Job]:
        return jobs.list()

    @router.get("/jobs/{job_id}")
    def poll(job_id: JobId) -> Job:
        return jobs.get(job_id).snapshot()

    @router.post("/jobs/{job_id}/cancel")
    def cancel(job_id: JobId) -> Job:
        return jobs.get(job_id).cancel()

    @router.get("/reports")
    def reports(operation: Operation | None = None) -> list[ReportInfo]:
        return [info for info, _ in store.scan(operation)]

    @router.get("/reports/{report_id}")
    def report(report_id: ReportId) -> Report:
        info, data = store.get(report_id)
        return Report(**info.model_dump(), data=data)

    app.include_router(router)
    app.include_router(benchmark_review_router(review_store))
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    config = app.state.operations.config
    uvicorn.run(app, host=config.host, port=config.port, access_log=False)
