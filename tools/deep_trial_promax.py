# -*- coding: utf-8 -*-
"""Pro Max 深度实测：用 loadsim 生成的「全真」负荷数据（多月 × 96 点）驱动全部 25 个 action。

用法：python tools/deep_trial_promax.py [days]
产出：build_release/deep_trial_promax_report.json + 控制台摘要
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pro_max.analysis.loadsim_model import LoadSimulationParams, simulate_from_params  # noqa: E402
from pro_max.professional.actions import run_action  # noqa: E402
from pro_max.professional.model import ProfessionalModel, SourceGroup  # noqa: E402
from pro_max.professional.wiring import build_professional_services  # noqa: E402

PERIODS = {
    str(m): [{"type": "charge", "start": 0, "end": 6}, {"type": "discharge", "start": 16, "end": 22}]
    for m in range(1, 13)
}


def action_names():
    qml = (Path(ROOT) / "pro_max" / "qml" / "ProfessionalWindow.qml").read_text(encoding="utf-8")
    names = set(re.findall(r'actionName:\s*"([^"]+)"', qml))
    names |= set(re.findall(r'win\.run\("([^"]+)"\)', qml))
    names |= set(re.findall(r'bridge\.runAction\(\s*"([^"]+)"', qml))
    return sorted(names)


def make_groups(days: int):
    sim = simulate_from_params(LoadSimulationParams(days=days), seed=42)
    arr = np.asarray(sim["load_array"], dtype=float)
    dates = [str(d) for d in sim["date_labels"]]
    times = list(sim["time_labels"])

    by_month = defaultdict(list)
    for i, d in enumerate(dates):
        by_month[d[:7]].append(i)

    groups = []
    for n, month in enumerate(sorted(by_month)):
        rows = by_month[month]
        groups.append(
            SourceGroup(
                index=n,
                asset="TRIAL",
                month=month,
                billing={"value": 600},
                multiplier=1.0,
                data={
                    "load_array": arr[rows],
                    "time_labels": times,
                    "date_labels": [dates[i] for i in rows],
                },
            )
        )
    return groups, arr


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    groups, arr = make_groups(days)

    services = build_professional_services()
    model = ProfessionalModel("A", services)
    model.load(groups, province="浙江", periods=PERIODS)
    model.recalculate()

    tmp = tempfile.mkdtemp(prefix="lg_deep_trial_")
    records = []

    for name in action_names():
        payload = {"output_dir": tmp} if name == "htmlReport" else {}
        t0 = time.time()
        rec = {"name": name, "ok": False, "title": "", "error": ""}
        try:
            res = run_action(model, name, payload, lambda a, b: None, threading.Event())
            rec["ok"] = bool(isinstance(res, dict) and res.get("title") and res.get("text"))
            rec["title"] = str(res.get("title", ""))[:40] if isinstance(res, dict) else ""
            rec["text_head"] = str(res.get("text", ""))[:120].replace("\n", " / ") if isinstance(res, dict) else ""
        except Exception as e:  # noqa: BLE001
            rec["error"] = repr(e)[:300]
        rec["sec"] = round(time.time() - t0, 2)
        records.append(rec)
        print("%-18s %5.1fs %s %s" % (name, rec["sec"], "OK " if rec["ok"] else "FAIL", rec["title"] or rec["error"]))

    # 状态快照
    snap = {
        "days": days,
        "shape": list(arr.shape),
        "months": sorted(g.month for g in groups),
        "state": str(model.state() if hasattr(model, "state") else ""),
    }
    report = {"records": records, "snapshot": snap, "tmp": tmp}
    out = os.path.join(ROOT, "build_release", "deep_trial_promax_report.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    bad = [r for r in records if not r["ok"]]
    print("\nDEEP TRIAL PROMAX: %d/%d ok" % (len(records) - len(bad), len(records)))
    for r in bad:
        print("  FAIL", r["name"], r["error"])
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
