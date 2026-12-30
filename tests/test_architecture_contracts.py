# -*- coding: utf-8 -*-
"""架构契约：分层边界与共享资产单一真源。"""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SHARED_QML_KIT = (
    "LgCheck.qml", "LgCombo.qml", "LgMenu.qml", "LgMenuItem.qml",
    "LgPopupIn.qml", "LgPopupOut.qml", "LgRadio.qml", "LgSlider.qml",
    "LgSpin.qml", "LgTextField.qml", "LgWindowFade.qml", "LgButton.qml",
    "StrategyStudio.qml", "StrategyStudioChart.qml",
)


def _app_py_files(app: str):
    for path in (ROOT / app).rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        yield path


def test_apps_never_import_each_other() -> None:
    """Pro 与 Pro Max 是两条并列产品线：只共享 core/services/plotting/algorithms/lgui。"""
    for app, other in (("pro", "pro_max"), ("pro_max", "pro")):
        offenders = []
        for path in _app_py_files(app):
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
            for node in ast.walk(tree):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module]
                for mod in modules:
                    if mod == other or mod.startswith(other + "."):
                        offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}: {mod}")
        assert not offenders, "跨应用 import：" + "; ".join(offenders)


def test_batch_policy_lives_in_shared_services() -> None:
    """并行度策略是两端共用的服务，不再挂靠在 pro 包里。"""
    assert (ROOT / "services" / "batch_policy.py").is_file()
    assert not (ROOT / "pro" / "pipeline" / "batch_policy.py").exists()
    for path in list(_app_py_files("pro")) + list(_app_py_files("pro_max")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "pipeline.batch_policy" not in text, path


def test_shared_qml_kit_is_single_source() -> None:
    """两端逐字相同的 QML 组件只在 qml_kit 存一份；应用目录不留副本。"""
    kit_dir = ROOT / "qml_kit"
    names = [name[:-4] for name in SHARED_QML_KIT]
    for name in SHARED_QML_KIT:
        assert (kit_dir / name).is_file(), name
        for app in ("pro", "pro_max"):
            assert not (ROOT / app / "qml" / name).exists(), (app, name)
            assert not (ROOT / app / "qml" / "strategy" / name).exists(), (app, name)
    uses = re.compile(r"\b(" + "|".join(names) + r")\b")
    for app in ("pro", "pro_max"):
        for path in (ROOT / app / "qml").rglob("*.qml"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            if not uses.search(text):
                continue
            expected = "../" * len(path.relative_to(ROOT).parent.parts) + "qml_kit"
            assert f'import "{expected}"' in text, f"{path.relative_to(ROOT)} 缺 {expected}"
            assert (path.parent / expected).resolve() == kit_dir.resolve()


def test_packaging_ships_the_shared_kit_for_both_apps() -> None:
    from tools import pack_ui_exe as pack

    for key in ("pro", "pro_max"):
        data = {src for src, _dest in pack.TARGETS[key]["data"]}
        assert "qml_kit" in data, key


def test_preview_cache_capacity_has_one_source() -> None:
    """预览图缓存上限只有一处来源 Provider.CAPACITY；scheduler 默认跟随它（两端都不许再写死 100）。"""
    import importlib
    import inspect

    for app in ("pro", "pro_max"):
        provider = importlib.import_module(f"{app}.imaging.provider")
        scheduler = importlib.import_module(f"{app}.imaging.scheduler")
        assert provider.PreviewImageProvider.CAPACITY == 64
        source = inspect.getsource(scheduler.PreviewScheduler.__init__)
        assert "CAPACITY" in source
        sig = inspect.signature(scheduler.PreviewScheduler.__init__)
        assert sig.parameters["max_cache"].default is None


def test_shared_pipeline_is_single_source() -> None:
    """stages / workers / headless / cache 的共享实现在 services.pipeline，两端只留薄适配。"""
    shared = ROOT / "services" / "pipeline"
    for name in ("stages.py", "workers.py", "headless.py", "cache.py"):
        assert (shared / name).is_file(), name
    for app in ("pro", "pro_max"):
        for name in ("stages.py", "workers.py", "headless.py"):
            path = ROOT / app / "pipeline" / name
            assert path.is_file(), path
            assert len(path.read_text(encoding="utf-8").splitlines()) < 90, path
        assert not (ROOT / app / "pipeline" / "cache.py").exists()
        runner = (ROOT / app / "pipeline" / "runner.py").read_text(encoding="utf-8")
        assert "from services.pipeline.cache import ThreadSafeCache" in runner


def test_pro_max_preview_and_export_share_one_render_source() -> None:
    """Pro Max：预览缩略图（imaging/render.py）与导出同走 ultra_plot._draw_curves_core。"""
    render = (ROOT / "pro_max" / "imaging" / "render.py").read_text(encoding="utf-8")
    assert "ultra_plot._draw_curves_core" in render
    assert "from plotting.curves import _draw_curves_core" not in render
    app_services = (ROOT / "pro_max" / "app_services.py").read_text(encoding="utf-8")
    assert 'draw_module="pro_max.plot.ultra_plot"' in app_services
    for path in (ROOT / "pro_max").rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "from plotting.curves import" not in text, path
