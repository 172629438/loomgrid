# -*- coding: utf-8 -*-
"""API 层修复回归测试。

覆盖：
1. 模拟 session 走 /api/export/run 批量导出（统一取数入口，产出 PNG 无错误）
2. /api/ingest/upload 大小上限（LGM_MAX_UPLOAD_MB，超限返回 INGEST_TOO_LARGE）
3. POSIX 系统目录保护（_forbidden_roots 跨平台，allow/inspect 一致拒绝）
4. 本地 API 安全边界（LGM_ALLOWED_ORIGINS 覆盖、LGM_API_TOKEN 可选门禁）
5. /api/calc/spaces 文档串与当前口径一致（B/C 不乘效率、seg_dt 示例正确）
"""
from __future__ import annotations

import asyncio
import io
import os
import time
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import api.routes_ingest as routes_ingest
from api.app import app

CLIENT = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_optional_env(monkeypatch):
    for key in ("LGM_API_TOKEN", "LGM_ALLOWED_ORIGINS", "LGM_MAX_UPLOAD_MB"):
        monkeypatch.delenv(key, raising=False)


def _wait_export(task_id: str, timeout: float = 60.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = CLIENT.get("/api/export/status", params={"task_id": task_id}).json()
        assert body.get("ok"), body
        data = body["data"]
        if data.get("status") in ("done", "error"):
            return data
        time.sleep(0.05)
    pytest.fail(f"导出任务超时：{task_id}")


def _preflight(origin: str, req_headers: str | None = None):
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
    }
    if req_headers:
        headers["Access-Control-Request-Headers"] = req_headers
    return CLIENT.options("/api/ingest/inspect", headers=headers)


# ── 1. 模拟 session 导出 ───────────────────────────────────

def _make_simulated_session() -> tuple[str, str, str]:
    marker = "test-" + uuid.uuid4().hex
    original_id = "orig-" + marker
    routes_ingest.put_session(original_id, {
        "path": "", "sheet": "", "source": "test", "mapping": {},
        "groups": [], "test_marker": marker,
    })

    n_days, n_points = 3, 96
    time_labels = [f"{i // 4:02d}:{(i % 4) * 15:02d}" for i in range(n_points)]
    date_labels = [f"2026-01-{d:02d}" for d in range(1, n_days + 1)]
    arr = [[500.0 + 10.0 * (i % 8) for i in range(n_points)]
           for _ in range(n_days)]

    body = CLIENT.post("/api/simulate/apply", json={
        "original_session_id": original_id,
        "load_array": arr,
        "time_labels": time_labels,
        "date_labels": date_labels,
        "industry": "电子制造",
        "seed": 123,
        "asset": "模拟测试",
    }).json()
    assert body["ok"] is True, body
    return marker, original_id, body["data"]["session_id"]


def test_simulated_session_export_produces_png(tmp_path):
    marker, original_id, sim_id = _make_simulated_session()
    out_dir = tmp_path / "export-out"
    try:
        body = CLIENT.post("/api/export/run", json={
            "session_id": sim_id,
            "output_dir": str(out_dir),
            "title_template": "{table_no}_{year_month}",
            "filename_template": "{table_no}_{year_month}",
        }).json()
        assert body["ok"] is True, body

        st = _wait_export(body["data"]["task_id"])
        assert st["status"] == "done", st
        res = st["result"]
        assert res["failed"] == [], res
        assert res["groups_failed"] == 0, res
        assert res["groups_succeeded"] == 1, res
        assert res["succeeded"] == len(res["files"]) >= 1, res
        assert any(a["kind"] == "chart" for a in res["artifacts"]), res

        pngs = sorted(out_dir.glob("*.png"))
        assert pngs, res
        raw = pngs[0].read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(raw) > 100
        assert (out_dir / res["report"]).is_file()
    finally:
        CLIENT.post("/api/simulate/revert", json={"original_session_id": original_id})
        routes_ingest.drop_sessions_where(
            lambda s: s.get("test_marker") == marker)


