# -*- coding: utf-8 -*-
"""v0.6.1 T-12：Pro 主窗 QML（pro/qml/Main.qml）离屏加载测试。

之前 v0.6 的 UI 改动只做源码字符串断言，没有任何测试真正加载 Main.qml。
这里在子进程里用 e2e_pro.EngineBundle 建真实 bridge + 上下文属性，断言 rootObjects 非空。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_pro_main_window_qml_loads():
    code = (
        "import os, sys, tempfile\n"
        "from PySide6.QtGui import QGuiApplication\n"
        "_app = QGuiApplication([])\n"
        "sys.path.insert(0, r'%s')\n"
        "sys.path.insert(0, os.path.join(r'%s', 'tools'))\n"
        "sys.path.insert(0, os.path.join(r'%s', 'tests'))\n"
        "from services import config as _cfgmod\n"
        "tmp = tempfile.mkdtemp(prefix='lg_main_qml_')\n"
        "_cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')\n"
        "_cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')\n"
        "import e2e_pro\n"
        "b = e2e_pro.EngineBundle()\n"
        "print('MAIN_QML_OK' if b.engine.rootObjects() else 'MAIN_QML_EMPTY')\n"
        "b.close()\n"
    ) % (str(ROOT), str(ROOT), str(ROOT))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=240, env=env)
    out = (r.stdout or "") + (r.stderr or "")
    assert "MAIN_QML_OK" in out, out[-2000:]

