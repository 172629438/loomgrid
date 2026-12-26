# -*- coding: utf-8 -*-
"""落地页用的两张图：og 分享卡（docs/assets/og.png）与纸本三引擎图版（docs/assets/engines.webp）

用法：
    python tools/readme_paper/render_docs_assets.py
"""
from __future__ import annotations

import os
import shutil

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DOCS = os.path.join(REPO, "docs", "assets")

import render_readme as rr  # noqa: E402

PAGES = [
    ("og_card.html", "og.png", 1200, 630),
    ("docs_engines.html", "engines.webp", 2000, 640),
]


def main() -> None:
    rr.ensure_fonts()
    exe = None
    for cand in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                 r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(cand):
            exe = cand
            break
    kw = {"args": ["--allow-file-access-from-files", "--force-color-profile=srgb",
                   "--font-render-hinting=none"]}
    if exe:
        kw["executable_path"] = exe
    with sync_playwright() as pw:
        b = pw.chromium.launch(**kw)
        for html, out, w, h in PAGES:
            page = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            page.goto("file:///" + os.path.join(HERE, html).replace("\\", "/"))
            try:
                page.evaluate("document.fonts.ready.then(() => true)")
            except Exception:
                pass
            page.wait_for_timeout(500)
            raw = os.path.join(HERE, "_raw2.png")
            page.screenshot(path=raw)
            page.close()
            im = Image.open(raw)
            if im.size != (w, h):
                im = im.resize((w, h), Image.LANCZOS)
            dst = os.path.join(DOCS, out)
            if out.endswith(".webp"):
                im.convert("RGB").save(dst, format="WEBP", quality=92, method=6)
            else:
                im.convert("RGB").save(dst, optimize=True)
            print(f"{out:16} {im.size[0]}x{im.size[1]}  {os.path.getsize(dst)/1024:.0f} KB")
        b.close()
    try:
        os.remove(os.path.join(HERE, "_raw2.png"))
    except OSError:
        pass
    # favicon: GPT-6.3 Astra 设计的「能量织境」图标（assets/loomgrid-icon-256.png）
    icon = os.path.join(REPO, "assets", "loomgrid-icon-256.png")
    if os.path.exists(icon):
        im = Image.open(icon).convert("RGBA")
        for s in (256, 180, 48, 32, 16):
            im.resize((s, s), Image.LANCZOS).save(os.path.join(DOCS, "loomgrid-icon-%d.png" % s))
        print("docs/assets/loomgrid-icon-*.png refreshed")


if __name__ == "__main__":
    main()
