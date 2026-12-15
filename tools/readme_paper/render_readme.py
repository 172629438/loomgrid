# -*- coding: utf-8 -*-
"""渲染 README 纸本画册的全部图版 → assets/readme/*.png

用法：
    python tools/readme_paper/render_readme.py

依赖：playwright + 本机 Chrome/Edge、pillow。
字体：tools/readme_paper/_fonts/ 下的 NotoSerifCJKsc-{Regular,SemiBold}.otf；
      缺失时本脚本自动从 notofonts/noto-cjk 下载（共 ~50 MB，已 .gitignore）。
"""
from __future__ import annotations

import os
import urllib.request

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(REPO, "assets", "readme")
FONT_BASE = ("https://raw.githubusercontent.com/notofonts/noto-cjk/main/"
             "Serif/OTF/SimplifiedChinese/NotoSerifCJKsc-{w}.otf")


def ensure_fonts() -> None:
    d = os.path.join(HERE, "_fonts")
    os.makedirs(d, exist_ok=True)
    for w in ("Regular", "SemiBold"):
        p = os.path.join(d, f"NotoSerifCJKsc-{w}.otf")
        if not os.path.exists(p) or os.path.getsize(p) < 1000000:
            print(f"下载字体 {w} ...")
            urllib.request.urlretrieve(FONT_BASE.format(w=w), p)

PAGES = [
    ("seal.html", "seal.png", 512, 512, True),
    ("banner.html", "banner.png", 2400, 1020, False),
    ("plate_day.html", "plate-01-day.png", 2400, 1084, False),
    ("plate_engines.html", "plate-02-engines.png", 2400, 1052, False),
    ("plate_arch.html", "plate-03-architecture.png", 2400, 905, False),
    ("plate_trust.html", "plate-04-trust.png", 2400, 720, False),
    ("plate_flow.html", "plate-05-flow.png", 2400, 478, False),
    ("plate_versions.html", "plate-06-versions.png", 2400, 600, False),
]


def main() -> None:
    ensure_fonts()
    os.makedirs(OUT, exist_ok=True)
    exe = None
    for cand in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                 r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(cand):
            exe = cand
            break
    launch_kw = {"args": ["--allow-file-access-from-files",
                          "--force-color-profile=srgb",
                          "--font-render-hinting=none"]}
    if exe:
        launch_kw["executable_path"] = exe
    with sync_playwright() as pw:
        b = pw.chromium.launch(**launch_kw)
        for html, out, w, h, transparent in PAGES:
            page = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            page.goto("file:///" + os.path.join(HERE, html).replace("\\", "/"))
            try:
                page.evaluate("document.fonts.ready.then(() => true)")
            except Exception:
                pass
            page.wait_for_timeout(500)
            raw = os.path.join(HERE, "_raw.png")
            page.screenshot(path=raw, omit_background=transparent)
            page.close()
            im = Image.open(raw)
            if im.size != (w, h):
                im = im.resize((w, h), Image.LANCZOS)
            dst = os.path.join(OUT, out)
            if transparent:
                im.save(dst, optimize=True)
            else:
                im.convert("RGB").save(dst, optimize=True)
            print(f"{out:26} {im.size[0]}x{im.size[1]}  {os.path.getsize(dst)/1024:.0f} KB")
        b.close()
    try:
        os.remove(os.path.join(HERE, "_raw.png"))
    except OSError:
        pass


if __name__ == "__main__":
    main()
