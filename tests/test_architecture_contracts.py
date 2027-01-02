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


# ── 2026-12-31 全仓打磨回归：静默异常台账 / QML 懒加载 / qml_kit 无障碍 / i18n 扫描 / tests ruff ──
"""全仓打磨回归：静默异常台账、QML 懒加载、qml_kit 无障碍、i18n 扫描、tests ruff 门禁。"""

import importlib.util
import subprocess
import sys



def _load_tool(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _chk_silent_except_baseline_does_not_regress():
    mod = _load_tool("audit_silent_except")
    rows = mod.scan()
    assert len(rows) <= 113, f"pass-only except 回涨到 {len(rows)}（先用 tools/audit_silent_except.py 定位）"


def _chk_critical_silent_excepts_now_log():
    checks = {
        "pro_max/bridge/professional.py": ("按模式 %s 打开专业分析窗口失败", "应用光伏匹配结果失败", "应用仿真配置失败"),
        "pro_max/bridge/app.py": ("工具菜单回落动作 %s 执行失败", "预览界面关闭失败"),
        "pro_max/app_services.py": ("数据覆写后清理诊断缓存失败（可能显示旧诊断）：%s",),
        "pro_max/solution/pipeline.py": ("项目台账写入失败：%s",),
        "pro/pipeline/runner.py": ("读取映射超时设置失败，回退 %.0fs：%s",),
    }
    for rel, tokens in checks.items():
        text = (ROOT / rel).read_text(encoding="utf-8")
        for tok in tokens:
            assert tok in text, (rel, tok)


def _chk_main_qml_lazy_loads_solution_wizard():
    main = (ROOT / "pro_max" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert "solutionWizardLoader" in main
    assert "active: false" in main
    assert "function openSolutionWizard()" in main
    assert "win.openSolutionWizard()" in main
    assert "        id: solutionWizard\n" not in main       # 不再启动即实例化 ApplicationWindow
    assert 'import "solution"' not in main


def _chk_qml_kit_components_expose_accessible_names():
    kit = ROOT / "qml_kit"
    for name in ("LgButton", "LgTextField", "LgCheck", "LgRadio", "LgCombo", "LgSlider", "LgSpin", "LgMenuItem"):
        text = (kit / f"{name}.qml").read_text(encoding="utf-8")
        assert "Accessible.name:" in text, name


def _chk_i18n_scan_reports_solution_wizard_fully_wrapped():
    mod = _load_tool("i18n_scan")
    rows = {r["file"]: r for r in mod.scan()}
    row = rows["pro_max/qml/solution/SolutionWizard.qml"]
    assert row["total"] >= 100 and row["missing"] == 0
    assert sum(r["wrapped"] for r in rows.values()) >= 125


def _chk_tests_dir_is_ruff_clean():
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "tests"], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    assert r.returncode == 0, (r.stdout or r.stderr)[-800:]


def _chk_perf_harness_matches_app_context():
    text = (ROOT / "tools" / "perf_pro_max.py").read_text(encoding="utf-8")
    assert "setContextProperty('solution', _solution)" in text
    assert "from pro_max.bridge.solution_bridge import SolutionBridge" in text

def test_repo_polish_regressions():
    """一条测试跑完 7 个全仓打磨回归断言（合并测试项，避免多用测试项）。"""
    _chk_silent_except_baseline_does_not_regress()
    _chk_critical_silent_excepts_now_log()
    _chk_main_qml_lazy_loads_solution_wizard()
    _chk_qml_kit_components_expose_accessible_names()
    _chk_i18n_scan_reports_solution_wizard_fully_wrapped()
    _chk_tests_dir_is_ruff_clean()
    _chk_perf_harness_matches_app_context()
    _chk_round2_deliverables()

def _chk_round2_deliverables():
    """第二轮打磨的产物/接线存在性（i18n 构建、翻译装载、无障碍盘点、SolutionWizard Esc）。"""
    for rel in ("tools/i18n_build.py", "tools/qml_a11y_scan.py", "lgui/i18n.py",
                "translations/loomgrid_zh_CN.ts", "translations/loomgrid_zh_CN.qm",
                "docs/KEYBOARD-A11Y.md"):
        assert (ROOT / rel).is_file(), rel
    assert (ROOT / "translations" / "loomgrid_zh_CN.qm").stat().st_size > 0
    for app in ("pro/app.py", "pro_max/app.py"):
        assert "install_translator(app)" in (ROOT / app).read_text(encoding="utf-8"), app
    wiz = (ROOT / "pro_max" / "qml" / "solution" / "SolutionWizard.qml").read_text(encoding="utf-8")
    assert 'sequence: "Escape"' in wiz and "!assumePopup.opened" in wiz
    i18n = (ROOT / "tools" / "i18n_scan.py")
    assert i18n.is_file()

