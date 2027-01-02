# -*- coding: utf-8 -*-
"""QA / 工具 / 文档门禁修复的回归测试（2026-12-29，v0.7 审计修复）。

覆盖：
  · P1-15 缺中文字体告警读取 plotting.fonts.CJK_FONT_MISSING（MonkeyPatch 探测分支）
  · P1-16 exe_deep_test 的 64 位 ctypes 签名 / 旧 e2e 报告清理 / 退出码硬闸门
  · QA-P2-2 pack_ui_exe 打包后字体复制 + 启动冒烟闸门 + 默认不含 e2e
  · QA-P2-1 CI 覆盖率硬门槛 50%
  · QA-P2-6 publish_release 参数化与 view 失败非 0
  · QA-P2-7 pyproject 不再强依赖 loguru（CI 清单仍保留给 GUI 用）
"""
from __future__ import annotations

import json
import os
import sys
import types
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

# Qt 离屏：MainWindowTools 冒烟不需要真显示器。
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_QT_APP = None


def _qapp():
    """Reuse one QGuiApplication for the whole pytest process."""
    global _QT_APP
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance()
    if app is None:
        app = QGuiApplication([])
    _QT_APP = app
    return app


# ── P1-15：缺中文字体告警可达 ─────────────────────────────────────────


def test_cjk_missing_reads_plotting_fonts_flag(monkeypatch):
    from plotting import fonts
    from pro import app as pro_app

    monkeypatch.setattr(fonts, "_get_cached_font", lambda: "DejaVu Sans")
    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", True)
    assert pro_app._cjk_font_missing() is True

    monkeypatch.setattr(fonts, "_get_cached_font", lambda: "Noto Sans SC")
    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", False)
    assert pro_app._cjk_font_missing() is False


def test_cjk_missing_flag_reachable_when_no_font(monkeypatch):
    """旧写法 not bool(_find_cjk_font()) 恒假：回退名 DejaVu Sans 也是真值。"""
    from plotting import fonts
    from pro import app as pro_app

    monkeypatch.setattr(fonts, "_register_local_fonts", lambda: [])
    monkeypatch.setattr(fonts, "_pick_from_installed", lambda: None)
    monkeypatch.setattr(fonts, "_FONT_NAME", None)
    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", False)

    fallback = fonts._find_cjk_font()
    assert fallback == "DejaVu Sans"
    assert fonts.CJK_FONT_MISSING is True
    # 旧判断（not bool(fallback)）确实为 False，证明旧告警不可达
    assert (not bool(fallback)) is False
    # 新 helper 先触发探测再读标记，返回 True
    monkeypatch.setattr(fonts, "_FONT_NAME", None)
    assert pro_app._cjk_font_missing() is True


def test_cjk_missing_false_when_font_found(monkeypatch):
    from plotting import fonts
    from pro import app as pro_app

    monkeypatch.setattr(fonts, "_register_local_fonts", lambda: [])
    monkeypatch.setattr(fonts, "_pick_from_installed", lambda: "Noto Sans SC")
    monkeypatch.setattr(fonts, "_FONT_NAME", None)
    # 故意留一个陈旧的 True：探测成功后必须刷新成 False
    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", True)
    assert pro_app._cjk_font_missing() is False
    assert fonts.CJK_FONT_MISSING is False


def test_bundled_noto_font_is_usable(monkeypatch):
    """仓库自带 NotoSansSC-Regular.otf 存在，_find_cjk_font 能找到中文字体。"""
    from plotting import fonts

    otf = REPO / "assets" / "fonts" / "NotoSansSC-Regular.otf"
    assert otf.is_file() and otf.stat().st_size > 5_000_000
    monkeypatch.setattr(fonts, "_FONT_NAME", None)
    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", True)
    name = fonts._find_cjk_font()
    assert name != "DejaVu Sans"
    assert fonts.CJK_FONT_MISSING is False


def test_pack_copy_bundled_fonts_to_product_root(tmp_path):
    from tools import pack_ui_exe as pack

    dst = Path(pack.copy_bundled_fonts(str(tmp_path), "LoomGrid-Pro"))
    assert dst == tmp_path / "LoomGrid-Pro" / "fonts"
    assert (dst / "NotoSansSC-Regular.otf").stat().st_size > 5_000_000
    assert (dst / "LICENSE-OFL.txt").is_file()


