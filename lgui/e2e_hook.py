# -*- coding: utf-8 -*-
"""冻结包（PyInstaller onedir）里的端到端自测入口。

源码态的 e2e 是 `python tools/e2e_pro.py`（import 真模块、跑离屏 QML 状态机）。
打包之后源码不在 sys.path 上，import 不进来 —— 所以打包时把
`tools/e2e_pro.py` / `tools/e2e_promax.py` / `tests/_e2e_fixtures.py` 作为 data 放进 `_internal`
（见 tools/pack_ui_exe.py 的 E2E_DATA），exe 用 `--e2e-pro` / `--e2e-promax` 触发本模块：

    LoomGrid-Pro.exe --e2e-pro              # 全部 9 个场景
    LoomGrid-Pro.exe --e2e-pro --one normal # 单场景（子进程用，父进程自己会拼）
    LoomGrid-ProMax.exe --e2e-promax

设计约束：
- `lgui` 不 import 业务模块：这里只用 importlib 按文件路径加载，不在模块级 import pro/core。
- `--windowed` 的 exe 没有控制台，`sys.stdout` 是 None：子进程（`--one`，stdout 是父进程传的
  管道）把 sys.stdout 接回 fd 1；顶层进程接不到就落 `_internal/build_release/e2e_<kind>_stdout.txt`。
"""
from __future__ import annotations

import importlib.util
import os
import sys

_FLAGS = {'pro': '--e2e-pro', 'pro_max': '--e2e-promax'}
_SCRIPTS = {'pro': 'e2e_pro.py', 'pro_max': 'e2e_promax.py'}


def _base():
    return getattr(sys, '_MEIPASS', None) or os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))


def _ensure_streams(kind, argv):
    """windowed 冻结包的 stdout/stderr 可能是 None，也可能是系统代码页（gbk）的流。

    e2e 会 print '▶' 与中文 JSON → 必须 utf-8。
    """
    out_dir = os.path.join(_base(), 'build_release')
    for name in ('stdout', 'stderr'):
        stream = getattr(sys, name)
        if stream is not None:
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass
    if sys.stdout is None:
        stream = None
        if '--one' in argv:
            try:
                stream = os.fdopen(1, 'w', encoding='utf-8', errors='replace', closefd=False)
            except Exception:
                stream = None
        if stream is None:
            try:
                os.makedirs(out_dir, exist_ok=True)
                stream = open(os.path.join(out_dir, 'e2e_%s_stdout.txt' % kind),
                              'w', encoding='utf-8')
            except Exception:
                stream = open(os.devnull, 'w')
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = sys.stdout


def wants_e2e(argv):
    """app.main 的判定入口：命令行带 flag，或环境变量（子进程继承）。"""
    argv = list(sys.argv if argv is None else argv)
    for kind, flag in _FLAGS.items():
        if flag in argv:
            return kind
        if os.environ.get('LOOMGRID_E2E') == kind:
            return kind
    return None


def run_e2e(argv, kind):
    """按 kind 跑 e2e（pro → tools/e2e_pro.py；pro_max → tools/e2e_promax.py）。"""
    base = _base()
    script = os.path.join(base, 'tools', _SCRIPTS[kind])
    argv = list(argv)

    os.environ['LOOMGRID_E2E'] = kind  # 子进程（--one）继承 → 也走本入口

    if not os.path.isfile(script):
        _ensure_streams(kind, argv)
        print('e2e script missing in bundle:', script, flush=True)
        return 2

    # 去掉 exe 路径 / 本 hook 的 flag / e2e 脚本路径 —— 剩下的就是 e2e main 认的参数
    rest = []
    script_norm = os.path.normcase(os.path.abspath(script))
    for i, a in enumerate(argv):
        if i == 0:
            continue
        if a == _FLAGS[kind]:
            continue
        try:
            if os.path.normcase(os.path.abspath(a)) == script_norm:
                continue
        except Exception:
            pass
        rest.append(a)

    _ensure_streams(kind, argv)

    spec = importlib.util.spec_from_file_location('loomgrid_frozen_%s_e2e' % kind, script)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.main([script] + rest)
