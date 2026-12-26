# -*- coding: utf-8 -*-
"""打包产物（exe）深度测试 —— 2026-12-26。

验的是「冻结包」，不是源码：
  ① 产物结构：exe 存在/体积、_internal 关键数据（qml / icon / e2e 脚本 / 包目录）
  ② 真启动：从临时目录当 cwd 启（验 cwd 无关），量「到主窗出现」的耗时、窗口标题
  ③ 稳定性：跑 10s 仍活着 + 内存；发 WM_CLOSE 能正常退出（退出码 0）
  ④ 冻结包里的端到端：exe --e2e-pro / --e2e-promax 跑完整状态机（走 lgui/e2e_hook.py），
     读 _internal/build_release/e2e_*_report.json 的 ok 数

用法：python tools/exe_deep_test.py [pro|pro_max|all]
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI_EXE = os.path.join(ROOT, 'build_release', 'ui_exe')

APPS = {
    'pro': {'name': 'LoomGrid-Pro', 'flag': '--e2e-pro', 'e2e': 'e2e_pro_report.json'},
    'pro_max': {'name': 'LoomGrid-ProMax', 'flag': '--e2e-promax', 'e2e': 'e2e_promax_report.json'},
}

user32 = ctypes.windll.user32
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)


def windows_of(pid):
    out = []

    def cb(hwnd, _lp):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value:
                out.append((int(hwnd), buf.value))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return out


def mem_mb(pid):
    try:
        out = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             '(Get-Process -Id %d).WorkingSet64 / 1MB' % pid],
            capture_output=True, text=True, timeout=20).stdout.strip()
        return round(float(out), 1) if out else None
    except Exception:
        return None


def find_exe(key):
    d = os.path.join(UI_EXE, key, 'dist', APPS[key]['name'])
    return os.path.join(d, APPS[key]['name'] + '.exe')


def dir_stats(path):
    n = 0
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            n += 1
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return n, total


def launch_and_probe(exe, wait_s=60, alive_s=10):
    """从临时目录启 exe → 等主窗 → 量启动耗时 → 等存活 → WM_CLOSE → 等退出。"""
    cwd = tempfile.mkdtemp(prefix='lg_exe_cwd_')
    t0 = time.time()
    p = subprocess.Popen([exe], cwd=cwd)
    win_titles = []
    first_title = None
    first_at = None
    while time.time() - t0 < wait_s:
        if p.poll() is not None:
            break
        w = windows_of(p.pid)
        if w:
            first_title = w[0][1]
            win_titles = [t for _, t in w]
            first_at = time.time() - t0
            break
        time.sleep(0.25)
    res = {
        'pid': p.pid,
        'cwd': cwd,
        'startup_s': round(first_at, 2) if first_at else None,
        'title': first_title,
        'windows': win_titles,
        'alive_after_wait': None,
        'mem_mb': None,
        'closed_with_wm_close': False,
        'exit_code': None,
    }
    if first_at is None:
        # 没等到窗口：看进程是不是就死了
        rc = p.poll()
        res['dead_early_rc'] = rc
        try:
            p.kill()
        except Exception:
            pass
        return res

    time.sleep(alive_s)
    res['alive_after_wait'] = p.poll() is None
    res['mem_mb'] = mem_mb(p.pid)

    # 发 WM_CLOSE 给主窗
    hwnd = None
    for h, t in windows_of(p.pid):
        if t == first_title:
            hwnd = h
            break
    if hwnd:
        WM_CLOSE = 0x0010
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        try:
            res['exit_code'] = p.wait(timeout=20)
            res['closed_with_wm_close'] = True
        except subprocess.TimeoutExpired:
            p.kill()
            res['exit_code'] = 'timeout->killed'
    else:
        p.kill()
    return res


def frozen_e2e(exe, key, timeout=1500):
    """跑冻结包里的端到端（--e2e-pro / --e2e-promax）。"""
    flag = APPS[key]['flag']
    t0 = time.time()
    try:
        proc = subprocess.run([exe, flag], capture_output=True, timeout=timeout)
        rc = proc.returncode
        out = (proc.stdout or b'')[:500].decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        return {'rc': None, 'error': 'timeout %ds' % timeout}
    elapsed = round(time.time() - t0, 1)

    d = os.path.dirname(exe)
    report_path = os.path.join(d, '_internal', 'build_release', APPS[key]['e2e'])
    rep = None
    if os.path.exists(report_path):
        try:
            rows = json.load(open(report_path, encoding='utf-8'))
            ok = sum(1 for r in rows if r.get('ok'))
            rep = {'total': len(rows), 'ok': ok,
                   'failed': [r.get('scenario') for r in rows if not r.get('ok')],
                   'states': {r.get('scenario'): r.get('states') for r in rows}}
        except Exception as exc:
            rep = {'error': repr(exc)}
    stdout_log = os.path.join(d, '_internal', 'build_release',
                              'e2e_%s_stdout.txt' % ('promax' if key == 'pro_max' else 'pro'))
    return {'rc': rc, 'elapsed': elapsed, 'report': rep,
            'report_path': report_path, 'stdout_log': stdout_log,
            'stdout_head': out}


def main(argv):
    with_e2e = '--with-e2e' in argv
    args = [a for a in argv[1:] if not a.startswith('--')]
    keys = [args[0]] if args else list(APPS)
    if keys == ['all']:
        keys = list(APPS)
    out = {}
    for key in keys:
        exe = find_exe(key)
        app = APPS[key]
        d = os.path.dirname(exe)
        info = {'exe': exe, 'exists': os.path.exists(exe)}
        if not os.path.exists(exe):
            out[key] = info
            continue
        info['exe_mb'] = round(os.path.getsize(exe) / 1024 / 1024, 1)
        n, total = dir_stats(d)
        info['files'] = n
        info['dist_mb'] = round(total / 1024 / 1024, 1)
        internal = os.path.join(d, '_internal')
        info['qml_ok'] = os.path.exists(os.path.join(internal, key, 'qml', 'Main.qml'))
        info['icon_ok'] = os.path.exists(os.path.join(internal, key, 'resources', 'icon.ico'))
        info['e2e_scripts'] = os.path.exists(os.path.join(internal, 'tools', 'e2e_pro.py')) and \
            os.path.exists(os.path.join(internal, 'tests', '_e2e_fixtures.py'))
        info['has_pyside6'] = os.path.isdir(os.path.join(internal, 'PySide6'))
        info['launch'] = launch_and_probe(exe)
        if with_e2e:
            info['frozen_e2e'] = frozen_e2e(exe, key)
        out[key] = info

    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
