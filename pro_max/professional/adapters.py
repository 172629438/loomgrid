
from __future__ import annotations

from typing import Any

import numpy as np

from .presentation import plain
from .services import ProfessionalServices


def bind_engineer(
    services: ProfessionalServices,
    engineer: Any,
) -> None:
    def diagnose(model, payload, progress, cancel):
        full, times, dates = model.full_load()

        first = next(iter(model.work_data().values()))

        from pro_max.analysis.extensions import DEFAULT_EXT_CONFIG
        report = engineer.diagnose(
            full,
            times,
            dates,
            province=model.province,
            billing=first.billing,
            extensions_config=DEFAULT_EXT_CONFIG,
        )

        model.diagnostics = plain(report)

        summary = (
            report.get("summary", report)
            if isinstance(report, dict)
            else report
        )

        return {
            "title": "综合诊断报告",
            "text": (
                summary
                if isinstance(summary, str)
                else str(plain(summary))
            ),
        }

    def margin(model, payload, progress, cancel):
        first = next(iter(model.work_data().values()))

        result = engineer.sweep_capacity(
            first.load_array,
            time_labels=first.time_labels,
            province=model.province,
            system_cost_per_kwh=(
                model.options.system_cost_per_kwh
            ),
        )

        return {
            "title": "边际收益",
            "text": (
                f"最优功率：{result['best_power']} kW\n"
                f"最优容量：{result['best_capacity']} kWh\n"
                f"回收期：{result['best_payback']:.1f} 年\n"
                f"年收益：¥{result['best_revenue']:,.0f}"
            ),
        }

    services.actions["diagnose"] = diagnose
    services.actions["margin"] = margin


def bind_dispatch(
    services: ProfessionalServices,
    simulate_daily_dispatch: Any,
) -> None:
    def dispatch(model, payload, progress, cancel):
        first = next(iter(model.work_data().values()))

        # COMPAT：旧窗口取第一个月的数据与1月策略。
        periods = model.strategy_periods.get("1", [])

        result = simulate_daily_dispatch(
            first.load_array,
            first.time_labels,
            periods,
            model.options.config_capacity,
            model.rated_power or 100.0,
            transformer_capacity=(
                model.options.transformer_capacity or None
            ),
        )

        charge = np.asarray(result["charge_kwh"])
        discharge = np.asarray(result["discharge_kwh"])
        trajectory = np.asarray(result["soc_trajectory"])

        return {
            "title": "调度仿真",
            "text": (
                f"月均充电量：{charge.mean():.0f} kWh\n"
                f"月均放电量：{discharge.mean():.0f} kWh\n"
                f"终态SOC：{result['final_soc']:.1f}%\n"
                f"最大SOC：{trajectory.max():.1f}%\n"
                f"最小SOC：{trajectory.min():.1f}%\n"
                f"变压器限功率事件："
                f"{result.get('transformer_limit_events', 0)} 次"
            ),
            "chart": {
                "type": "line",
                "values": trajectory.reshape(-1).tolist(),
            },
        }

    services.actions["dispatch"] = dispatch


def bind_forecast(
    services: ProfessionalServices,
    forecast_config: Any,
    forecast_engine: Any,
) -> None:
    def forecast(model, payload, progress, cancel):
        full, _, dates = model.full_load()

        freq = int(1440 / full.shape[1])

        config = forecast_config(
            horizon_hours=168,
            freq_minutes=freq,
            auto_model=True,
        )

        engine = forecast_engine(config)

        result = engine.fit_predict(full, dates)

        points = np.asarray(result.point, dtype=float).reshape(-1)

        if not points.size:
            raise ValueError("预测结果为空")

        peak_index = int(np.argmax(points))
        peak_hour = peak_index * freq / 60

        energy = float(
            np.sum(np.maximum(points, 0)) * freq / 60
        )

        lines = [
            (
                f"模型：{result.model_name}"
                f" | MAPE：{result.mape:.1f}%"
                f" | RMSE：{result.rmse:.0f}kW"
            ),
            (
                f"峰值：{points[peak_index]:.0f}kW"
                f" @ 第{int(peak_hour // 24) + 1}天"
                f" {peak_hour % 24:.1f}时"
            ),
            f"谷值：{np.min(points):.0f}kW",
            f"均值：{np.mean(points):.0f}kW",
            f"预测总电量：{energy:.0f}kWh",
        ]

        recommendations = getattr(
            result,
            "recommendations",
            None,
        )

        if recommendations:
            lines.extend(["", "行动建议", *recommendations])

        scenarios = getattr(result, "scenarios", None) or {}

        for name, values in scenarios.items():
            arr = np.asarray(values, dtype=float)
            lines.append(
                f"{name}：峰值{np.max(arr):.0f}kW"
                f"，均值{np.mean(arr):.0f}kW"
            )

        return {
            "title": "智能负荷预测",
            "text": "\n".join(lines),
            "chart": {
                "type": "forecast",
                "values": points.tolist(),
                "freqMinutes": freq,
                "scenarios": plain(scenarios),
            },
        }

    services.actions["forecast"] = forecast


