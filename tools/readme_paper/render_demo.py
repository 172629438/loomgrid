# -*- coding: utf-8 -*-
"""渲染 README 纸本版「充放演示」动画 → assets/demo.webp

复用 tools/demo_anim/render.py 的 run_algorithm()（optimal_dispatch_lp 真解），
只把画面换成纸本画册的语言。用法：
    python tools/readme_paper/render_demo.py
"""
from __future__ import annotations

import json
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools", "demo_anim"))
sys.path.insert(0, HERE)

import render as base  # noqa: E402
import render_readme as rr  # noqa: E402

FRAMES = 44
FRAME_MS = 90
OUT_W, OUT_H = 1600, 900


def find_chrome():
    for c in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(c):
            return c
    return None


def main():
    rr.ensure_fonts()
    print("[1/2] 跑 optimal_dispatch_lp ...")
    d = base.run_algorithm()
    with open(os.path.join(HERE, "demo_paper_data.js"), "w", encoding="utf-8") as f:
        f.write("window.ALGO = " + json.dumps(d, ensure_ascii=False) + ";")

    tmp = os.path.join(HERE, "_frames")
    os.makedirs(tmp, exist_ok=True)
    for f in os.listdir(tmp):
        if f.endswith(".png"):
            os.remove(os.path.join(tmp, f))

    print("[2/2] 逐帧渲染 ...")
    kw = {"args": ["--allow-file-access-from-files", "--force-color-profile=srgb",
                   "--font-render-hinting=none"]}
    exe = find_chrome()
    if exe:
        kw["executable_path"] = exe
    with sync_playwright() as pw:
        b = pw.chromium.launch(**kw)
        page = b.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        page.goto("file:///" + os.path.join(HERE, "demo_paper.html").replace("\\", "/"))
        try:
            page.evaluate("document.fonts.ready.then(() => true)")
        except Exception:
            pass
        page.wait_for_timeout(500)
        for k in range(FRAMES):
            page.evaluate("t => window.renderFrame(t)", (k + 1) / FRAMES)
            page.wait_for_timeout(16)
            page.screenshot(path=os.path.join(tmp, f"f{k:03d}.png"))
            if (k + 1) % 11 == 0:
                print(f"   {k+1}/{FRAMES}")
        b.close()

    frames = [Image.open(os.path.join(tmp, f"f{k:03d}.png")).convert("RGB") for k in range(FRAMES)]
    durs = [FRAME_MS] * (FRAMES - 1) + [FRAME_MS * 14]
    out = os.path.join(REPO, "assets", "demo.webp")
    frames[0].save(out, format="WEBP", save_all=True, append_images=frames[1:],
                   duration=durs, loop=0, quality=82, method=6)
    print(f"→ {out}  {os.path.getsize(out)/1024:.0f} KB  {frames[0].size}  {sum(durs)/1000:.1f}s")
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)


if __name__ == "__main__":
    main()
