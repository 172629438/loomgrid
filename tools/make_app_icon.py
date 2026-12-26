# -*- coding: utf-8 -*-
"""鎶?branding/loomgrid-icon.svg 娓叉垚澶氬昂瀵?PNG + icon.ico锛屽苟鏀捐繘 pro/resources 涓?pro_max/resources銆?
鐢ㄦ硶锛歱ython tools/make_app_icon.py
"""
from __future__ import annotations

import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = os.path.join(ROOT, "assets", "loomgrid-icon.svg")
SIZES = [16, 24, 32, 48, 64, 128, 256]


def main():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841
    renderer = QSvgRenderer(SVG)
    if not renderer.isValid():
        print("bad svg", SVG)
        return 1

    out_dir = os.path.join(ROOT, "branding", "png")
    os.makedirs(out_dir, exist_ok=True)

    png_paths = []
    for s in SIZES:
        img = QImage(s, s, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(p)
        p.end()
        path = os.path.join(out_dir, "loomgrid-%d.png" % s)
        img.save(path)
        png_paths.append(path)

    from PIL import Image

    imgs = [Image.open(p).convert("RGBA") for p in png_paths]
    ico = os.path.join(ROOT, "branding", "icon.ico")
    imgs[-1].save(ico, format="ICO", sizes=[(s, s) for s in SIZES])

    for pkg in ("pro", "pro_max"):
        d = os.path.join(ROOT, pkg, "resources")
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(ico, os.path.join(d, "icon.ico"))
        shutil.copyfile(png_paths[-1], os.path.join(d, "icon-256.png"))

    print("wrote", ico, "sizes", SIZES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