def bind_mpc(
    services: ProfessionalServices,
    mpc_config: Any,
    mpc_controller: Any,
) -> None:
    def mpc(model, payload, progress, cancel):
        full, times, dates = model.full_load()

        # system power (units × unit_power), not a single cabinet's power
        scale = model.system_scale()
        config = mpc_config(
            battery_capacity_kwh=model.options.config_capacity,
            battery_power_kw=scale["total_power"],
        )

        # Use the selected month's tariff periods when available instead of
        # the legacy hard-coded windows.
        try:
            from .model import month_number
            keys = sorted(model.work_data())
            if keys:
                month = month_number(keys[0])
                periods = model.strategy_periods.get(str(month))
                if periods:
                    config.tariff_periods = periods
        except Exception:
            pass

        result = mpc_controller(config).optimize(
            full, date_labels=dates, time_labels=times
        )

        lines = [
            f"总充电：{result.total_charge_kwh:.0f} kWh",
            f"总放电：{result.total_discharge_kwh:.0f} kWh",
            f"预估节省：¥{result.total_saving:,.0f}",
            f"削峰：{result.peak_reduction_kw:.0f} kW",
        ]

        trajectory = getattr(result, "soc_trajectory", None)

        if trajectory is not None and len(trajectory):
            lines.append(
                f"终态SOC：{trajectory[-1] * 100:.0f}%"
            )

        recommendations = getattr(
            result,
            "recommendations",
            None,
        )

        if recommendations:
            lines.extend(["", "建议", *recommendations])

        return {
            "title": "MPC滚动优化",
            "text": "\n".join(lines),
            "chart": {
                "type": "soc",
                "values": (
                    np.asarray(trajectory).tolist()
                    if trajectory is not None
                    else []
                ),
            },
        }

    services.actions["mpc"] = mpc


def bind_monte_carlo(
    services: ProfessionalServices,
    run_monte_carlo: Any,
) -> None:
    def monte_carlo(model, payload, progress, cancel):
        economic = services.require(
            services.economic_summary,
            "经济分析",
        )

        peak, valley = model.price_params()

        def evaluate(**overrides):
            return economic(
                model,
                peak_price=overrides.get("peak_price", peak),
                valley_price=overrides.get("valley_price", valley),
                annual_degradation=overrides.get(
                    "annual_degradation",
                    0.015,
                ),
                system_cost_per_kwh=overrides.get(
                    "system_cost_per_kwh",
                    750.0,
                ),
                demand_charge=overrides.get(
                    "demand_charge",
                    30.0,
                ),
            )

        uncertainties = {
            "peak_price": {
                "base": peak,
                "std": peak * 0.08,
                "type": "normal",
                "min": peak * 0.7,
            },
            "valley_price": {
                "base": valley,
                "std": valley * 0.1,
                "type": "normal",
                "min": valley * 0.5,
            },
            "annual_degradation": {
                "base": 0.015,
                "std": 0.005,
                "type": "normal",
                "min": 0.005,
                "max": 0.04,
            },
            "system_cost_per_kwh": {
                "base": 750.0,
                "std": 100.0,
                "type": "normal",
                "min": 600.0,
            },
            "demand_charge": {
                "base": 30.0,
                "std": 5.0,
                "type": "normal",
                "min": 15.0,
            },
        }

        result = run_monte_carlo(
            evaluate,
            uncertainties,
            n_simulations=1000,
            cancel_event=cancel,
            progress_callback=progress,
        )

        if result.get("cancelled"):
            return {
                "cancelled": True,
                "text": (
                    f"已取消，完成"
                    f"{result.get('n_simulations', 0)}次"
                ),
            }

        rows = []

        for key, title in (
            ("irr", "IRR (%)"),
            ("npv", "NPV (元)"),
            ("payback", "回收期 (年)"),
        ):
            data = result[key]

            rows.append([
                title,
                str(data["p10"]),
                str(data["p50"]),
                str(data["p90"]),
                str(data.get("mean", "--")),
            ])

        return {
            "title": "Monte Carlo风险分析",
            "text": (
                "模拟次数：1000\n"
                f"亏损概率：{result['loss_probability']}%\n"
                f"低于8%基准概率："
                f"{result['below_benchmark_probability']}%"
            ),
            "table": {
                "headers": ["指标", "P10", "P50", "P90", "均值"],
                "kinds": [
                    "key",
                    "normal",
                    "strong",
                    "normal",
                    "normal",
                ],
                "rows": rows,
            },
            "chart": {
                "type": "monteCarlo",
                # risk.run_monte_carlo returns samples under result['samples']
                "irr": plain(result.get("samples", {}).get("irr", [])),
                "payback": plain(
                    result.get("samples", {}).get("payback", [])
                ),
            },
        }

    services.actions["monteCarlo"] = monte_carlo


def bind_pv(
    services: ProfessionalServices,
    pv_output: Any,
    pv_algorithm: Any,
    cities: dict,
    default_cities: dict,
) -> None:
    algorithms = (
        pv_algorithm.KLEIN,
        pv_algorithm.HAURWITZ,
        pv_algorithm.ERBS,
        pv_algorithm.MONTHLY_AVG,
        pv_algorithm.PVLIB,
    )

    def calculate(city, month, capacity, efficiency, index):
        return pv_output(
            city,
            month,
            capacity,
            pr=efficiency,
            algorithm=algorithms[index],
        )

    services.pv_output = calculate
    services.pv_cities = tuple(sorted(cities))
    services.province_default_city = dict(default_cities)
