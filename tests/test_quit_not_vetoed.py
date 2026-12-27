# -*- coding: utf-8 -*-
"""关窗退出回归（2026-12-27）：主窗口关了，进程不许驻留。

根因（实证）：Qt 6.11 的自动退出 = lastWindowClosed → post QEvent::Quit →
QGuiApplication::event() 把「还持平台句柄的顶层窗口」逐个 close()；任一窗口
onClosing 写 close.accepted=false（QML 常见的「关闭=取消」写法）就会把整个
Quit ignore 掉 → app.exec() 永不返回。
  - Pro：走完流程后关主窗驻留（ExportConfirmDialog 无条件拒绝关闭）；空启动正常。
  - Pro Max：同源（RunPanelWindow / PreviewDialog 的 onClosing 也会拒绝）。

修法（三处，缺一不可）：
  ① 入口 app.lastWindowClosed → app.exit(0)：主窗口（最后一个 primary）关了
     直接退，不经过会被次级窗口否决的 Quit 广播；
  ② Pro Max exitReady 的 Qt.quit() → Qt.exit(0)；
  ③ 各 onClosing 只在「可见」时拦：隐藏窗口被程序化 close() 必须放行。

行为证据：tests/_quit_broadcast_probe.py（完整流程后发 QEvent::Quit，看是否被
否决）+ 源码态探针 app.exec() 在关主窗 0.5s 内 rc=0 返回（2026-12-27）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_entries_exit_on_last_window_closed():
    """两个入口都要把「最后 primary 窗口关闭」直连到 exit(0)。"""
    for rel in ("pro/app.py", "pro_max/app.py"):
        text = _read(rel)
        assert "lastWindowClosed.connect" in text, rel
        assert "app.exit(0)" in text, rel


def test_pro_max_exitready_uses_exit_not_quit():
    text = _read("pro_max/qml/Main.qml")
    block = text.split("function onExitReady()", 1)[1][:700]
    code = "\n".join(
        ln for ln in block.splitlines() if not ln.strip().startswith("//"))
    assert "Qt.exit(0)" in code
    assert "Qt.quit()" not in code, "Qt.quit() 走 Quit 广播，会被次级窗口 onClosing 否决"


def test_pro_export_confirm_accepts_close_when_hidden():
    text = _read("pro/qml/ExportConfirmDialog.qml")
    block = text.split("onClosing: function(close)", 1)[1][:500]
    assert "if (!visible)" in block
    assert "close.accepted = true" in block
    assert "close.accepted = false" in block


def test_pro_preview_accepts_close_when_hidden():
    text = _read("pro/qml/PreviewDialog.qml")
    block = text.split("onClosing: function(close)", 1)[1][:500]
    assert "if (!visible)" in block
    assert "close.accepted = true" in block


def test_pro_max_preview_accepts_close_when_hidden():
    text = _read("pro_max/qml/PreviewDialog.qml")
    block = text.split("onClosing: function(close)", 1)[1][:400]
    assert "!visible" in block.split("close.accepted = false", 1)[0]


def test_pro_max_run_panel_only_blocks_when_visible():
    text = _read("pro_max/qml/RunPanelWindow.qml")
    block = text.split("onClosing: function(close)", 1)[1][:300]
    assert "panelActive && visible" in block


def _probe(kind: str) -> str:
    script = ROOT / "tests" / "_quit_broadcast_probe.py"
    proc = subprocess.run(
        [sys.executable, str(script), kind],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=300,
    )
    out = proc.stdout + "\n" + proc.stderr
    hit = [ln for ln in out.splitlines() if ln.startswith("QUIT_ACCEPTED=")]
    assert hit, out[-2000:]
    return hit[-1]


def test_pro_quit_broadcast_not_vetoed_after_full_flow():
    assert _probe("pro") == "QUIT_ACCEPTED=1"


def test_pro_max_quit_broadcast_not_vetoed_after_full_flow():
    # Pro Max 的 normal 流程走完：准备退出的那条路径（allowClose=true → win.close())
    # 之后 Quit 广播必须被接受（_quit_broadcast_probe 里复刻）。
    assert _probe("pro_max") == "QUIT_ACCEPTED=1"
