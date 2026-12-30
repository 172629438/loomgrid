# -*- coding: utf-8 -*-
"""Ultra 残留符号迁移的回归（2026-12-26）：告警静默 / 批量项目。"""
from __future__ import annotations

from pro_max.analysis.legacy_symbols import (
    _cleanup_orphan_tempfiles,
    batch_process_projects,
    is_warning_muted,
    mute_warning,
)


class _FakeConfig:
    def __init__(self):
        self.app = {}

    def app_set(self, key, default=None):
        return self.app.get(key, default)

    def set_app(self, key, value):
        self.app[key] = value


def test_mute_warning_roundtrip():
    cfg = _FakeConfig()
    assert is_warning_muted("price_stale", cfg) is False
    mute_warning("price_stale", cfg)
    assert is_warning_muted("price_stale", cfg) is True
    # 重复静默不重复入表
    mute_warning("price_stale", cfg)
    assert cfg.app["muted_warnings"] == ["price_stale"]
    # config 为 None 时恒 False
    assert is_warning_muted("price_stale", None) is False


def test_batch_process_projects_scan(tmp_path, monkeypatch):
    from services import config as cfgmod

    monkeypatch.setattr(cfgmod.Config, "FILE", str(tmp_path / "cfg.json"), raising=False)
    monkeypatch.setattr(cfgmod.Config, "BACKUP_DIR", str(tmp_path / "bk"), raising=False)

    proj = tmp_path / "proj_a"
    proj.mkdir()
    (proj / "load.csv").write_text("a,b\n1,2\n", encoding="utf-8")

    missing = tmp_path / "nope"

    out = batch_process_projects([str(proj), str(missing)])
    assert any("proj_a" in s and "1个文件" in s for s in out["success"])
    assert any("nope" in s and "目录不存在" in s for s in out["failed"])
    assert (proj / "output").is_dir()


def test_batch_process_projects_empty_dir(tmp_path, monkeypatch):
    from services import config as cfgmod

    monkeypatch.setattr(cfgmod.Config, "FILE", str(tmp_path / "cfg.json"), raising=False)
    monkeypatch.setattr(cfgmod.Config, "BACKUP_DIR", str(tmp_path / "bk"), raising=False)

    empty = tmp_path / "empty"
    empty.mkdir()

    out = batch_process_projects([str(empty)])
    assert out["success"] == []
    assert any("无数据文件" in s for s in out["failed"])


def test_cleanup_orphan_tempfiles(tmp_path):
    (tmp_path / "loadcurve_x.tmp").write_text("x", encoding="utf-8")
    (tmp_path / "keep.txt").write_text("k", encoding="utf-8")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "loadcurve_y.tmp").write_text("y", encoding="utf-8")

    n = _cleanup_orphan_tempfiles([str(tmp_path)])
    assert n == 2
    assert not (tmp_path / "loadcurve_x.tmp").exists()
    assert (tmp_path / "keep.txt").exists()
    assert not (sub / "loadcurve_y.tmp").exists()