def test_export_failure_keeps_error_and_diag(tmp_path):
    marker = "test-" + uuid.uuid4().hex
    sid = "missing-" + marker
    missing = tmp_path / "missing.xlsx"
    routes_ingest.put_session(sid, {
        "path": str(missing),
        "sheet": "Sheet1",
        "mapping": {},
        "test_marker": marker,
        "groups": [{
            "file_path": str(missing),
            "sheet_name": "Sheet1",
            "asset_value": "缺失资产",
            "month_str": "2026-01",
            "date_count": 3,
            "time_points": 2,
            "min_val": 0.0,
            "max_val": 1.0,
            "mapping": {
                "date_col": "日期",
                "load_col": ["00:00", "00:15"],
                "format_type": "wide",
            },
        }],
    })
    out_dir = tmp_path / "fail-out"
    try:
        body = CLIENT.post("/api/export/run", json={
            "session_id": sid,
            "output_dir": str(out_dir),
        }).json()
        assert body["ok"] is True, body
        st = _wait_export(body["data"]["task_id"])
        assert st["status"] == "done", st
        res = st["result"]
        assert res["groups_succeeded"] == 0
        assert res["groups_failed"] >= 1
        assert res["failed"], res
        first = res["failed"][0]
        assert first["group"] == 0
        assert first["error"]
        diag = first["diag"]
        assert diag["file_path"] == str(missing)
        assert diag["date_col"] == "日期"
        assert diag["format_type"] == "wide"
    finally:
        routes_ingest.drop_sessions_where(
            lambda s: s.get("test_marker") == marker)


# ── 2. 上传大小上限 ─────────────────────────────────────────

def test_max_upload_limit_default_and_fallback(monkeypatch):
    assert routes_ingest._max_upload_limit() == (100 * 1024 * 1024, 100.0)
    monkeypatch.setenv("LGM_MAX_UPLOAD_MB", "not-a-number")
    assert routes_ingest._max_upload_limit() == (100 * 1024 * 1024, 100.0)
    monkeypatch.setenv("LGM_MAX_UPLOAD_MB", "-5")
    assert routes_ingest._max_upload_limit() == (100 * 1024 * 1024, 100.0)
    monkeypatch.setenv("LGM_MAX_UPLOAD_MB", "0.01")
    assert routes_ingest._max_upload_limit() == (int(0.01 * 1024 * 1024), 0.01)


def test_upload_rejects_oversized_file(monkeypatch):
    monkeypatch.setenv("LGM_MAX_UPLOAD_MB", "0.01")
    limit_bytes, limit_mb = routes_ingest._max_upload_limit()
    content = b"date,load\n" + b"2026-01-01,100\n" * 2000
    assert len(content) > limit_bytes

    name = f"big-{uuid.uuid4().hex}.csv"
    r = CLIENT.post("/api/ingest/upload",
                    files={"file": (name, content, "text/csv")})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    err = body["error"]
    assert err["code"] == "INGEST_TOO_LARGE"
    assert err["detail"]["limit_bytes"] == limit_bytes
    assert err["detail"]["limit_mb"] == limit_mb
    dest = os.path.join(routes_ingest._UPLOAD_DIR, name)
    assert not os.path.exists(dest)


def test_upload_accepts_file_under_limit(monkeypatch):
    monkeypatch.setenv("LGM_MAX_UPLOAD_MB", "0.01")
    content = b"date,load\n2026-01-01,100\n" * 20
    name = f"small-{uuid.uuid4().hex}.csv"
    body = CLIENT.post("/api/ingest/upload",
                       files={"file": (name, content, "text/csv")}).json()
    assert body["ok"] is True, body
    assert body["data"]["size"] == len(content)
    path = body["data"]["path"]
    assert os.path.isfile(path)
    try:
        with open(path, "rb") as f:
            assert f.read() == content
    finally:
        os.remove(path)


def test_upload_stops_reading_when_size_unknown(monkeypatch):
    monkeypatch.setenv("LGM_MAX_UPLOAD_MB", "0.001")
    limit_bytes, _ = routes_ingest._max_upload_limit()
    payload = b"x" * (limit_bytes * 10)

    class _FakeUpload:
        filename = f"fake-{uuid.uuid4().hex}.csv"
        size = None

        def __init__(self, data: bytes):
            self._buf = io.BytesIO(data)

        async def read(self, n: int = -1) -> bytes:
            return self._buf.read(n)

        async def close(self) -> None:
            pass

    fake = _FakeUpload(payload)
    body = asyncio.run(routes_ingest.upload(fake))
    assert body["ok"] is False
    assert body["error"]["code"] == "INGEST_TOO_LARGE"
    # 只读到 limit+1 就停，剩余内容没被读入
    assert fake._buf.tell() == limit_bytes + 1
    assert not os.path.exists(
        os.path.join(routes_ingest._UPLOAD_DIR, fake.filename))


# ── 3. POSIX 系统目录保护 ───────────────────────────────────

