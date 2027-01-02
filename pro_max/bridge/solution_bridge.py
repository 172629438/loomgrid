# -*- coding: utf-8 -*-
"""「一键方案」桥（QObject）—— 只挂在 Pro Max；Pro 不含此模块。"""
from __future__ import annotations

import os
import threading
import traceback
from typing import Any

from PySide6.QtCore import Property, QObject, QStandardPaths, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from pro_max.solution import pipeline as _pipeline


class SolutionBridge(QObject):
    busyChanged = Signal()
    stateChanged = Signal()
    messageChanged = Signal()
    summaryChanged = Signal()
    candidatesChanged = Signal()
    resultChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._busy = False
        self._state = "idle"           # idle / analyzing / ready / generating / done / error
        self._message = ""
        self._summary = ""
        self._candidates: list = []
        self._recommended_units = 0
        self._recommended_model = ""
        self._curve_url = ""
        self._result: dict = {}
        self._ctx: dict | None = None
        self._province = ""
        self._account_name = ""
        self._params: dict = {}
        self._site: dict = {}

    # ---- properties ----
    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property(str, notify=messageChanged)
    def message(self):
        return self._message

    @Property(str, notify=summaryChanged)
    def summary(self):
        return self._summary

    @Property("QVariantList", notify=candidatesChanged)  # type: ignore[arg-type]
    def candidates(self):
        return self._candidates

    @Property(int, notify=candidatesChanged)
    def recommendedUnits(self):
        return self._recommended_units

    @Property(str, notify=candidatesChanged)
    def recommendedModel(self):
        return self._recommended_model

    @Property(str, notify=summaryChanged)
    def curveImage(self):
        return self._curve_url

    @Property("QVariantMap", notify=resultChanged)  # type: ignore[arg-type]
    def result(self):
        return self._result

    @Property(str, notify=stateChanged)
    def province(self):
        return self._province

    @Property(str, notify=summaryChanged)
    def accountName(self):
        """识别到的户名（给向导当默认项目名）。"""
        return self._account_name

    @Property(str, constant=True)
    def defaultOutDir(self):
        base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or os.path.expanduser("~")
        return os.path.normpath(os.path.join(base, "LoomGrid方案"))

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def provinces(self):
        """已装好的省模型（templates 目录里的「储能收益测算-<省>.xlsx」）。"""
        try:
            from pro_max.solution.province.loader import available_provinces
            return available_provinces()
        except Exception:
            return []

    # ---- helpers ----
    def _set_busy(self, v: bool):
        self._busy = bool(v)
        self.busyChanged.emit()

    def _set_state(self, s: str, msg: str = ""):
        self._state = s
        if msg:
            self._message = msg
            self.messageChanged.emit()
        self.stateChanged.emit()

    @staticmethod
    def _error(message: str) -> dict:
        return {"ok": False, "error": message}

    def _fail(self, exc: Exception):
        traceback.print_exc()
        self._set_busy(False)
        self._set_state("error", f"{type(exc).__name__}: {exc}")

    # ---- slots ----
    @Slot(str, str, str, str)
    def analyze(self, bill_pdf: str, load_xlsx: str, province: str, out_dir: str):
        self.analyzeWithShave(bill_pdf, load_xlsx, province, out_dir, 300.0)

    @Slot(str, str, str, str, float)
    def analyzeWithShave(self, bill_pdf: str, load_xlsx: str, province: str, out_dir: str,
                         shave_kw: float):
        self._start_analyze(bill_pdf, load_xlsx, province, out_dir, shave_kw, None, None)

    @Slot(str, str, str, str, float, "QVariantMap", "QVariantMap")
    def analyzeFull(self, bill_pdf: str, load_xlsx: str, province: str, out_dir: str,
                    shave_kw: float, params: Any, site: Any):
        """带假设参数（折现率/EPC/DOD…）与接入条件（变压器容量/面积…）的分析。"""
        self._start_analyze(bill_pdf, load_xlsx, province, out_dir, shave_kw, params, site)

    def _start_analyze(self, bill_pdf, load_xlsx, province, out_dir, shave_kw, params, site):
        if self._busy:
            return
        bill_pdf = (bill_pdf or "").strip().strip('"')
        load_xlsx = (load_xlsx or "").strip().strip('"')
        if not bill_pdf or not os.path.exists(bill_pdf):
            self._set_state("error", "请选择电费单 PDF（或电费汇总 xlsx）")
            return
        if not load_xlsx or not os.path.exists(load_xlsx):
            self._set_state("error", "请选择负荷数据 xlsx")
            return
        # 新一轮分析：清掉上一轮的摘要/候选/曲线/结果，避免界面显示过期数据
        self._ctx = None
        self._summary = ""
        self._curve_url = ""
        self._candidates = []
        self._recommended_units = 0
        self._recommended_model = ""
        self._result = {}
        self._account_name = ""
        self.summaryChanged.emit()
        self.candidatesChanged.emit()
        self.resultChanged.emit()
        self._set_busy(True)
        self._set_state("analyzing", "正在识别电费单与负荷数据…")
        prov = (province or "").strip()

        def work():
            try:
                shave = float(shave_kw) if shave_kw and shave_kw > 0 else 300.0
                ctx = _pipeline.analyze_inputs(bill_pdf, load_xlsx, province=prov or None,
                                               shave_kw=shave, params=params, site=site)
                self._params = dict(ctx.get("params") or {})
                self._site = dict(ctx.get("site") or {})
                bill, load = ctx["bill"], ctx["load"]
                lines = [
                    f"户号 {bill.account_no} · {bill.account_name}",
                    f"{bill.category} · {bill.voltage} · {bill.market_attr}",
                    f"电费单 {bill.bill_count} 张 / {len(bill.months)} 个月：年电量 {bill.annual_kwh:,.0f} kWh"
                    f"，年电费 {bill.annual_amount:,.2f} 元，均价 {bill.avg_price:.4f} 元/kWh，最大需量 {bill.max_demand_kw:.0f} kW",
                    f"负荷：{load.points:,} 点 / {load.days} 天（缺 {load.missing_points} 点）"
                    f"｜峰值 {load.peak_kw:.0f} kW，谷值 {load.min_kw:.0f} kW，均值 {load.avg_kw:.0f} kW，负荷率 {load.load_rate:.1%}",
                    f"年购电 {load.kwh_buy:,.0f} kWh，反送 {load.kwh_sell:,.0f} kWh",
                ]
                self._summary = "\n".join(lines)
                self._province = ctx["province"]
                self._account_name = bill.account_name
                # 曲线预览图（24h 概览）
                od = (out_dir or "").strip().strip('"') or self.defaultOutDir
                os.makedirs(od, exist_ok=True)
                try:
                    from pro_max.solution.charts import overview_curve
                    p = overview_curve(load, os.path.join(od, "曲线"))
                    self._curve_url = QUrl.fromLocalFile(p).toString() if p else ""
                except Exception:
                    self._curve_url = ""
                self._candidates = [
                    {
                        "units": c.units, "model": c.model_name, "kw": c.kw, "kwh": c.kwh,
                        "epc": round(c.epc), "year1": round(c.year1), "total10y": round(c.total10y),
                        "payback": c.payback, "demand_saving": round(c.demand_saving),
                        "feasible": c.feasible, "note": c.note,
                    }
                    for c in ctx["candidates"]
                ]
                rec = ctx["recommended"] or ctx["candidates"][0]
                self._recommended_units = rec.units
                self._recommended_model = rec.model_name
                self._ctx = ctx
                self.summaryChanged.emit()
                self.candidatesChanged.emit()
                self._set_busy(False)

                rec_txt = (f"识别完成，推荐 {rec.units} 台 · {rec.model_name}"
                           f"（回本 {rec.payback:.2f} 年，10 年收益 {rec.total10y / 10000:.1f} 万元）。")
                self._set_state("ready", rec_txt)
            except Exception as exc:  # noqa: BLE001
                self._fail(exc)

        threading.Thread(target=work, daemon=True).start()

    @Slot(int, str, str, str)
    def generate(self, units: int, model_name: str, project_name: str, out_dir: str):
        if self._busy:
            return
        if self._ctx is None:
            self._set_state("error", "请先完成「开始分析」")
            return
        od = (out_dir or "").strip().strip('"')
        if not od:
            self._set_state("error", "请选择输出目录")
            return
        self._set_busy(True)
        self._set_state("generating", "正在生成方案（PPTX / 测算表 / 曲线）…")
        ctx = self._ctx

        def work():
            try:
                res = _pipeline.generate_solution(
                    ctx, od, units=int(units), model_name=(model_name or None),
                    project_name=(project_name or "").strip() or None,
                )
                self._result = res
                self.resultChanged.emit()
                self._set_busy(False)
                self._set_state("done", (
                    f"方案已生成（{res.get('units')} 台 · {res.get('model_name')}，"
                    f"回本 {float(res.get('payback', 0)):.2f} 年，"
                    f"10 年收益 {float(res.get('total10y', 0)) / 10000:.1f} 万元）："
                    + str(res.get("pptx", ""))
                ))
            except Exception as exc:  # noqa: BLE001
                self._fail(exc)

        threading.Thread(target=work, daemon=True).start()

    @Slot(str)
    def openPath(self, path: str):
        """用系统默认程序打开文件（或已存在的目录）。"""
        p = (path or "").strip().strip('"')
        if not p or not os.path.exists(p):
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    @Slot(str)
    def openDir(self, path: str):
        """打开目录；不存在则先创建（输出目录默认路径常常还没建）。"""
        p = (path or "").strip().strip('"')
        if not p:
            return
        try:
            os.makedirs(p, exist_ok=True)
        except OSError:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    @Property("QVariantMap", notify=stateChanged)  # type: ignore[arg-type]
    def params(self):
        """当前生效的假设参数（未指定时回填省模型默认值，供向导显示）。"""
        from pro_max.solution.finance_model import normalize_params
        p = normalize_params(self._params or None)
        ctx = self._ctx
        if ctx and ctx.get("models"):
            m = ctx["models"][0]
            if p.get("epc_per_wh") is None:
                p["epc_per_wh"] = m.epc_per_wh
            if p.get("dod") is None:
                p["dod"] = m.dod
            if p.get("efficiency") is None:
                p["efficiency"] = m.charge_eff
            if p.get("run_days") is None:
                p["run_days"] = m.run_days
            if p.get("demand_fee") is None:
                p["demand_fee"] = m.demand_fee
        return p

    @Property("QVariantMap", notify=stateChanged)  # type: ignore[arg-type]
    def site(self):
        return dict(self._site or {})

    # ---- 帮助 / 收资模板 / 版本 / 投后 / 台账 ----
    @Slot(result="QVariantList")
    def glossary(self):
        from pro_max.solution.onboarding import glossary
        return glossary()

    @Slot(result="QVariantList")
    def tips(self):
        from pro_max.solution.onboarding import STEPS
        return list(STEPS)

    @Slot(result="QVariantMap")
    def sampleFiles(self):
        from pro_max.solution.onboarding import sample_files
        return sample_files()

    @Slot(str, result="QVariantMap")
    def writeCollectTemplate(self, path_or_url: str):
        from pro_max.solution.onboarding import write_collect_template
        try:
            path = write_collect_template(str(path_or_url or ""))
        except Exception as exc:
            return self._error(f"写入模板失败：{exc}")
        return {"ok": True, "path": path}

    @Slot(str, result="QVariantList")
    def versionList(self, out_dir: str):
        from pro_max.solution.versions import list_versions
        try:
            return list_versions((out_dir or "").strip() or self.defaultOutDir)
        except Exception:
            return []

    @Slot(str, str, result="QVariantMap")
    def diffVersions(self, path_a: str, path_b: str):
        from pro_max.solution.versions import diff_versions, load_version
        try:
            a = load_version(path_a)
            b = load_version(path_b)
        except Exception as exc:
            return self._error(f"读取版本失败：{exc}")
        out = diff_versions(a, b)
        out["ok"] = True
        return out

    @Slot(str, result="QVariantMap")
    def compareLatestVersions(self, out_dir: str):
        from pro_max.solution.versions import diff_versions, list_versions, load_version
        rows = list_versions((out_dir or "").strip() or self.defaultOutDir)
        if len(rows) < 2:
            return self._error("至少需要 2 个版本才能对比（每次生成方案会自动保存一个版本）")
        a, b = rows[-2]["path"], rows[-1]["path"]
        try:
            diff = diff_versions(load_version(a), load_version(b))
        except Exception as exc:
            return self._error(f"版本对比失败：{exc}")
        diff["ok"] = True
        diff["files"] = [rows[-2]["name"], rows[-1]["name"]]
        return diff

    @Slot(str, str, float, result="QVariantMap")
    def trackActual(self, baseline_path: str, actual_path: str, predicted_year1: float):
        """投后跟踪：基线bill vs 实际bill 逐月对比（预测 = 方案首年收益）。"""
        from pro_max.solution.bill_xlsx import parse_bill_xlsx
        from pro_max.solution.bill_pdf import parse_bill_pdf
        from pro_max.solution.tracking import build_tracking
        def _parse(path):
            ext = os.path.splitext(path)[1].lower()
            return parse_bill_xlsx(path) if ext in (".xlsx", ".xlsm") else parse_bill_pdf(path)
        try:
            base_bill = _parse(baseline_path)
            actual_bill = _parse(actual_path)
            data = build_tracking(base_bill, actual_bill, float(predicted_year1 or 0.0))
        except Exception as exc:
            return self._error(f"投后跟踪失败：{exc}")
        data["ok"] = True
        return data

    @Slot(result="QVariantMap")
    def portfolio(self):
        """默认输出目录下的项目台账。"""
        return self.portfolioAt(self.defaultOutDir)

    @Slot(str, result="QVariantMap")
    def portfolioAt(self, out_dir: str):
        """指定输出目录下的项目台账（生成时自动写入 out_dir/项目台账.json）。"""
        from pro_max.solution.portfolio import load_ledger, summarize
        base = (out_dir or "").strip() or self.defaultOutDir
        ledger = os.path.join(base, "项目台账.json")
        entries = load_ledger(ledger)
        return {"ledger": ledger, "entries": entries, "summary": summarize(entries)}

    @Slot()
    def reset(self):
        if self._busy:
            return
        self._ctx = None
        self._summary = ""
        self._candidates = []
        self._curve_url = ""
        self._result = {}
        self._recommended_units = 0
        self._recommended_model = ""
        self._state = "idle"
        self._message = ""
        self._params = {}
        self._site = {}
        self.summaryChanged.emit()
        self.candidatesChanged.emit()
        self.resultChanged.emit()
        self.stateChanged.emit()
        self.messageChanged.emit()
