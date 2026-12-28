# -*- coding: utf-8 -*-
"""T-07：/ws/progress 的 pytest 覆盖（原先只有 NEEDS_ENV 的两个 verify 脚本碰它，CI 里不跑）。"""
from __future__ import annotations

import pytest


def test_ws_progress_replays_events_and_closes_on_finish():
    from fastapi.testclient import TestClient

    from api.app import app
    from services.tasks import TASK_STORE

    tid = TASK_STORE.create(kind="export")
    TASK_STORE.emit(tid, "stage", {"name": "scan"})
    TASK_STORE.finish(tid, {"ok": True, "done": 1})

    client = TestClient(app)
    with client.websocket_connect("/ws/progress?task_id=" + tid) as ws:
        first = ws.receive_json()
        second = ws.receive_json()

    assert first["seq"] == 1 and first["type"] == "stage"
    assert second["seq"] == 2 and second["type"] == "done"
    assert second["payload"]["ok"] is True


def test_ws_progress_unknown_task_reports_error():
    from fastapi.testclient import TestClient

    from api.app import app

    client = TestClient(app)
    with client.websocket_connect("/ws/progress?task_id=nope") as ws:
        msg = ws.receive_json()
    assert msg["type"] == "stage.error"
    assert "任务不存在" in msg["payload"]["error"]


def test_ws_progress_requires_token_when_configured(monkeypatch):
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    from api.app import app

    monkeypatch.setenv("LGM_API_TOKEN", "secret-token")
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/progress?task_id=x") as ws:
            ws.receive_json()
    assert exc.value.code == 1008