def test_forbidden_roots_posix_and_windows(monkeypatch):
    fake_posix = SimpleNamespace(name="posix", environ={})
    monkeypatch.setattr(routes_ingest, "os", fake_posix)
    roots = routes_ingest._forbidden_roots()
    for p in ("/etc", "/usr", "/bin", "/sbin", "/boot", "/sys", "/proc", "/dev"):
        assert p in roots

    win_env = {
        "SystemRoot": r"C:\Windows",
        "ProgramFiles": r"C:\Program Files",
        "ProgramFiles(x86)": r"C:\Program Files (x86)",
        "ProgramData": r"C:\ProgramData",
    }
    fake_nt = SimpleNamespace(name="nt", environ=win_env)
    monkeypatch.setattr(routes_ingest, "os", fake_nt)
    roots = routes_ingest._forbidden_roots()
    assert roots == list(win_env.values())
    assert not any(r.startswith("/") for r in roots)


def test_allow_and_inspect_reject_simulated_system_root(tmp_path, monkeypatch):
    sim_root = tmp_path / "fake-system-root"
    sim_root.mkdir()
    target = sim_root / "data.csv"
    target.write_text("date,load\n2026-01-01,100\n", encoding="utf-8")

    monkeypatch.setattr(routes_ingest, "_forbidden_roots", lambda: [str(sim_root)])

    body = CLIENT.post("/api/ingest/allow", json={"paths": [str(target)]}).json()
    assert body["ok"] is True, body
    assert body["data"]["added"] == []
    assert str(target) in body["data"]["rejected"]
    assert "系统目录" in body["data"]["reasons"][str(target)]

    # 即使该目录被声明为可信根，inspect 也必须拒绝系统目录
    monkeypatch.setattr(routes_ingest, "_EXTRA_ROOTS", [str(sim_root)])
    body2 = CLIENT.post("/api/ingest/inspect", json={"path": str(target)}).json()
    assert body2["ok"] is False
    assert body2["error"]["code"] == "INGEST_PATH_FORBIDDEN"


# ── 4. CORS 与 API Token ────────────────────────────────────

def test_cors_defaults_unchanged():
    r = _preflight("http://127.0.0.1:8899")
    assert r.headers.get("access-control-allow-origin") == "http://127.0.0.1:8899"
    # v0.6.1 S-02：默认不允许 Origin: null（sandbox iframe 可利用）
    assert (_preflight("null").headers.get("access-control-allow-origin") or "") == ""
    r = _preflight("http://evil.example.com")
    allow = r.headers.get("access-control-allow-origin") or ""
    assert "evil" not in allow


def test_cors_env_override(monkeypatch):
    monkeypatch.setenv("LGM_ALLOWED_ORIGINS", "http://127.0.0.1:9999, null")
    r = _preflight("http://127.0.0.1:9999")
    assert r.headers.get("access-control-allow-origin") == "http://127.0.0.1:9999"
    r = _preflight("null")
    assert r.headers.get("access-control-allow-origin") == "null"
    r = _preflight("http://127.0.0.1:8899")
    allow = r.headers.get("access-control-allow-origin") or ""
    assert "8899" not in allow


def test_api_token_gate(monkeypatch):
    # 未设置：保持旧行为
    r = CLIENT.get("/api/simulate/templates")
    assert r.status_code == 200 and r.json()["ok"] is True

    monkeypatch.setenv("LGM_API_TOKEN", "s3cret-token")
    # health 放行
    r = CLIENT.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] is True

    # 缺少 token -> 401 + 统一 Envelope
    r = CLIENT.post("/api/ingest/allow", json={"paths": []})
    assert r.status_code == 401
    body = r.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "API_TOKEN_REQUIRED"

    # 错误 token
    r = CLIENT.get("/api/simulate/templates", headers={"X-API-Token": "wrong"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "API_TOKEN_INVALID"

    # 正确 token
    r = CLIENT.get("/api/simulate/templates",
                   headers={"X-API-Token": "s3cret-token"})
    assert r.status_code == 200 and r.json()["ok"] is True

    # CORS 预检放行，并声明 X-API-Token 可请求
    r = _preflight("http://127.0.0.1:8899", req_headers="x-api-token")
    assert r.headers.get("access-control-allow-origin") == "http://127.0.0.1:8899"
    allow_headers = (r.headers.get("access-control-allow-headers") or "").lower()
    assert "x-api-token" in allow_headers


# ── 5. calc/spaces 文档串 ───────────────────────────────────

def test_calc_spaces_docstring_matches_current_semantics():
    desc = app.openapi()["paths"]["/api/calc/spaces"]["post"]["description"]
    assert "× η" not in desc
    assert "2.875" not in desc
    assert "不乘效率" in desc
    assert "3.0" in desc
    assert "13 个点" in desc
