# -*- coding: utf-8 -*-
"""Pro 深度实测：loadsim 生成的多月宽表 xlsx → 走 pro 全流程（run_headless）→ 统计产物。

用法：python tools/deep_trial_pro.py [days]
产出：build_release/deep_trial_pro_report.json
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pro.contracts import RunSpec  # noqa: E402
from pro.pipeline.headless import run_headless  # noqa: E402
from pro_max.analysis.loadsim_model import LoadSimulationParams, simulate_from_params  # noqa: E402


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 90
    sim = simulate_from_params(LoadSimulationParams(days=days), seed=7)
    arr = np.asarray(sim["load_array"], dtype=float)
    dates = [str(d) for d in sim["date_labels"]]
    times = list(sim["time_labels"])

    tmp = tempfile.mkdtemp(prefix="lg_deep_trial_pro_")
    xlsx = os.path.join(tmp, "模拟负荷_宽表.xlsx")
    df = pd.DataFrame(arr, columns=times)
    df.insert(0, "日期", dates)
    df.to_excel(xlsx, index=False)

    out_dir = os.path.join(tmp, "out")
    os.makedirs(out_dir, exist_ok=True)

    t0 = time.time()
    result = run_headless(
        RunSpec(files=[xlsx], output_dir=out_dir, auto_mapping=True),
    )
    rec = {
        "days": days,
        "shape": list(arr.shape),
        "xlsx_bytes": os.path.getsize(xlsx),
        "sec": round(time.time() - t0, 1),
        "paths": len(result.get("paths") or []),
        "failed": list(result.get("failed") or [])[:5],
        "mappings": len(result.get("mappings") or []),
        "summaries": len(result.get("summaries") or []),
        "report": bool(result.get("report")),
        "out_dir": out_dir,
    }
    print(json.dumps(rec, ensure_ascii=False)[:800])

    out = os.path.join(ROOT, "build_release", "deep_trial_pro_report.json")
    json.dump(rec, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = rec["paths"] > 0 and not rec["failed"]
    print("DEEP TRIAL PRO:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
