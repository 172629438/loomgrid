from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, Property, Slot, QUrl
from PySide6.QtQml import QQmlEngine, QQmlComponent


QML_DIR = Path(__file__).resolve().parents[1] / "pro" / "qml"


class SmokeBridge(QObject):
    @Property("QVariantMap", constant=True)
    def status(self):
        return {
            "province": "浙江",
            "hasStrategy": True,
            "groupCount": 2,
            "hasBilling": True,
        }

    @Property(str, constant=True)
    def warning(self):
        return ""

    @Property(str, constant=True)
    def message(self):
        return ""

    @Property("QVariantMap", constant=True)
    def state(self):
        return {
            "asset": "测试资产",
            "mode": "A",
            "province": "浙江",
            "months": ["2024-01"],
            "dailyMonth": "2024-01",
            "availableDays": 31,
            "simulated": False,
            "capacityText": "容量线:1000.00",
            "ratedPower": 100.0,
            "needCapacity": False,
            "ignoreNegative": True,
            "capacityMode": "two_two",
            "estimate": "min_feasible",
            "chargeOptions": ["充电1"],
            "dischargeOptions": ["放电1"],
            "chargeOption": "充电1",
            "dischargeOption": "放电1",
            "targetDays": 330,
            "effectiveDays": 28,
            "capacity": 100.0,
            "dod": 95,
            "efficiency": 93,
            "unitPower": 125.0,
            "unitCapacity": 261.248,
            "satisfiedDays": 0,
            "annualizedDays": 0,
            "scale": {
                "rte": "88.35%",
                "text": "单柜数量: 1 台",
            },
        }

    @Property("QVariantMap", constant=True)
    def monthly(self):
        return {
            "headers": ["月份", "充电1", "放电1"],
            "rows": [["2024-01", "100", "200"]],
        }

    @Property("QVariantMap", constant=True)
    def daily(self):
        return {
            "headers": ["日期", "充电1", "放电1"],
            "rows": [["2024-01-01", "100", "200"]],
        }

    @Property("QVariantMap", constant=True)
    def preview(self):
        return {
            "month": "2024-01",
            "day": 1,
            "maxDay": 31,
            "source": "",
            "error": "",
            "charge": {},
            "discharge": {},
            "pvEnergy": 0.0,
        }

    @Property("QVariantMap", constant=True)
    def simulation(self):
        return {
            "years": ["2024"],
            "year": "2024",
            "rows": [],
            "strategies": ["不模拟", "循环复制", "平均曲线"],
            "averageAll": False,
            "allYears": False,
        }

    @Property("QVariantMap", constant=True)
    def pv(self):
        return {
            "months": [],
            "month": "",
            "headers": [],
            "rows": [],
            "summary": "",
        }

    @Slot()
    def cancel(self):
        pass

    @Slot()
    def windowClosing(self):
        pass

    @Slot(str, int)
    def drawPreview(self, month, day):
        pass


def _load_window(gui, filename):

    engine = QQmlEngine()
    errors = []

    engine.warnings.connect(
        lambda warnings: errors.extend(
            e.toString() for e in warnings
        )
    )

    theme = {
        "bgBase": "#f4f4f4",
        "bgPanel": "#ffffff",
        "bgRaised": "#eeeeee",
        "textPrimary": "#191919",
        "textSecondary": "#555555",
        "textTertiary": "#888888",
        "accent": "#806137",
        "accentInk": "#ffffff",
        "lineSubtle": "#dddddd",
        "danger": "#a02d24",
        "fs1": 11,
        "fs2": 13,
        "fs3": 15,
        "fs4": 17,
        "fs5": 20,
        "fs6": 24,
        "rad2": 6,
        "rad3": 10,
    }

    # 2026-12-27 Fluent 重构：LgBtn 等控件改用新 token（surfaceHover / onAccent /
    # focus / primaryHeight / controlHeight / radiusCtl / fControl …）。
    # 手写的旧主题碎片已经不够用 → 用真实 theme_map 打底，旧键再覆盖（仍测旧主题兼容）。
    from lgui.theme import theme_map

    merged = dict(theme_map("light"))
    merged.update(theme)
    theme = merged

    engine.rootContext().setContextProperty("theme", theme)

    bridge = SmokeBridge()

    component = QQmlComponent(
        engine,
        QUrl.fromLocalFile(str(QML_DIR / filename)),
    )

    assert not component.isError(), "\n".join(
        error.toString() for error in component.errors()
    )

    window = component.createWithInitialProperties({
        "bridge": bridge,
    })

    assert window is not None, "\n".join(
        error.toString() for error in component.errors()
    )

    window.show()
    gui.processEvents()
    window.close()
    gui.processEvents()

    fatal = [
        error for error in errors
        if any(
            marker in error
            for marker in (
                "ReferenceError",
                "TypeError",
                "is not a type",
                "Cannot assign",
                "Required property",
                "Unable to assign",
                "Binding loop",
            )
        )
    ]

    assert not fatal, "\n".join(fatal)

    window.deleteLater()
    engine.deleteLater()
    gui.processEvents()


def test_professional_window_loads():
    """子进程里逐个加载（同 test_preview_qml：离屏 Qt 在完整套件里 deleteLater/processEvents 会 access violation）。"""
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    here = Path(__file__).resolve().parent
    for filename in ("ProfessionalModeDialog.qml", "ProfessionalWindow.qml"):
        code = (
            "import os, sys\n"
            "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
            "sys.path.insert(0, r'%s')\n"
            "sys.path.insert(0, r'%s')\n"
            "from PySide6.QtGui import QGuiApplication\n"
            "app = QGuiApplication([])\n"
            "from test_professional_qml import _load_window\n"
            "_load_window(app, r'%s')\n"
            "print('PRO_QML_OK')\n"
        ) % (str(root), str(here), filename)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, "-c", code], cwd=str(root), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=240, env=env)
        out = (r.stdout or "") + (r.stderr or "")
        assert r.returncode == 0 and "PRO_QML_OK" in out, filename + "\n" + out[-2000:]
