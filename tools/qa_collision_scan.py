# -*- coding: utf-8 -*-
"""落地页「撞车扫描」——找看不见却点得到的叠加层，以及中心被盖住的控件。

用法：
    python tools/qa_collision_scan.py                  # 扫 docs/index.html
    python tools/qa_collision_scan.py --after-tune     # 先点开小曲面板再扫
    python tools/qa_collision_scan.py --url URL

判据：
  1) 「隐形拦截器」：position 为 absolute/fixed、opacity<0.05、可见性不是 display:none，
     却 pointer-events != none，且尺寸 >= 20×20 —— 这类元素会吃掉它覆盖处的点击。
  2) 「被盖住的控件」：视口内可见的 button / a[href] / input / select / summary，取中心点
     elementFromPoint，若既不是它自己也不是它的后代，也不是它的祖先，则报「被盖」。
退出码：0 = 干净；1 = 有命中。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

SCAN_JS = r"""
() => {
  const invisible = [];
  const covered = [];
  const vw = window.innerWidth, vh = window.innerHeight;

  // 1) 隐形拦截器
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    if (r.width < 20 || r.height < 20) continue;
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (parseFloat(cs.opacity) >= 0.05) continue;
    if (cs.pointerEvents === 'none') continue;
    if (cs.position !== 'absolute' && cs.position !== 'fixed') continue;
    invisible.push({
      tag: el.tagName, id: el.id, cls: String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).slice(0, 60),
      w: Math.round(r.width), h: Math.round(r.height), pos: cs.position, opacity: cs.opacity
    });
  }

  // 2) 视口内可见交互控件，中心是否被盖
  const sel = 'button, a[href], input, select, summary, [tabindex="0"]';
  const seen = new Set();
  const reallyVisible = (el, cs) => {
    if (cs.display === 'none' || cs.visibility === 'hidden') return false;
    if (typeof el.checkVisibility === 'function') {
      return el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
    }
    return parseFloat(cs.opacity) >= 0.05;
  };
  for (const el of document.querySelectorAll(sel)) {
    if (seen.has(el)) continue; seen.add(el);
    const cs = getComputedStyle(el);
    if (!reallyVisible(el, cs)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    if (r.right < 0 || r.bottom < 0 || r.left > vw || r.top > vh) continue;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    if (cx < 0 || cy < 0 || cx > vw || cy > vh) continue;
    const hit = document.elementFromPoint(cx, cy);
    if (!hit) continue;
    if (hit === el || el.contains(hit) || hit.contains(el)) continue;
    covered.push({
      tag: el.tagName, id: el.id, cls: String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).slice(0, 50),
      txt: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 24),
      hit: hit.tagName + (hit.id ? '#' + hit.id : '') + (hit.className ? '.' + String(hit.className).split(' ')[0] : '')
    });
  }
  return {invisible, covered};
}
"""


def file_url(path: str) -> str:
    return 'file:///' + quote(path.replace('\\', '/'), safe=':/')


def find_browser():
    for c in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(c):
            return c
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None)
    ap.add_argument("--after-tune", action="store_true", help="先点开 #tuneFab 打开小曲面板再扫")
    ap.add_argument("--viewport", default="1440x900")
    args = ap.parse_args()
    url = args.url or file_url(os.path.join(REPO, "docs", "index.html")) + "?pre=0"
    w, h = (int(x) for x in args.viewport.lower().split("x"))

    from playwright.sync_api import sync_playwright

    kw = {"args": ["--allow-file-access-from-files"]}
    exe = find_browser()
    if exe:
        kw["executable_path"] = exe

    with sync_playwright() as pw:
        b = pw.chromium.launch(**kw)
        page = b.new_page(viewport={"width": w, "height": h})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(url)
        page.wait_for_timeout(700)
        if args.after_tune:
            page.click("#tuneFab")
            page.wait_for_timeout(500)
        res = page.evaluate(SCAN_JS)
        b.close()

    print("隐形拦截器:", len(res["invisible"]))
    for x in res["invisible"]:
        print("  ", json.dumps(x, ensure_ascii=False))
    print("中心被盖控件:", len(res["covered"]))
    for x in res["covered"][:30]:
        print("  ", json.dumps(x, ensure_ascii=False))
    if errs:
        print("pageerror:", errs[:3])
    bad = bool(res["invisible"] or res["covered"] or errs)
    print("结果:", "FAIL" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