def test_pack_zip_contains_root_fonts(tmp_path):
    from tools import pack_ui_exe as pack

    dist = tmp_path / "dist"
    src = dist / "LoomGrid-Pro"
    (src / "_internal").mkdir(parents=True)
    (src / "LoomGrid-Pro.exe").write_bytes(b"exe")
    pack.copy_bundled_fonts(str(dist), "LoomGrid-Pro")
    zip_path, _digest = pack.make_release_zip("pro", "LoomGrid-Pro", str(dist))
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    assert "LoomGrid-Pro/fonts/NotoSansSC-Regular.otf" in names
    assert "LoomGrid-Pro/fonts/LICENSE-OFL.txt" in names


# ── P1-16：exe_deep_test 硬闸门 ───────────────────────────────────────


def _good_launch():
    return {
        "startup_s": 1.25,
        "alive_after_wait": True,
        "closed_with_wm_close": True,
        "exit_code": 0,
        "title": "LoomGrid Pro",
        "windows": ["LoomGrid Pro"],
    }


def test_launch_ok_requires_wm_close_and_zero_exit():
    from tools import exe_deep_test as probe

    good = _good_launch()
    assert probe.launch_ok(good) is True
    for field, bad in (
        ("exit_code", 1),
        ("exit_code", "timeout->killed"),
        ("exit_code", None),
        ("closed_with_wm_close", False),
        ("startup_s", None),
        ("alive_after_wait", False),
    ):
        d = dict(good)
        d[field] = bad
        assert probe.launch_ok(d) is False, (field, bad)
    assert probe.launch_ok(None) is False


def test_evaluate_app_requires_exit_code_and_e2e_when_requested():
    from tools import exe_deep_test as probe

    info = {"exists": True, "launch": _good_launch()}
    ok, checks = probe.evaluate_app(info, with_e2e=False)
    assert ok is True
    assert checks["exit_code_zero"] and checks["closed_with_wm_close"]

    ok, checks = probe.evaluate_app(info, with_e2e=True)
    assert ok is False and checks["e2e_ok"] is False

    info["frozen_e2e"] = {"ok": True}
    ok, checks = probe.evaluate_app(info, with_e2e=True)
    assert ok is True and checks["e2e_ok"] is True

    ok, checks = probe.evaluate_app({"exists": False}, with_e2e=False)
    assert ok is False and checks["exists"] is False


