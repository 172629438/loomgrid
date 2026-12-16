# -*- coding: utf-8 -*-
"""落地页「对比度扫描」——按 WCAG 2.x 相对亮度，把每个有字的元素算一遍。

用法：
    python tools/qa_contrast_scan.py              # 扫 docs/index.html（1440）
    python tools/qa_contrast_scan.py --mobile     # 390 宽
    python tools/qa_contrast_scan.py --url URL

判据：普通文字 >= 4.5:1；大字（>=24px，或 >=18.66px 且 700+）>= 3:1。
半透明文字（rgba）先与背景合成再算；背景取最近的实色 backgroundColor，向上合成到底。
退出码：0 = 全部通过（或只有「未判定」）；1 = 有不达标。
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
  const parse = (s) => {
    const m = String(s).match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[,\s\/]+/).filter(Boolean).map(parseFloat);
    return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
  };
  const over = (fg, bg) => ({
    r: fg.r * fg.a + bg.r * (1 - fg.a),
    g: fg.g * fg.a + bg.g * (1 - fg.a),
    b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1
  });
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };

  const out = [];
  const seen = new Set();

  const bgOf = (el) => {
    // 自底向上收集背景色，最后合成
    const layers = [];
    let n = el;
    while (n && n.nodeType === 1) {
      const cs = getComputedStyle(n);
      const c = parse(cs.backgroundColor);
      if (c && c.a > 0) layers.push(c);
      n = n.parentElement;
    }
    let base = {r: 255, g: 255, b: 255, a: 1};
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return base;
  };

  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const txt = node.nodeValue.replace(/\s+/g, ' ').trim();
    if (txt.length < 2) continue;
    const el = node.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (typeof el.checkVisibility === 'function' && !el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
    if (el.closest('.sr,.skip,[hidden]')) continue;
    const fg = parse(cs.color);
    if (!fg) continue;
    const bg = bgOf(el);
    const eff = over(fg, bg);
    const fs = parseFloat(cs.fontSize);
    const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const need = large ? 3 : 4.5;
    const r = ratio(eff, bg);
    if (r < need) {
      const cls = String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || '').split(' ')[0];
      out.push({
        tag: el.tagName, cls, txt: txt.slice(0, 28),
        color: cs.color, bg: 'rgb(' + Math.round(bg.r) + ',' + Math.round(bg.g) + ',' + Math.round(bg.b) + ')',
        contrast: Math.round(r * 100) / 100, need, fs: Math.round(fs * 10) / 10, fw
      });
    }
  }
  return {fails: out, total: seen.size};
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
    ap.add_argument("--mobile", action="store_true")
    args = ap.parse_args()
    url = args.url or file_url(os.path.join(REPO, "docs", "index.html")) + "?pre=0"
    w, h = (390, 844) if args.mobile else (1440, 900)

    from playwright.sync_api import sync_playwright

    kw = {"args": ["--allow-file-access-from-files"]}
    exe = find_browser()
    if exe:
        kw["executable_path"] = exe

    with sync_playwright() as pw:
        b = pw.chromium.launch(**kw)
        page = b.new_page(viewport={"width": w, "height": h})
        page.goto(url)
        page.wait_for_timeout(900)
        res = page.evaluate(SCAN_JS)
        b.close()

    fails = res["fails"]
    print("检查文本元素:", res["total"])
    print("不达标文本:", len(fails))
    for f in fails[:60]:
        print("  ", json.dumps(f, ensure_ascii=False))
    print("结果:", "FAIL" if fails else "PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
