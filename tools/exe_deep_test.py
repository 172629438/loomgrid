# -*- coding: utf-8 -*-
"""打包产物（exe）深度测试 —— 2026-12-26（2026-12-29 修：硬闸门）。

验的是「冻结包」，不是源码：
  ① 产物结构：exe 存在/体积、_internal 关键数据（qml / icon / 包目录）
  ② 真启动：从临时目录当 cwd 启（验 cwd 无关），量「到主窗出现」的耗时、窗口标题
  ③ 稳定性：跑 10s 仍活着 + 内存；发 WM_CLOSE 能正常退出（退出码 0）
  ④ 冻结包里的端到端：exe --e2e-pro / --e2e-promax 跑完整状态机（走 lgui/e2e_hook.py），
     读 _internal/build_release/e2e_*_report.json 的 ok 数

退出码：0 = 所测项目全部通过；1 = 任一 app 的 exists / 启动窗口 / WM_CLOSE / 退出码 /
e2e 失败；2 = 参数错误。

用法：python tools/exe_deep_test.py [pro|pro_max|all] [--with-e2e]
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

# 64 位下 HWND 是 64 位指针：所有函数必须先声明 argtypes/restype，
# 否则 ctypes 默认按 c_int 传参 → OverflowError / 窗口枚举漏窗。
if sys.platform == 'win32':
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
else:  # pragma: no cover - 打包/产物探针只在 Windows 上使用
    user32 = None
    EnumWindowsProc = None

WM_CLOSE = 0x0010


def _configure_user32(u):
    """Bind exact Win32 signatures so 64-bit HWND values survive ctypes."""
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowThreadProcessId.restype = wintypes.DWORD
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.IsWindowVisible.restype = wintypes.BOOL
    u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u.GetWindowTextLengthW.restype = ctypes.c_int
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.GetWindowTextW.restype = ctypes.c_int
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.PostMessageW.restype = wintypes.BOOL
    u.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
    u.EnumWindows.restype = wintypes.BOOL
    return u


if user32 is not None:
    _configure_user32(user32)


def _handle_int(value):
    """Normalise an HWND received by a ctypes callback (int / None) to int."""
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    return int(getattr(value, "value", value))


def windows_of(pid):
    """Return [(hwnd, title), ...] for visible, titled top-level windows of *pid*."""
    out = []
    if user32 is None:
        return out

    def cb(hwnd, _lp):
        h = _handle_int(hwnd)
        if not h:
            return True
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(h):
            n = user32.GetWindowTextLengthW(h)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(h, buf, n + 1)
                if buf.value:
                    out.append((h, buf.value))
        return True

    cb_ref = EnumWindowsProc(cb)
    user32.EnumWindows(cb_ref, 0)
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


def launch_ok(launch):
    """True only when the app showed a window, stayed alive, and exited 0 via WM_CLOSE."""
    if not isinstance(launch, dict):
        return False
    return bool(
        launch.get('startup_s') is not None
        and launch.get('alive_after_wait') is True
        and launch.get('closed_with_wm_close') is True
        and launch.get('exit_code') == 0
    )


def frozen_e2e(exe, key, timeout=1500):
    """跑冻结包里的端到端（--e2e-pro / --e2e-promax）。

    旧报告先删除：e2e 崩溃时绝不能复用上一轮的 report 冒充通过。
    """
    flag = APPS[key]['flag']
    d = os.path.dirname(exe)
    report_path = os.path.join(d, '_internal', 'build_release', APPS[key]['e2e'])
    stdout_log = os.path.join(d, '_internal', 'build_release',
                              'e2e_%s_stdout.txt' % ('promax' if key == 'pro_max' else 'pro'))
    for stale in (report_path, stdout_log):
        try:
            os.remove(stale)
        except FileNotFoundError:
            pass
        except OSError as exc:
            return {'rc': None, 'ok': False, 'error': 'cannot remove stale %s: %s' % (stale, exc),
                    'report_path': report_path, 'stdout_log': stdout_log}
    started = time.time()
    try:
        proc = subprocess.run([exe, flag], capture_output=True, timeout=timeout)
        rc = proc.returncode
        out = (proc.stdout or b'')[:500].decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        return {'rc': None, 'ok': False, 'error': 'timeout %ds' % timeout,
                'report_path': report_path, 'stdout_log': stdout_log}
    elapsed = round(time.time() - started, 1)
    res = {'rc': rc, 'elapsed': elapsed, 'report': None, 'report_path': report_path,
           'stdout_log': stdout_log, 'stdout_head': out, 'ok': False}
    if not os.path.isfile(report_path):
        res['error'] = 'report missing (stale report was removed before this run)'
        return res
    fresh = os.path.getmtime(report_path) >= started - 1.0
    res['report_fresh'] = fresh
    if not fresh:
        res['error'] = 'report mtime predates this run'
        return res
    try:
        with open(report_path, encoding="utf-8") as fh:
            rows = json.load(fh)
        if not isinstance(rows, list) or not rows:
            raise ValueError('report is empty or not a list')
        ok = sum(1 for r in rows if isinstance(r, dict) and r.get('ok'))
        rep = {'total': len(rows), 'ok': ok,
               'failed': [r.get('scenario') for r in rows if not (isinstance(r, dict) and r.get('ok'))],
               'states': {r.get('scenario'): r.get('states') for r in rows if isinstance(r, dict)}}
        res['report'] = rep
        res['ok'] = bool(rc == 0 and ok == len(rows))
    except Exception as exc:
        res['error'] = 'bad report: %r' % exc
    return res


def evaluate_app(info, with_e2e=False):
    """Return (ok, checks) for one app entry from the collected probe data."""
    launch = info.get('launch') or {}
    checks = {
        'exists': bool(info.get('exists')),
        'window_found': launch.get('startup_s') is not None,
        'alive_after_wait': launch.get('alive_after_wait') is True,
        'closed_with_wm_close': launch.get('closed_with_wm_close') is True,
        'exit_code_zero': launch.get('exit_code') == 0,
    }
    if with_e2e:
        e2e = info.get('frozen_e2e') or {}
        checks['e2e_ok'] = e2e.get('ok') is True
    return all(checks.values()), checks


def main(argv):
    with_e2e = '--with-e2e' in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    keys = []
    for a in args:
        keys.extend(list(APPS) if a == 'all' else [a])
    if not keys:
        keys = list(APPS)
    keys = list(dict.fromkeys(keys))  # preserve order, drop duplicates
    unknown = [k for k in keys if k not in APPS]
    if unknown:
        print('unknown app: %s (expected pro|pro_max|all)' % ', '.join(unknown), file=sys.stderr)
        return 2
    out = {}
    summary = {'with_e2e': with_e2e, 'apps': {}, 'ok': True, 'failed': []}
    for key in keys:
        exe = find_exe(key)
        d = os.path.dirname(exe)
        info = {'exe': exe, 'exists': os.path.exists(exe)}
        if info["exists"]:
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
        ok, checks = evaluate_app(info, with_e2e)
        info['checks'] = checks
        info['ok'] = ok
        out[key] = info
        summary['apps'][key] = {'ok': ok, 'checks': checks}
        if not ok:
            summary['failed'].append(key)
    summary['ok'] = not summary['failed']
    out['_summary'] = summary
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0 if summary['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
