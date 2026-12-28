"""Offline HTTP integration tests. No provider transports or project reports."""
import socket
import time
from threading import Event

import pytest
from fastapi.testclient import TestClient

from core.api_config import ApiConfig
from engines.arena_pipeline import Pipeline
from main import create_app
from schemas.target import ExecutionStatus, TargetRequestDiagnostic

API = "/api/v1"
SEED = "science-earth-third-planet"
ARENA = {"seed_id": SEED}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    connect = socket.socket.connect
    def block(sock, address):
        # asyncio creates its Windows wakeup socket pair over loopback.
        if address[0] in ("127.0.0.1", "::1"):
            return connect(sock, address)
        pytest.fail("external connection attempted")
    monkeypatch.setattr(socket.socket, "connect", block)
    for key in ("GEMINI_API_KEY", "TARGET_GEMINI_API_KEY", "TAVILY_API_KEY", "VERIFIER_GEMINI_API_KEY",
                "REPAIR_GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(ApiConfig(max_queued_jobs=1), tmp_path)) as c:
        yield c


def submit(client, kind="arena", payload=None):
    response = client.post(f"{API}/{kind}/run", json=ARENA if payload is None else payload)
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["status"] == "queued"
    return API + "/jobs/" + job["job_id"]


def poll(client, url):
    end = time.monotonic() + 12
    while time.monotonic() < end:
        job = client.get(url).json()
        if job["finished_at"]:
            assert job["gemini_attempts"] == job["tavily_attempts"] == 0
            return job
        time.sleep(.01)
    pytest.fail("Job did not finish")


def complete(client, *args):
    job = poll(client, submit(client, *args))
    assert job["status"] == "completed", job
    key, = job["report_ids"]
    response = client.get(f"{API}/reports/{key}")
    assert response.status_code == 200
    return key, response.json()["data"]


def test_startup(client):
    assert client.get(API + "/health").json() == {"status": "ok"}
    caps = client.get(API + "/capabilities").json()
    assert not any(caps["live_ready"].values())
    assert not any(caps["providers_configured"].values())
    assert len(caps["languages"]) == 3
    assert len(client.get("/openapi.json").json()["paths"]) == 13
    seeds = client.get(API + "/seeds?language=english&category=science").json()
    assert seeds and all(s["category"] == "science" for s in seeds)
    assert client.get(API + "/seeds/" + SEED).json() in seeds
    assert client.post(API + "/arena/run", json={"seed_id": "unknown"}).status_code == 404


@pytest.mark.parametrize("language", ["english", "hindi", "hinglish"])
def test_workflow_and_saved_provenance(client, language):
    key, data = complete(client, "arena", dict(ARENA, language=language))
    assert data["language"] == language and data["synthetic"]
    assert data["baseline"]["target"]["raw_response"]
    assert data["rounds"][0]["trace"]["verification"]["results"]
    assert not data["benchmark_eligible"]
    job = client.get(API + "/jobs").json()[0]
    assert "adversarial_target" in job["completed_stages"] and job["elapsed_seconds"] > 0
    assert complete(client, "arena", {"mode": "saved", "report_id": key}) == (key, data)
    assert len(client.get(API + "/reports").json()) == 1


def test_downstream(client):
    key, arena = complete(client)
    source = {"arena_report_id": key, "execution_id": arena["rounds"][0]["trace"]["target"]["execution_id"]}
    vid, verification = complete(client, "verification", source)
    assert verification["provider_configuration"]["provider"] == "mock"
    assert verification["results"][0]["factual_verdict"] == "not_verified"
    rid, repair = complete(client, "repair", source)
    assert repair["original_execution_id"] == source["execution_id"]
    assert repair["synthetic"] and not repair["benchmark_eligible"]
    bid, bench = complete(client, "benchmark", {"mode": "saved", "arena_ids": [key], "repair_ids": [rid]})
    assert bench["new_api_attempts"] == bench["overall"]["eligible"] == 0
    assert all(rate["value"] is None for rate in bench["overall"]["rates"].values() if not rate["denominator"])
    for kind, identifier in (("verification", vid), ("repair", rid), ("benchmark", bid)):
        assert complete(client, kind, {"mode": "saved", "report_id": identifier})[0] == identifier


@pytest.mark.parametrize("payload", [
    {"mode": "automatic"}, {"max_rounds": 4}, {"max_rounds": True}, {"question": "test"},
    {"model": "fallback"}, {"provider_url": "http://example.invalid"}, {"mode": "live"},
    {"mode": "saved", "report_id": "../.env"}, {"max_search_attempts": 1},
])
def test_invalid(client, payload):
    response = client.post(API + "/arena/run", json={**ARENA, **payload})
    assert response.status_code == 422 and response.json() == {"error": "invalid_request"}


def test_cors_and_size(client):
    for origin, allowed in (("http://localhost:5173", True), ("https://unknown.invalid", False)):
        r = client.options(API + "/arena/run", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        assert (r.headers.get("access-control-allow-origin") == origin) == allowed
    assert client.post(API + "/arena/run", json={"seed_id": "a" * 17000}).status_code == 413
    with pytest.raises(ValueError):
        ApiConfig(allowed_origins=["*"])


def test_live_closed(client, tmp_path):
    payload = dict(ARENA, mode="live", max_gemini_attempts=100, max_search_attempts=10)
    assert client.post(API + "/arena/run", json=payload).status_code == 403
    with TestClient(create_app(ApiConfig(enable_live=True), tmp_path)) as c:
        r = c.post(API + "/arena/run", json=payload)
        assert r.status_code == 409 and r.json()["error"] == "provider_not_configured"
        assert not c.get(API + "/jobs").json()


def test_reports_and_credentials(client, tmp_path):
    secret = "test-only-sensitive-value"
    client.app.state.operations.reports.keys.append(secret)
    key, _ = complete(client)
    folder = tmp_path / "generated_arena"
    original, = folder.glob("*.json")
    content = original.read_bytes()
    (folder / "duplicate.json").write_bytes(content)
    (folder / "bad.json").write_bytes(b"{")
    (folder / "unsafe.json").write_bytes(content.replace(SEED.encode(), secret.encode()))
    assert len(client.get(API + "/reports").json()) == 2
    for path in ("reports/%2e%2e%2f.env", "reports/..%5C.env", "reports/" + "a"*64):
        assert client.get(API + "/" + path).status_code in (404, 422)
    for url in (API + "/reports/" + key, API + "/capabilities", "/openapi.json"):
        assert secret not in client.get(url).text
    assert secret not in client.post(API + "/arena/run", json={"token": secret}).text
    assert original.read_bytes() == content


def test_link_escape(client, tmp_path, monkeypatch):
    complete(client)
    folder = tmp_path / "generated_arena"
    original, = folder.glob("*.json")
    outside = tmp_path / "elsewhere.json"
    original.rename(outside)
    try:
        original.symlink_to(outside)
    except OSError:
        # Windows can disallow creating symlinks. Exercise the same rejection branch.
        original.write_bytes(outside.read_bytes())
        monkeypatch.setattr("api.reports.linked", lambda p: p == original)
    assert client.get(API + "/reports").json() == []


def test_cancel_and_capacity(client, monkeypatch):
    entered, release = Event(), Event()
    original = Pipeline.target
    def waiting(self, *args):
        entered.set()
        assert release.wait(5)
        return original(self, *args)
    monkeypatch.setattr(Pipeline, "target", waiting)
    current = submit(client)
    try:
        assert entered.wait(5)
        assert client.get(current).json()["stage"] == "baseline_target"
        queued = submit(client)
        assert client.post(API + "/arena/run", json=ARENA).status_code == 429
        assert client.post(queued + "/cancel").json()["status"] == "cancelled"
        assert client.post(current + "/cancel").json()["status"] == "cancelling"
    finally:
        release.set()
    job = poll(client, current)
    assert job["status"] == "cancelled"
    report = client.get(API + "/reports/" + job["report_ids"][0]).json()["data"]
    assert report["baseline"]["target"] and not report["baseline"]["extraction"]


@pytest.mark.parametrize("code", [429, 503, 504])
def test_partial_provider_failure(client, monkeypatch, code):
    original = Pipeline.target
    def simulate(self, prompt, exploratory):
        target, experiment = original(self, prompt, exploratory)
        if prompt:
            target.status = ExecutionStatus.FAILED
            target.raw_response = None
            target.error_category = "transient_error"
            target.request_diagnostics = [TargetRequestDiagnostic(
                requested_model_id=target.requested_model_id, request_latency_seconds=1,
                attempt_number=1, http_status_code=code)]
        return target, experiment
    monkeypatch.setattr(Pipeline, "target", simulate)
    job = poll(client, submit(client))
    assert job["status"] == "partial" and job["error"] == f"provider_{code}"
    data = client.get(API + "/reports/" + job["report_ids"][0]).json()["data"]
    assert data["baseline"]["verification"]
    assert data["rounds"][0]["outcome"] == "execution_failed"


def test_sanitized_failure(client, monkeypatch):
    def fail(*args):
        raise RuntimeError("private failure detail")
    monkeypatch.setattr(Pipeline, "target", fail)
    job = poll(client, submit(client))
    assert job["error"] == "internal_error" and "private" not in str(job)


def test_time_limit_preserves_checkpoint(client, monkeypatch):
    def expire(self, *args):
        self.ledger.started -= 10
        self.ledger.check()
    monkeypatch.setattr(Pipeline, "target", expire)
    job = poll(client, submit(client, "arena", dict(ARENA, max_seconds=1)))
    assert job["status"] == "partial" and job["error"] == "time_limit"
    assert job["report_ids"]


def test_server_caps_without_dispatch(tmp_path, monkeypatch):
    from engines.arena_orchestrator import Arena
    # The fake runner inspects effective limits without constructing a provider.
    monkeypatch.setenv("GEMINI_API_KEY", "offline-test-value")
    monkeypatch.setenv("TAVILY_API_KEY", "offline-test-search")
    for key in ("GEMINI_MODEL", "TARGET_MODEL", "VERIFIER_MODEL"):
        monkeypatch.setenv(key, "configured-only")
    def stop(self):
        self.report.stop_reason = "target_budget_exhausted"
        self.persist()
        return self.report
    monkeypatch.setattr(Arena, "run", stop)
    config = ApiConfig(enable_live=True, max_gemini_attempts=3, max_search_attempts=1, max_job_seconds=7)
    with TestClient(create_app(config, tmp_path)) as c:
        body = dict(ARENA, mode="live", max_gemini_attempts=40, max_search_attempts=20)
        job = poll(c, submit(c, "arena", body))
        assert job["error"] == "budget_exhausted"
        response = c.get(API + "/reports/" + job["report_ids"][0])
        assert "offline-test" not in response.text and "offline-test" not in c.get(API + "/capabilities").text
        limits = response.json()["data"]["limits"]
        assert (limits["max_gemini_attempts"], limits["max_search_attempts"], limits["max_seconds"]) == (3, 1, 7)


def test_cancellation_at_reservation():
    from core.adaptive_config import Ledger, Limits, StopArena, Usage
    event = Event()
    ledger = Ledger(Limits(max_gemini_attempts=1), Usage(), event.set, event.is_set)
    ledger.on_stage = lambda name: None
    with pytest.raises(StopArena, match="cancelled"):
        ledger.requests("target").consume()
    assert ledger.usage.gemini == 0


def test_missing_and_cross_type_reports(client):
    key, _ = complete(client)
    for identifier in (key, "0" * 64):
        r = client.post(API + "/repair/run", json={"mode": "saved", "report_id": identifier})
        assert r.status_code == 404 and r.json()["error"] == "report_not_found"
    assert client.get(API + "/jobs/" + "0" * 32).status_code == 404
