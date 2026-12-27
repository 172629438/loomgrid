# -*- coding: utf-8 -*-
"""exe 关闭稳定性连测（验「WM_CLOSE 能退出」是不是稳定成立）。

用法：python tools/exe_close_stability.py pro 10
      python tools/exe_close_stability.py pro_max 10
每轮：启动 exe（cwd=临时目录）→ 等主窗 → 等 stable_s 秒 → 发 WM_CLOSE → 等退出（timeout_s）→
记录：时间戳 / 到窗秒数 / 退出耗时 / exit_code / 是否 timeout。
落盘：build_release/ui_review/<key>_close_stability.json（含 exe sha256 + mtime 指纹）。
"""
from __future__ import annotations

import ctypes
import datetime
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI_EXE = os.path.join(ROOT, 'build_release', 'ui_exe')
NAMES = {'pro': 'LoomGrid-Pro', 'pro_max': 'LoomGrid-ProMax'}

user32 = ctypes.windll.user32
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)


def visible_windows(pid):
    out = []

    def cb(hwnd, _l):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            out.append((int(hwnd), buf.value))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def one_round(exe, stable_s=3.0, timeout_s=20.0):
    cwd = tempfile.mkdtemp(prefix='lg_close_')
    t0 = time.time()
    p = subprocess.Popen([exe], cwd=cwd)
    win = None
    while time.time() - t0 < 60:
        if p.poll() is not None:
            break
        ws = visible_windows(p.pid)
        if ws:
            win = ws[0]
            break
        time.sleep(0.2)
    rec = {'t': datetime.datetime.now().isoformat(timespec='seconds')}
    if win is None:
        rec.update(ok=False, why='no_window', rc=p.poll())
        try:
            p.kill()
        except Exception:
            pass
        return rec
    rec['to_window_s'] = round(time.time() - t0, 2)
    rec['title'] = win[1]
    time.sleep(stable_s)
    tc = time.time()
    user32.PostMessageW(win[0], 0x0010, 0, 0)
    try:
        rc = p.wait(timeout=timeout_s)
        rec.update(ok=True, exit_code=rc, close_s=round(time.time() - tc, 2))
    except subprocess.TimeoutExpired:
        rec.update(ok=False, why='close_timeout', wins=[t for _, t in visible_windows(p.pid)])
        p.kill()
    return rec


def main(argv):
    key = argv[1]
    n = int(argv[2]) if len(argv) > 2 else 10
    exe = os.path.join(UI_EXE, key, 'dist', NAMES[key], NAMES[key] + '.exe')
    fp = {'exe': exe, 'sha256': sha256(exe),
          'mtime': datetime.datetime.fromtimestamp(os.path.getmtime(exe)).isoformat(timespec='seconds'),
          'size': os.path.getsize(exe)}
    print('fingerprint', fp['sha256'][:16], fp['mtime'], fp['size'])
    out = []
    for i in range(n):
        r = one_round(exe)
        out.append(r)
        print(i, r, flush=True)
    path = os.path.join(ROOT, 'build_release', 'ui_review', '%s_close_stability.json' % key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump({'fingerprint': fp, 'rounds': out}, open(path, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    ok = sum(1 for r in out if r.get('ok'))
    print('%s close stability: %d/%d ok -> %s' % (key, ok, n, path))
    return 0 if ok == n else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
