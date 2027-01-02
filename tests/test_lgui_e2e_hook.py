# -*- coding: utf-8 -*-
"""补测：lgui/e2e_hook.py（cov2 24.6%）—— 冻结包 e2e 触发/流重定向/脚本装载。"""
from __future__ import annotations

import os
import sys


def test_wants_e2e_flags_and_env(monkeypatch):
    from lgui.e2e_hook import wants_e2e

    monkeypatch.delenv("LOOMGRID_E2E", raising=False)
    assert wants_e2e(["app.exe"]) is None
    assert wants_e2e(["app.exe", "--e2e-pro"]) == "pro"
    assert wants_e2e(["app.exe", "--e2e-promax"]) == "pro_max"
    monkeypatch.setenv("LOOMGRID_E2E", "pro_max")
    assert wants_e2e(["app.exe"]) == "pro_max"
    assert wants_e2e(["app.exe", "--e2e-pro"]) == "pro"     # 显式 flag 优先


def test_base_prefers_meipass(monkeypatch, tmp_path):
    import lgui.e2e_hook as hook

    assert os.path.isdir(hook._base()) and os.path.isfile(os.path.join(hook._base(), "lgui", "e2e_hook.py"))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert hook._base() == str(tmp_path)


def test_ensure_streams_reconfigures_and_falls_back_to_file(monkeypatch, tmp_path):
    import lgui.e2e_hook as hook

    class _Fake:
        def __init__(self):
            self.calls = []
        def reconfigure(self, **kw):
            self.calls.append(kw)

    fake = _Fake()
    monkeypatch.setattr(hook, "_base", lambda: str(tmp_path))
    monkeypatch.setattr(sys, "stdout", fake)
    monkeypatch.setattr(sys, "stderr", _Fake())
    hook._ensure_streams("pro", ["app.exe"])
    assert fake.calls == [{"encoding": "utf-8", "errors": "replace"}]

    # windowed exe：stdout/stderr 都是 None → 落到 _base()/build_release/e2e_<kind>_stdout.txt
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    hook._ensure_streams("pro_max", ["app.exe"])
    out = sys.stdout
    try:
        assert out is not None and out is sys.stderr
        path = tmp_path / "build_release" / "e2e_pro_max_stdout.txt"
        print("hello-▶", flush=True)
        assert path.is_file()
        assert "hello-▶" in path.read_text(encoding="utf-8")
    finally:
        try:
            out.close()
        except Exception:
            pass


def test_run_e2e_missing_script_returns_2(monkeypatch, tmp_path, capsys):
    import lgui.e2e_hook as hook

    monkeypatch.setattr(hook, "_base", lambda: str(tmp_path))
    monkeypatch.delenv("LOOMGRID_E2E", raising=False)
    rc = hook.run_e2e(["app.exe", "--e2e-pro"], "pro")
    assert rc == 2
    assert "e2e script missing in bundle" in capsys.readouterr().out
    assert os.environ.get("LOOMGRID_E2E") == "pro"


def test_run_e2e_loads_script_and_filters_argv(monkeypatch, tmp_path, capsys):
    import lgui.e2e_hook as hook

    tools = tmp_path / "tools"
    tools.mkdir()
    script = tools / "e2e_pro.py"
    script.write_text(
        "import json, sys\n"
        "def main(argv):\n"
        "    print('RUN ' + json.dumps(argv, ensure_ascii=False), flush=True)\n"
        "    return 0\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(hook, "_base", lambda: str(tmp_path))
    monkeypatch.delenv("LOOMGRID_E2E", raising=False)
    try:
        rc = hook.run_e2e(
            ["C:/app/LoomGrid-Pro.exe", "--e2e-pro", str(script), "--one", "normal"],
            "pro",
        )
    finally:
        sys.modules.pop("loomgrid_frozen_pro_e2e", None)
    assert rc == 0
    assert os.environ.get("LOOMGRID_E2E") == "pro"
    out = capsys.readouterr().out
    assert "RUN [" in out and "--one" in out and "normal" in out
    assert "--e2e-pro" not in out

    # pro_max 用另一份脚本命名；--e2e-promax 也被剥掉
    pmax_script = tools / "e2e_promax.py"
    pmax_script.write_text(
        "def main(argv):\n"
        "    print('PMAX ' + ' '.join(argv[1:]), flush=True)\n"
        "    return 0\n",
        encoding="utf-8",
    )
    try:
        rc = hook.run_e2e(["C:/app/LoomGrid-ProMax.exe", str(pmax_script), "--e2e-promax"], "pro_max")
    finally:
        sys.modules.pop("loomgrid_frozen_pro_max_e2e", None)
    assert rc == 0
    assert capsys.readouterr().out.strip() == "PMAX"
