"""独立运行：python -m tests.smoke_strategy_qml
也可从仓库根目录使用 runpy.run_path 执行。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

from PySide6.QtCore import QObject, Property, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from pro.bridge.strategy import StrategyBridge
from pro.model.strategy import StrategyStore, classic_periods


class Host(QObject):
    def __init__(self):
        super().__init__()

        store = StrategyStore()

        store.add_province("浙江")
        store.add_group("浙江", "冬季", [1, 2, 12], classic_periods())

        self._strategy = StrategyBridge(self, cfg=store)

    @Property(QObject, constant=True)
    def strategy(self):
        return self._strategy


def main():
    application = QGuiApplication.instance() or QGuiApplication(sys.argv)

    host = Host()
    engine = QQmlApplicationEngine()

    warnings = []

    def record(items):
        for item in items:
            warnings.append(item.toString())

    engine.warnings.connect(record)

    context = engine.rootContext()

    context.setContextProperty("app", host)

    context.setContextProperty("theme", {
        "bgBase": "#111827",
        "bgPanel": "#172033",
        "bgRaised": "#243147",
        "textPrimary": "#F8FAFC",
        "textSecondary": "#CBD5E1",
        "textTertiary": "#94A3B8",
        "accent": "#67E8F9",
        "accentInk": "#10202D",
        "lineSubtle": "#334155",
        "danger": "#DC2626",
        "fs1": 11,
        "fs2": 12,
        "fs3": 13,
        "fs4": 15,
        "fs5": 18,
        "fs6": 22,
        "rad2": 6,
    })

    path = (
        Path(__file__).resolve().parents[1]
        / "pro"
        / "qml"
        / "strategy"
        / "StrategyManager.qml"
    )

    engine.load(QUrl.fromLocalFile(str(path)))

    if not engine.rootObjects():
        raise RuntimeError(
            "StrategyManager.qml 加载失败：\n" + "\n".join(warnings)
        )

    root = engine.rootObjects()[0]

    result = host.strategy.reload()
    assert result["ok"], result

    assert len(host.strategy.tree) == 1

    result = host.strategy.beginGroup("浙江", "冬季")
    assert result["ok"], result
    assert len(host.strategy.draft["rows"]) == 3

    result = host.strategy.edit("summer", {})
    assert result["ok"], result
    assert len(host.strategy.draft["rows"]) == 4

    result = host.strategy.edit("undo", {})
    assert result["ok"], result
    assert len(host.strategy.draft["rows"]) == 3

    host.strategy.discardGroup()

    root.show()

    for _ in range(4):
        application.processEvents()

    root.close()
    application.processEvents()

    fatal_markers = (
        "ReferenceError:",
        "TypeError:",
        "Cannot assign",
        "is not a type",
        "Cannot read property",
        "Binding loop detected",
        "Unable to assign",
        "is not defined",
        "Required property",
    )

    failures = [
        line for line in warnings
        if any(marker in line for marker in fatal_markers)
    ]

    if failures:
        raise RuntimeError("\n".join(failures))

    print("Strategy QML smoke OK")

    for warning in warnings:
        print("Qt warning:", warning)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