def test_exe_deep_main_returns_1_when_launch_fails(monkeypatch, tmp_path, capsys):
    from tools import exe_deep_test as probe

    exe = tmp_path / "LoomGrid-Pro.exe"
    exe.write_bytes(b"x")
    monkeypatch.setattr(probe, "find_exe", lambda key: str(exe))
    monkeypatch.setattr(probe, "launch_and_probe", lambda e: _good_launch())

    rc = probe.main(["exe_deep_test.py", "pro"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["pro"]["ok"] is True
    assert out["_summary"]["ok"] is True
    assert out["pro"]["checks"]["exit_code_zero"] is True

    bad = dict(_good_launch(), exit_code=1)
    monkeypatch.setattr(probe, "launch_and_probe", lambda e: bad)
    rc = probe.main(["exe_deep_test.py", "pro"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert out["pro"]["ok"] is False
    assert out["pro"]["checks"]["exit_code_zero"] is False
    assert out["_summary"]["failed"] == ["pro"]


def test_exe_deep_main_accepts_multiple_apps(monkeypatch, tmp_path, capsys):
    from tools import exe_deep_test as probe

    exes = {}
    for key in ("pro", "pro_max"):
        p = tmp_path / (key + ".exe")
        p.write_bytes(b"x")
        exes[key] = str(p)
    monkeypatch.setattr(probe, "find_exe", lambda key: exes[key])
    monkeypatch.setattr(probe, "launch_and_probe", lambda e: _good_launch())
    rc = probe.main(["exe_deep_test.py", "pro", "pro_max"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["_summary"]["apps"].keys() == {"pro", "pro_max"}
    assert out["_summary"]["failed"] == []

def test_exe_deep_main_missing_exe_fails(monkeypatch, tmp_path, capsys):
    from tools import exe_deep_test as probe

    missing = tmp_path / "missing.exe"
    monkeypatch.setattr(probe, "find_exe", lambda key: str(missing))
    rc = probe.main(["exe_deep_test.py", "pro"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert out["pro"]["exists"] is False
    assert out["pro"]["checks"]["exists"] is False


def test_exe_deep_main_with_e2e_requires_e2e_ok(monkeypatch, tmp_path, capsys):
    from tools import exe_deep_test as probe

    exe = tmp_path / "LoomGrid-Pro.exe"
    exe.write_bytes(b"x")
    monkeypatch.setattr(probe, "find_exe", lambda key: str(exe))
    monkeypatch.setattr(probe, "launch_and_probe", lambda e: _good_launch())

    monkeypatch.setattr(probe, "frozen_e2e", lambda e, k: {"ok": False, "error": "boom"})
    rc = probe.main(["exe_deep_test.py", "pro", "--with-e2e"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out["pro"]["checks"]["e2e_ok"] is False

    monkeypatch.setattr(probe, "frozen_e2e",
                        lambda e, k: {"ok": True, "report": {"total": 1, "ok": 1}})
    rc = probe.main(["exe_deep_test.py", "pro", "--with-e2e"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["_summary"]["ok"] is True


def _fake_e2e_tree(tmp_path):
    exe = tmp_path / "LoomGrid-Pro.exe"
    exe.write_bytes(b"x")
    build = tmp_path / "_internal" / "build_release"
    build.mkdir(parents=True)
    return exe, build / "e2e_pro_report.json"


def test_frozen_e2e_deletes_stale_report_before_run(tmp_path, monkeypatch):
    from tools import exe_deep_test as probe

    exe, report = _fake_e2e_tree(tmp_path)
    report.write_text(json.dumps([{"scenario": "normal", "ok": True}]), encoding="utf-8")
    os.utime(report, (1, 1))
    seen = {}

    def fake_run(cmd, capture_output=True, timeout=None):
        seen["report_existed_at_launch"] = report.exists()
        return types.SimpleNamespace(returncode=1, stdout=b"", stderr=b"")

    monkeypatch.setattr(probe.subprocess, "run", fake_run)
    res = probe.frozen_e2e(str(exe), "pro", timeout=5)
    assert seen["report_existed_at_launch"] is False
    assert res["ok"] is False
    assert not report.exists()
    assert "missing" in res.get("error", "")


def test_frozen_e2e_requires_fresh_nonempty_all_pass_report(tmp_path, monkeypatch):
    from tools import exe_deep_test as probe

    exe, report = _fake_e2e_tree(tmp_path)
    rows = [
        {"scenario": "normal", "ok": True, "states": ["done"]},
        {"scenario": "quick", "ok": True, "states": ["done"]},
    ]

    def fake_run_ok(cmd, capture_output=True, timeout=None):
        report.write_text(json.dumps(rows), encoding="utf-8")
        return types.SimpleNamespace(returncode=0, stdout=b"ok", stderr=b"")

    monkeypatch.setattr(probe.subprocess, "run", fake_run_ok)
    res = probe.frozen_e2e(str(exe), "pro", timeout=5)
    assert res["ok"] is True
    assert res["report_fresh"] is True
    assert res["report"]["total"] == 2 and res["report"]["ok"] == 2

    # rc=0 但有一条 ok=False → 必须判失败
    rows[1]["ok"] = False
    res = probe.frozen_e2e(str(exe), "pro", timeout=5)
    assert res["ok"] is False
    assert res["report"]["ok"] == 1
    assert res["report"]["failed"] == ["quick"]

    # 报告 mtime 早于本轮（例如写盘失败留下旧文件）→ 判失败
    rows[1]["ok"] = True

    def fake_run_old(cmd, capture_output=True, timeout=None):
        report.write_text(json.dumps(rows), encoding="utf-8")
        os.utime(report, (1, 1))
        return types.SimpleNamespace(returncode=0, stdout=b"ok", stderr=b"")

    monkeypatch.setattr(probe.subprocess, "run", fake_run_old)
    res = probe.frozen_e2e(str(exe), "pro", timeout=5)
    assert res["ok"] is False and res["report_fresh"] is False


@pytest.mark.skipif(sys.platform != "win32", reason="Windows user32 only")
def test_user32_argtypes_are_bound():
    from ctypes import wintypes
    from tools import exe_deep_test as probe

    u = probe.user32
    for fn in ("GetWindowThreadProcessId", "IsWindowVisible", "GetWindowTextLengthW",
               "GetWindowTextW", "PostMessageW", "EnumWindows"):
        assert getattr(u, fn).argtypes, fn
    assert u.GetWindowThreadProcessId.argtypes[0] is wintypes.HWND
    assert u.IsWindowVisible.argtypes[0] is wintypes.HWND
    assert u.PostMessageW.argtypes[0] is wintypes.HWND
    assert u.EnumWindows.argtypes[0] is probe.EnumWindowsProc


@pytest.mark.skipif(sys.platform != "win32", reason="Windows user32 only")
def test_windows_of_finds_real_64bit_hwnd():
    """真实顶层窗口：windows_of 返回可用的 64 位 HWND（旧版 c_int 会错误/溢出）。"""
    tk = pytest.importorskip("tkinter")
    from tools import exe_deep_test as probe

    try:
        root = tk.Tk()
    except Exception as exc:  # 无桌面会话的环境（CI 之外）
        pytest.skip(f"Tk unavailable: {exc}")
    title = "LoomGrid QA Probe 0xQA"
    try:
        root.title(title)
        root.geometry("180x60+20+20")
        root.update()
        wins = probe.windows_of(os.getpid())
        hit = [(h, t) for h, t in wins if t == title]
        assert hit, wins
        hwnd = hit[0][0]
        assert isinstance(hwnd, int) and hwnd > 0
        # 只有 argtypes/restype 正确时，64 位句柄才能原样穿回 user32 而不抛 OverflowError
        assert probe.user32.PostMessageW(hwnd, 0, 0, 0) != 0  # WM_NULL
        assert probe._handle_int(None) == 0
    finally:
        root.destroy()


# ── QA-P2-2 / P2-3：pack_ui_exe 冒烟闸门 + 默认不含 e2e ───────────────


def test_pack_build_command_e2e_is_opt_in():
    from tools import pack_ui_exe as pack

    for key in ("pro", "pro_max"):
        cmd = pack.build_command(key, with_e2e=False)
        datas = [cmd[i + 1] for i, c in enumerate(cmd) if c == "--add-data"]
        joined = " | ".join(datas)
        assert "e2e_pro.py" not in joined and "e2e_promax.py" not in joined
        assert "_e2e_fixtures.py" not in joined
        assert "LICENSE" in joined
        assert "qml" in joined

        cmd2 = pack.build_command(key, with_e2e=True)
        datas2 = [cmd2[i + 1] for i, c in enumerate(cmd2) if c == "--add-data"]
        joined2 = " | ".join(datas2)
        assert "e2e_pro.py" in joined2
        assert "e2e_promax.py" in joined2
        assert "_e2e_fixtures.py" in joined2


def test_pack_main_gates_zip_on_smoke_result(monkeypatch, tmp_path):
    from tools import pack_ui_exe as pack

    state = {"calls": [], "zip": 0}

    def fake_build(key, with_e2e=False):
        state["calls"].append((key, with_e2e))
        return ["pyinstaller"]

    monkeypatch.setattr(pack, "build_command", fake_build)
    monkeypatch.setattr(pack, "subprocess", types.SimpleNamespace(call=lambda cmd: 0))
    monkeypatch.setattr(pack, "copy_bundled_fonts",
                        lambda dist, name: str(tmp_path / "fonts"))
    monkeypatch.setattr(pack, "make_release_zip",
                        lambda *a, **k: state.__setitem__("zip", state["zip"] + 1))

    monkeypatch.setattr(pack, "smoke_packaged_exe",
                        lambda exe: (False, {"startup_s": None, "exit_code": None,
                                             "closed_with_wm_close": False}))
    assert pack.main(["pack_ui_exe.py", "pro"]) == 1
    assert state["calls"] == [("pro", False)]
    assert state["zip"] == 0  # 冒烟失败不得生成 zip

    monkeypatch.setattr(pack, "smoke_packaged_exe",
                        lambda exe: (True, {"startup_s": 1.0, "exit_code": 0,
                                            "closed_with_wm_close": True}))
    assert pack.main(["pack_ui_exe.py", "pro", "--with-e2e"]) == 0
    assert state["calls"][-1] == ("pro", True)
    assert state["zip"] == 1

    monkeypatch.setattr(pack, "subprocess", types.SimpleNamespace(call=lambda cmd: 3))
    assert pack.main(["pack_ui_exe.py", "pro"]) == 3
    assert state["zip"] == 1  # PyInstaller 失败也不得压 zip


def test_pack_main_rejects_bad_usage():
    from tools import pack_ui_exe as pack

    assert pack.main(["pack_ui_exe.py"]) == 2
    assert pack.main(["pack_ui_exe.py", "nope"]) == 2


# ── QA-P2-2：verify_packaged_exe 转发到新闸门 ─────────────────────────


def test_verify_packaged_exe_skips_when_no_product(monkeypatch, tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "lg_verify_packaged_exe", str(REPO / "tests" / "verify_packaged_exe.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod.probe, "find_exe", lambda key: str(tmp_path / "missing.exe"))
    assert mod.main([]) == 0


def test_verify_packaged_exe_forwards_to_exe_deep_test(monkeypatch, tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "lg_verify_packaged_exe_fwd", str(REPO / "tests" / "verify_packaged_exe.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    exes = {}
    for key in ("pro", "pro_max"):
        p = tmp_path / (key + ".exe")
        p.write_bytes(b"x")
        exes[key] = str(p)
    monkeypatch.setattr(mod.probe, "find_exe", lambda key: exes[key])
    captured = {}

    def fake_call(cmd):
        captured["cmd"] = cmd
        return 1

    monkeypatch.setattr(mod.subprocess, "call", fake_call)
    assert mod.main(["all", "--with-e2e"]) == 1
    cmd = captured["cmd"]
    assert any("exe_deep_test.py" in c for c in cmd)
    assert "pro" in cmd and "pro_max" in cmd and "--with-e2e" in cmd

# ── QA-P2-1：CI 覆盖率硬门槛 ──────────────────────────────────────────


def test_ci_has_coverage_gate_50():
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "coverage_audit.py --report-only --check 50" in ci


# ── QA-P2-2：MainWindowTools 离屏冒烟 ────────────────────────────────


class _FakeConfig:
    restored_from_backup = False

    def __init__(self, out):
        self._out = str(out)

    def app_set(self, key, default=None):
        if key == "last_output_dir":
            return self._out
        return default


def test_main_window_tools_offscreen_smoke_and_cjk_notice(monkeypatch, tmp_path):
    _qapp()
    import pro.bridge.main_window as mw

    monkeypatch.setattr(mw, "_uipi_blocks_drop", lambda: False)
    monkeypatch.setattr(mw, "can_relaunch_as_normal", lambda: False)

    class _NoTimer:
        @staticmethod
        def singleShot(ms, fn):
            return None

    monkeypatch.setattr(mw, "QTimer", _NoTimer)

    logs = []
    tools = mw.MainWindowTools(
        _FakeConfig(tmp_path),
        app_name="LoomGrid Pro",
        version="0.7 Beta",
        validate_schema=lambda cfg: True,
        cjk_font_missing=True,
    )
    tools.logRequested.connect(logs.append)
    tools.startupNotices()
    assert tools.windowTitle == "LoomGrid Pro v0.7 Beta"
    assert mw.CJK_WARNING_LOG in logs
    tools.deleteLater()

    logs2 = []
    tools2 = mw.MainWindowTools(
        _FakeConfig(tmp_path),
        app_name="LoomGrid Pro",
        version="0.7 Beta",
        validate_schema=lambda cfg: True,
        cjk_font_missing=False,
    )
    tools2.logRequested.connect(logs2.append)
    tools2.startupNotices()
    assert mw.CJK_WARNING_LOG not in logs2
    tools2.deleteLater()


# ── QA-P2-6：publish_release 参数化 + view 失败非 0 ────────────────────


def test_publish_release_product_specs_not_fusion_only():
    from tools import publish_release as pr

    pro = pr.product_spec("pro", "0.7-beta")
    assert pro["tag"] == "pro-v0.7-beta"
    assert pro["zip_path"].replace("\\", "/").endswith(
        "build_release/ui_exe/pro/dist/LoomGrid-Pro-v0.7-beta-win64.zip")
    assert pro["title_prefix"] == "Pro"
    assert pro["folder"] == "LoomGrid-Pro" and pro["exe"] == "LoomGrid-Pro"
    assert pro["guide"] == "pro"

    pm = pr.product_spec("pro_max", "0.7-beta")
    assert pm["tag"] == "pro-max-v0.7-beta"
    assert pm["zip_path"].replace("\\", "/").endswith(
        "build_release/ui_exe/pro_max/dist/LoomGrid-ProMax-v0.7-beta-win64.zip")
    assert pm["title_prefix"] == "Pro Max"
    assert pm["folder"] == "LoomGrid-ProMax" and pm["exe"] == "LoomGrid-ProMax"

    fu = pr.product_spec("fusion", "2.3.40")
    assert fu["tag"] == "fusion-v2.3.40" and fu["title_prefix"] == "Fusion"
    assert fu["guide"] == "legacy"


def test_publish_release_view_failure_returns_nonzero(monkeypatch, tmp_path):
    from tools import publish_release as pr

    zip_path = tmp_path / "LoomGrid-Pro-v0.7-beta-win64.zip"
    zip_path.write_bytes(b"zip")
    seen = []

    def fake_run(args, cwd=None):
        seen.append(args)
        if args[:2] == ["git", "rev-parse"]:
            return types.SimpleNamespace(returncode=0, stdout="abc123\n", stderr="")
        if "view" in args:
            return types.SimpleNamespace(returncode=1, stdout="", stderr="view boom")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(pr, "run", fake_run)
    monkeypatch.setattr(pr, "gh_bin", lambda: "gh")
    monkeypatch.setenv("TEMP", str(tmp_path))
    rc = pr.main(["--product", "pro", "--version", "0.7-beta",
                  "--zip", str(zip_path)])
    assert rc == 7
    assert "view" in seen[-1]


# ── QA-P2-7：pyproject 不再强依赖 loguru ──────────────────────────────


def test_algos_dependency_drops_loguru_but_ci_keeps_it_for_gui():
    import tomllib

    with open(REPO / "pyproject.toml", "rb") as fh:
        data = tomllib.load(fh)
    deps = data["project"]["dependencies"]
    assert not any(d.lower().startswith("loguru") for d in deps), deps
    req = (REPO / ".github" / "workflows" / "requirements-ci.txt").read_text(encoding="utf-8")
    assert "loguru" in [ln.strip() for ln in req.splitlines()]  # pro_max/plot 仍用


# ── QA-P2-4：文档数字/版本漂移 ─────────────────────────────────────────


def test_frozen_font_dirs_include_product_root_fonts(tmp_path, monkeypatch):
    from plotting import fonts

    exe = tmp_path / "LoomGrid-Pro" / "LoomGrid-Pro.exe"
    monkeypatch.setattr(fonts.sys, "frozen", True, raising=False)
    monkeypatch.setattr(fonts.sys, "executable", str(exe))
    dirs = fonts._font_dirs()
    assert str(tmp_path / "LoomGrid-Pro" / "fonts") in dirs


def test_run_all_tests_env_hints_cover_missing_sample_messages():
    from tools import run_all_tests as rat

    for msg in ("找不到 W1 输入", "找不到 L2 输入",
                "文件不存在：C:\\x\\W1.xlsx", "INGEST_READ_FAILED",
                "W1 下没有 xlsx/csv"):
        assert rat.ENV_HINTS.search(msg), msg

def test_docs_version_and_counts():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "Pro-v1.0%20Beta" in readme
    assert "Pro%20Max-v1.0%20Beta" in readme
    assert "Pro-v0.8%20Beta" not in readme
    assert "v0.8 仍在 Beta 阶段" not in readme
    assert "v1.0 仍在 Beta 阶段" in readme
    assert "v0.9 仍在 Beta 阶段" not in readme

    changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "`loomgrid-algos 3.2.5` = 算法包版本" in changelog

    tests_readme = (REPO / "tests" / "README.md").read_text(encoding="utf-8")
    assert "| `verify_capacity.py` | 20 |" in tests_readme
    assert "有 14 个测试/探针脚本引用" in tests_readme
