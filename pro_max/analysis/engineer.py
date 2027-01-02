"""Ultra 储能工程师综合诊断和容量二维扫描。"""

from __future__ import annotations

from typing import Any

import logging

import numpy as np

from ._source import DEFAULT_API, UltraAPI

log = logging.getLogger(__name__)


class EnergyStorageEngineer:
    """纯 Python 综合诊断，不依赖 GUI 或窗口配置对象。"""

    BESS_COST_PER_KWH_LOW = 600
    BESS_COST_PER_KWH_HIGH = 850

    @classmethod
    def diagnose(
        cls,
        load_array,
        time_labels=None,
        date_labels=None,
        province=None,
        month=None,
        periods=None,
        billing=None,
        transformer_capacity=None,
        system_cost_per_kwh=None,
        force_power_kw=None,
        force_capacity_kwh=None,
        *,
        api: UltraAPI | None = None,
        extensions_config=None,
    ) -> dict:
        """返回报告字典；错误统一返回 {'error': str}。"""

        api = api or DEFAULT_API

        try:
            if load_array is None:
                return {"error": "无有效负荷数据"}

            arr = np.asarray(load_array, dtype=np.float64)

            if arr.size == 0:
                return {"error": "无有效负荷数据"}

            if arr.ndim != 2:
                return {
                    "error": "数据维度异常,需要2D数组(天x时间点)"
                }

            n_days, n_points = arr.shape

            if n_points < 2:
                return {
                    "error": (
                        f"时间分辨率不足(n_points={n_points}),"
                        "至少需要2个时间点"
                    )
                }

            times = (
                list(time_labels)
                if time_labels is not None else None
            )
            dates = (
                list(date_labels)
                if date_labels is not None else None
            )

            report: dict[str, Any] = {
                "data_profile": {
                    "n_days": n_days,
                    "n_points": n_points,
                    "resolution": f"{1440 / n_points:.0f}分钟",
                },
                "consumer": {},
                "demand": {},
                "load_quality": {},
                "recommendation": {},
                "economics": {},
                "risks": [],
            }

            monthly_data = {
                "_all": {
                    "load_array": arr,
                    "date_labels": dates or [],
                }
            }
            # v3.2.31fix（F-ENG-04）：趋势要按月拆（_decompose_load_trend 需 ≥3 个月），
            # 原来只传 {"_all": ...} → 单键 → 恒返回 growth_rate=0 / r_squared=0。
            trend_data = monthly_data
            if dates and len(dates) == n_days:
                _by_month: dict[str, dict[str, Any]] = {}
                for _i, _d in enumerate(dates):
                    _key = str(_d)[:7]
                    _bucket = _by_month.setdefault(_key, {"rows": [], "date_labels": []})
                    _bucket["rows"].append(arr[_i])
                    _bucket["date_labels"].append(_d)
                if len(_by_month) >= 3:
                    trend_data = {
                        _k: {"load_array": np.asarray(_v["rows"]), "date_labels": _v["date_labels"]}
                        for _k, _v in sorted(_by_month.items())
                    }

            # 1. 数据质量门禁。
            health = api._compute_data_health_score(
                monthly_data["_all"]
            )

            report["load_quality"] = {
                "grade": health["grade"],
                "score": health["score"],
                "warnings": health.get("warnings", []),
            }

            threshold = api.DQ_HEALTH_ABORT_THRESHOLD

            if health["score"] < threshold:
                return cls._abort_quality(
                    report, health, threshold
                )

            # 2. 用户画像。
            consumer = api._classify_consumer_type(
                monthly_data
            )
            report["consumer"] = consumer

            # 3. 需量特征。
            demand = api._analyze_demand_characteristics(
                monthly_data,
                transformer_capacity,
            )

            report["demand"] = demand

            report["data_profile"].update({
                "max_demand": demand.get("max_demand", 0),
                "p95_demand": demand.get("p95_demand", 0),
            })

            # 4~6. 极端日、趋势、显示参数。
            report["extreme_days"] = (
                api._extreme_day_analysis(monthly_data)
            )
            report["trend"] = (
                api._decompose_load_trend(trend_data)
            )
            report["display_recommendation"] = (
                api._recommend_display_params(arr, times)
            )

            # 7. 电价匹配。
            tariff_info = cls._tariff(
                report, province, month, api
            )
            # v3.2.31fix: 硬过期门禁标志本地保存——_tariff 写的 economics/risks 随后会被
            # 第 10 步 _economics 覆盖、第 11 步 _risks 整表重建，门禁原来完全失效。
            hard_stale = bool(report.get("tariff", {}).get("hard_stale"))

            # 8. 充放电空间。
            if periods and times:
                cls._spaces(
                    report,
                    arr,
                    times,
                    periods,
                    billing,
                    province,
                    month,
                    api,
                )

            # 9. 容量推荐。
            power, capacity, duration, mode = cls._recommend(
                report,
                tariff_info,
                transformer_capacity,
                force_power_kw,
                force_capacity_kwh,
                api,
            )

            # 10. 套利经济性。
            if province and tariff_info and not hard_stale:
                cls._economics(
                    report,
                    tariff_info,
                    capacity,
                    mode,
                    system_cost_per_kwh,
                    api,
                )

            # 11. 风险研判。
            report["risks"] = cls._risks(
                report,
                province,
                mode,
                power,
                capacity,
                transformer_capacity,
                api,
            )
            if hard_stale:
                report["risks"].insert(
                    0,
                    "🔴 电价数据库已严重过期: "
                    + str(report.get("tariff", {}).get("stale_warning", ""))[:80],
                )

            # 11.5. 需求响应补贴。
            if province and power > 0 and not hard_stale:
                dr = api.estimate_dr_revenue(
                    power,
                    duration,
                    province=province,
                )

                economics = report["economics"]
                economics.setdefault("annual_revenue", 0)

                economics["dr_revenue"] = (
                    dr["annual_dr_revenue"]
                )
                economics["dr_price"] = dr["dr_price"]
                economics["dr_note"] = dr["note"]

                economics["annual_revenue"] += (
                    dr["annual_dr_revenue"]
                )

                economics["total_note"] = (
                    f"含DR补贴¥{dr['annual_dr_revenue']:,.0f}"
                )

                if economics.get("est_cost", 0) > 0:
                    economics["payback_years"] = round(
                        economics["est_cost"]
                        / max(economics["annual_revenue"], 1),
                        1,
                    )
                    # v3.2.31fix: 加 DR 后 ROI 也要同步重算（原 roi_est 停在未含 DR 的值）。
                    economics["roi_est"] = round(
                        economics["annual_revenue"]
                        / economics["est_cost"] * 100,
                        1,
                    )

            # 12. 自然语言摘要。
            report["summary"] = cls._generate_summary(report)

            # 13. 可选扩展。扩展失败不影响主报告。
            extension = api.get("_run_extensions")

            if extension is not None:
                raw = {
                    "load_array": arr,
                    "time_labels": times,
                    "date_labels": dates,
                    "periods": periods,
                    "province": province,
                    "month": month,
                    "tariff_mode": mode,
                    "tariff_info": tariff_info,
                    "recommendation": report["recommendation"],
                    "economics": report["economics"],
                    "spaces": report.get("spaces", {}),
                    "billing": billing,
                }

                try:
                    if extensions_config is None:
                        ext = extension(
                            raw, report
                        )
                    else:
                        # K6 显式启用入口：传入 extensions_config（如 DEFAULT_EXT_CONFIG）
                        ext = extension(
                            raw, report, config=extensions_config
                        )
                    if ext:
                        report["extensions"] = ext
                except Exception as exc:
                    log.debug(
                        "扩展模块运行跳过: %s",
                        exc,
                        exc_info=True,
                    )

            return report

        except Exception as exc:
            log.debug(
                "综合诊断失败: %s",
                exc,
                exc_info=True,
            )
            return {"error": str(exc) or type(exc).__name__}

    @staticmethod
    def _abort_quality(report, health, threshold):
        grade = health["grade"]
        score = health["score"]

        warnings = health.get(
            "warnings",
            [
                "补充更多日期数据",
                "提高采样分辨率至>=96点/日",
            ],
        )

        report["quality_abort"] = True

        report["quality_abort_reason"] = (
            f"数据健康分 {score:.0f}/100 ({grade}级),"
            f"低于安全阈值 {threshold} 分."
            "后续储能方案可能严重失准."
            f"建议:{';'.join(warnings)}"
        )

        report["recommendation"] = {
            "power_kw": 0,
            "capacity_kwh": 0,
            "note": "数据质量不足,未生成推荐",
        }

        report["economics"] = {
            "note": "数据质量不足,未计算经济指标"
        }

        report["risks"] = [
            f"🔴 数据质量{grade}级({score:.0f}分),"
            "不建议基于当前数据做投资决策"
        ]

        report["summary"] = (
            f"⚠ 数据质量不足({grade}级,{score:.0f}分),"
            "已中止自动分析.请补充数据后重试."
        )

        return report

    @staticmethod
    def _tariff(report, province, month, api):
        if not province:
            report["tariff"] = {
                "province": "未指定",
                "note": "请选择省份以获取电价策略",
            }
            return {}

        strategy = api.tariff_to_strategy(
            province, month
        )

        # P1-1：UI 省名（“浙江省”“上海市”“内蒙古（蒙西）”）先精确查，
        # 未命中再按 canonical 短名查（tariff_data 键是“浙江”等）。
        from .province_names import canonical_tariff_name

        tariff_db = getattr(api, "PROVINCE_TARIFF_DB", None) or {}
        info = tariff_db.get(str(province or "").strip())
        if not isinstance(info, dict):
            info = tariff_db.get(canonical_tariff_name(province))
        if not isinstance(info, dict):
            info = {}

        report["tariff"] = {
            "province": province,
            "month": month,
            "strategy": strategy,
            "peak_price": info.get("peak", 0),
            "valley_price": info.get("valley", 0),
            "flat_price": info.get("flat", 0),
            "mode": info.get("mode", "未知"),
            "note": info.get("note", ""),
            # D-07：报告带 as_of —— 电价快照的核验/取数日期（报告里显示「电价数据截至」）
            "as_of": info.get("checked") or getattr(api, "TARIFF_DB_LAST_UPDATED", ""),
        }

        stale, hard_stale, message = (
            api.check_tariff_db_freshness()
        )

        if stale:
            report["tariff"]["stale_warning"] = message

            if hard_stale:
                report["risks"].insert(
                    0,
                    f"🔴 电价数据库已严重过期: {message[:80]}",
                )

                report["economics"] = {
                    "note": (
                        f"电价数据过期(>{getattr(api, 'TARIFF_DB_STALE_DAYS', 180)}天),"
                        "未计算经济指标"
                    )
                }

                log.warning(
                    "Ultra 电价数据库严重过期: %s",
                    message,
                )
            else:
                report["risks"].append(
                    f"⚠ 电价数据库可能过期: {message[:60]}..."
                )

            report["tariff"]["hard_stale"] = bool(hard_stale)

        return info

    @staticmethod
    def _spaces(
        report,
        arr,
        times,
        periods,
        billing,
        province,
        month,
        api,
    ):
        # 保留旧源码实际优先级：
        # 有 province 时选省份策略，否则选传入 periods。
        strategy = (
            api.tariff_to_strategy(province, month)
            if province else periods
        )

        if strategy and isinstance(strategy[0], tuple):
            segments = []

            for start, end, kind in strategy:
                if kind == "charge":
                    seg_type = api.PeriodType.CHARGE
                    label = "充电"
                elif kind == "discharge":
                    seg_type = api.PeriodType.DISCHARGE
                    label = "放电"
                else:
                    seg_type = kind
                    label = str(kind)

                segments.append({
                    "start": start,
                    "end": end,
                    "type": seg_type,
                    "label": label,
                })
        else:
            segments = strategy

        try:
            spaces = api.compute_segmented_spaces(
                arr,
                times,
                segments,
                billing,
                "A",
            )

            if isinstance(spaces, tuple):
                charge, discharge = spaces[0], spaces[1]
            else:
                charge = spaces.get("charge_daily", [0])
                discharge = spaces.get(
                    "discharge_daily", [0]
                )

            report["spaces"] = {
                "charge_kwh": round(
                    float(np.sum(charge)), 1
                ),
                "discharge_kwh": round(
                    float(np.sum(discharge)), 1
                ),
            }

        except (ValueError, TypeError, IndexError) as exc:
            log.warning("充放电空间计算失败: %s", exc)

            report["spaces"] = {
                "error": f"空间计算失败: {exc}"
            }

    @staticmethod
    def _one_cycle_hours(info):
        raw = info.get("periods", [])

        if not raw:
            return 4.0

        first = raw[0]

        # 同时支持旧 DB 的分组形式：
        # [(months, [(start, end, type), ...]), ...]
        # 和直接的时段列表。
        if (
            isinstance(first, tuple)
            and len(first) == 2
            and isinstance(first[1], (list, tuple))
        ):
            sample = first[1] or raw
        else:
            sample = raw

        valley_hours = sum(
            (end - start) if end >= start else (end + 24.0 - start)
            for start, end, kind in sample
            if kind in ("valley", "deep_valley")
        )

        return max(4.0, valley_hours)

    @classmethod
    def _recommend(
        cls,
        report,
        tariff_info,
        transformer_capacity,
        force_power_kw,
        force_capacity_kwh,
        api,
    ):
        demand = report["demand"]

        p95 = demand.get("p95_demand", 100)
        gap = demand.get("reducible", p95 * 0.3)

        power = round(
            gap * api.CAP_PEAK_VALLEY_RATIO,
            -1,
        )

        power = max(
            api.CAP_MIN_POWER_KW,
            min(power, api.CAP_MAX_POWER_KW),
        )

        limit = None

        if transformer_capacity and transformer_capacity > 0:
            pf = api.XFMR_POWER_FACTOR
            limit = transformer_capacity * pf

            if power > limit:
                power = round(limit, -1)

                report["transformer_constraint"] = {
                    "capacity_kva": transformer_capacity,
                    "max_charge_power_kw": round(limit, 1),
                    "note": (
                        "充电功率已按变压器容量"
                        f"{transformer_capacity}kVA"
                        f"x功率因数{pf}限制"
                    ),
                }

        two_cycles = api.CHARGE_MODE_TWO_CYCLES

        mode = report["tariff"].get(
            "mode", two_cycles
        )

        if two_cycles in mode:
            duration = 2.0
        elif api.CHARGE_MODE_ONE_CYCLE in mode:
            duration = cls._one_cycle_hours(tariff_info)
        else:
            duration = 2.0

        usable_capacity = round(power * duration, -1)
        dod = api.BESS_DOD_DEFAULT

        capacity = round(usable_capacity / dod, -1)

        if force_power_kw is not None and force_power_kw > 0:
            power = float(force_power_kw)

            duration = (
                force_capacity_kwh / power
                if force_capacity_kwh else 2.0
            )

            if force_capacity_kwh:
                capacity = int(force_capacity_kwh)

        reasoning = (
            f"基于{report['consumer']['type']}类型,"
            f"p95需量{p95:.0f}kW,"
            f"峰谷可削减{gap:.0f}kW"
        )

        if limit is not None and power >= limit * 0.95:
            reasoning += (
                f"(受变压器{transformer_capacity}kVA约束)"
            )

        report["recommendation"] = {
            "power_kw": int(power),
            "capacity_kwh": int(capacity),
            "duration_h": duration,
            "charge_mode": mode,
            "dod": dod,
            "reasoning": reasoning,
        }

        return power, capacity, duration, mode

    @staticmethod
    def _economics(
        report,
        info,
        capacity,
        mode,
        system_cost_per_kwh,
        api,
    ):
        peak = info.get("peak", 0)
        valley = info.get("valley", 0)
        spread = peak - valley

        if spread <= 0 or capacity <= 0:
            return

        cost = (
            system_cost_per_kwh
            if system_cost_per_kwh is not None
            else api.ECON_SYSTEM_COST_PER_KWH
        )

        dod = api.BESS_DOD_DEFAULT
        eff_c = api.BESS_EFF_CHARGE
        eff_d = api.BESS_EFF_DISCHARGE
        vat = api.ECON_VAT_RATE

        cycles = (
            2 if api.CHARGE_MODE_TWO_CYCLES in mode else 1
        )

        charge = capacity * dod / eff_c
        discharge = capacity * dod * eff_d

        daily = (
            discharge * peak - charge * valley
        ) * cycles

        annual = (
            daily
            * api._get_operating_days()
            * (1.0 - vat)
        )

        investment = capacity * cost
        payback = investment / max(annual, 1)

        roi = round(
            annual / investment * 100,
            1,
        )

        report["economics"] = {
            "system_cost_per_kwh": cost,
            "spread": round(spread, 2),
            "daily_revenue": round(daily, 0),
            "annual_revenue": round(annual, 0),
            "est_cost": round(investment, 0),
            "payback_years": round(payback, 1),
            "roi_est": roi,
            "efficiency_note": (
                f"已含充电效率{eff_c}"
                f"x放电效率{eff_d}"
                f"~=往返{round(eff_c * eff_d * 100)}%修正"
            ),
        }

    @staticmethod
    def _risks(
        report,
        province,
        mode,
        power,
        capacity,
        transformer_capacity,
        api,
    ):
        # 与 Ultra 原流程相同：这里重建 risks。
        risks = []

        quality = report["load_quality"]
        consumer = report["consumer"]
        demand = report["demand"]

        if quality["grade"] in ("D", "F"):
            risks.append(
                f"数据质量{quality['grade']}级,"
                "建议补充数据后再决策"
            )

        if province and mode == api.CHARGE_MODE_MARKET:
            risks.append(
                f"{province}已取消固定分时电价,"
                "实际收益受现货市场影响,"
                "本工具基于历史时段估算仅供参考"
            )

            if not report["tariff"].get(
                "market_prices_imported"
            ):
                risks.append(
                    f"⚠ {province}为现货市场省份,"
                    "建议导入市场化电价曲线(CSV)"
                    "以获得准确收益估算"
                )

        if consumer.get("load_factor", 0) < 0.35:
            risks.append(
                "负荷率低(<0.35),储能利用小时数可能不足,"
                "建议核实"
            )

        if demand.get("max_demand", 0) > 5000:
            risks.append(
                "最大需量超5000kW,"
                "建议考虑分步部署或高压侧接入"
            )

        if (
            transformer_capacity
            and transformer_capacity > 0
            and power
            > transformer_capacity
            * api.XFMR_POWER_FACTOR
            * 1.05
        ):
            risks.append(
                f"推荐功率({power}kW)超过变压器容量"
                f"({transformer_capacity}kVA)"
                "x功率因数的安全充电上限,"
                "建议确认变压器扩容可行性"
            )

        if capacity > 2000:
            risks.append(
                f"单站容量{capacity}kWh较大,"
                "建议评估消防验收和并网审批周期"
            )

        return risks

    @staticmethod
    def _generate_summary(report: dict) -> str:
        consumer = report.get("consumer", {})
        demand = report.get("demand", {})
        quality = report.get("load_quality", {})
        rec = report.get("recommendation", {})
        economics = report.get("economics", {})
        tariff = report.get("tariff", {})

        parts = []

        if consumer.get("type"):
            lf = consumer.get("load_factor")
            md = demand.get("max_demand")

            lf_text = (
                f"{lf * 100:.1f}%"
                if isinstance(lf, (int, float))
                else "?"
            )

            md_text = (
                f"{md:.0f}"
                if isinstance(md, (int, float))
                else "?"
            )

            parts.append(
                f"该用户为{consumer['type']}"
                f"(负荷率{lf_text}),"
                f"年最大需量{md_text}kW,"
                f"数据质量{quality.get('grade', '?')}级"
            )

        if (
            tariff.get("province")
            and tariff["province"] != "未指定"
        ):
            spread = economics.get("spread")

            spread_text = (
                f"{spread:.2f}"
                if isinstance(spread, (int, float))
                else "?"
            )

            parts.append(
                f"{tariff['province']}"
                f"{tariff.get('month', '')}月"
                f"采用{tariff.get('mode', '')}模式,"
                f"峰谷价差{spread_text}元/kWh"
            )

        if rec.get("power_kw"):
            parts.append(
                f"建议配置{rec['power_kw']}kW/"
                f"{rec['capacity_kwh']}kWh储能系统"
            )

        if economics.get("annual_revenue"):
            parts.append(
                f"预计年收益{economics['annual_revenue']:.0f}元,"
                f"回收期{economics.get('payback_years', '?')}年"
            )

        risks = report.get("risks", [])

        if risks:
            parts.append(
                f"⚠ {len(risks)}项风险:"
                f"{';'.join(risks[:2])}"
            )

        return ".".join(parts) + "." if parts else "分析完成."

    @classmethod
    def sweep_capacity(
        cls,
        load_array,
        time_labels=None,
        province=None,
        month=None,
        power_range=None,
        duration_range=None,
        system_cost_per_kwh=None,
        periods=None,
        billing=None,
        *,
        api: UltraAPI | None = None,
    ) -> dict:
        if power_range is None:
            power_range = [
                50, 100, 150, 200,
                250, 300, 400, 500,
            ]

        if duration_range is None:
            duration_range = [
                1.0, 1.5, 2.0, 2.5, 3.0, 4.0,
            ]

        n_power = len(power_range)
        n_duration = len(duration_range)

        if not n_power or not n_duration:
            return {"error": "功率范围和时长范围不能为空"}

        revenue: Any = np.zeros(
            (n_power, n_duration),
            dtype=np.float64,
        )
        payback = np.zeros_like(revenue)
        # v3.2.31fix: force_capacity_kwh 是铭牌容量，duration 是「可用时长」。
        # 原 capacity = power*duration 少放一次 DoD（50kW×2h 扫 100，自动推荐 110）。
        _dod = float((api or DEFAULT_API).BESS_DOD_DEFAULT) or 0.9

        for i, power in enumerate(power_range):
            for j, duration in enumerate(duration_range):
                usable_capacity = round(power * duration, -1)
                capacity = round(usable_capacity / _dod, -1)

                result = cls.diagnose(
                    load_array,
                    time_labels=time_labels,
                    province=province,
                    month=month,
                    periods=periods,
                    billing=billing,
                    system_cost_per_kwh=system_cost_per_kwh,
                    force_power_kw=power,
                    force_capacity_kwh=capacity,
                    api=api,
                )

                if "error" in result:
                    # 不把缺失依赖伪装成有效的零收益最优方案。
                    return {
                        "error": result["error"],
                        "power_kw": power,
                        "duration_h": duration,
                    }

                economics = result.get("economics", {})

                revenue[i, j] = economics.get(
                    "annual_revenue", 0
                )

                payback[i, j] = economics.get(
                    "payback_years", 99
                )

        best_idx = np.unravel_index(
            np.argmin(payback), payback.shape
        )

        best_power = power_range[best_idx[0]]
        best_capacity = int(round(
            round(best_power * duration_range[best_idx[1]], -1) / _dod, -1
        ))

        return {
            "power_kw": power_range,
            "duration_h": duration_range,
            "revenue_matrix": revenue,
            "payback_matrix": payback,
            "best_power": best_power,
            "best_capacity": best_capacity,
            "best_payback": float(payback[best_idx]),
            "best_revenue": float(revenue[best_idx]),
        }
