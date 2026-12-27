# -*- coding: utf-8 -*-
"""打包脚本回归：目标裁剪、LICENSE 随包、运行时产物不进 zip。"""
from __future__ import annotations

import zipfile
from pathlib import Path


def test_release_targets_include_license_and_no_cross_collection():
    from tools import pack_ui_exe as pack

    for key, other in (("pro", "pro_max"), ("pro_max", "pro")):
        assert other not in pack.collect_packages(key)
        assert key in pack.collect_packages(key)
        data = {src for src, _dest in pack.TARGETS[key]["data"]}
        assert "LICENSE" in data, f"{key} 打包缺少 LICENSE"


def test_runtime_artifacts_are_excluded_from_zip():
    from tools import pack_ui_exe as pack

    for rel in (
        "column_mapping_config.json",
        "config_backups/old.json",
        "e2e_pro_report.json",
        "session.log",
        "_internal/build_release/e2e_promax_report.json",
    ):
        assert pack._should_skip(rel), rel

    assert not pack._should_skip("LoomGrid-Pro.exe")
    assert not pack._should_skip("_internal/pro/qml/Main.qml")


def test_make_release_zip_has_top_dir_and_excludes_runtime_artifacts(tmp_path):
    from tools import pack_ui_exe as pack

    dist = tmp_path / "dist"
    src = dist / "LoomGrid-Pro"
    (src / "_internal" / "pro").mkdir(parents=True)
    (src / "config_backups").mkdir()
    (src / "LoomGrid-Pro.exe").write_bytes(b"exe")
    (src / "LICENSE").write_text("MIT", encoding="utf-8")
    (src / "_internal" / "pro" / "Main.qml").write_text("qml", encoding="utf-8")
    (src / "column_mapping_config.json").write_text("{}", encoding="utf-8")
    (src / "config_backups" / "old.json").write_text("{}", encoding="utf-8")
    (src / "session.log").write_text("log", encoding="utf-8")

    zip_path, digest = pack.make_release_zip("pro", "LoomGrid-Pro", str(dist))
    assert Path(zip_path).exists()
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    assert "LoomGrid-Pro/LoomGrid-Pro.exe" in names
    assert "LoomGrid-Pro/LICENSE" in names
    assert "LoomGrid-Pro/_internal/pro/Main.qml" in names
    assert "LoomGrid-Pro/column_mapping_config.json" not in names
    assert "LoomGrid-Pro/session.log" not in names
    assert not any("config_backups" in name for name in names)
    assert len(digest) == 64
