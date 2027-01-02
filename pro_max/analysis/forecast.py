"""负荷预测：七模型竞赛、集成、冷启动、区间与建议。"""

from __future__ import annotations
from typing import Any

import csv
import datetime as dt
import io
import logging
import time
from dataclasses import dataclass, field

import numpy as np

from core.advanced_params import get_param as _adv_param

from ._shared import bind_source, source
from .loadsim import industry_templates as _industry_templates

# 冷启动（<14 天）会 source("INDUSTRY_TEMPLATES")；此前未绑定，forecast/mpc 在小样本上直接报
# 「缺少共享符号 INDUSTRY_TEMPLATES」。这里绑上 loadsim 的 25 个行业模板。
bind_source(INDUSTRY_TEMPLATES=_industry_templates())


log = logging.getLogger(__name__)


@dataclass
class ForecastConfig:
    # v3.2.31fix: 三个默认值接高级模式（FORECAST_HORIZON_HOURS / HISTORY_DAYS / FREQ_MINUTES）；
    # 未开高级模式时与原来一致（168 / 60 / 15）。
    horizon_hours: int = field(default_factory=lambda: int(_adv_param("FORECAST_HORIZON_HOURS")))
    history_days: int = field(default_factory=lambda: int(_adv_param("FORECAST_HISTORY_DAYS")))
    confidence_levels: tuple = (0.80, 0.95)
    auto_model: bool = True
    freq_minutes: int = field(default_factory=lambda: int(_adv_param("FORECAST_FREQ_MINUTES")))
    enable_decomposition: bool = True
    enable_recommendations: bool = True


@dataclass
class ForecastResult:
    point: np.ndarray | None = None
    lower_80: np.ndarray | None = None
    upper_80: np.ndarray | None = None
    lower_95: np.ndarray | None = None
    upper_95: np.ndarray | None = None
    history: np.ndarray | None = None
    model_name: str = ""
    mape: float = 0.0
    rmse: float = 0.0
    decomposition: dict | None = None
    recommendations: list | None = None
    scenarios: dict | None = None
    solve_time_s: float = 0.0
    models_used: list | None = None
    models_unavailable: dict | None = None

    def to_csv(
        self,
        path,
        freq_minutes: int = 15,
        start_date: str | None = None,
    ):
        n_pts = int(24 * 60 / freq_minutes)
        point = self.point if self.point is not None else np.empty(0, dtype=float)
        horizon_pts = len(point)
        n_days = int(np.ceil(horizon_pts / n_pts))

        base = dt.date.fromisoformat(
            start_date or dt.date.today().isoformat()
        )

        with open(
            path,
            "w",
            encoding="utf-8-sig",
            newline="",
        ) as stream:
            writer = csv.writer(stream)

            times = [
                f"{i * freq_minutes // 60:02d}:"
                f"{i * freq_minutes % 60:02d}"
                for i in range(n_pts)
            ]
            writer.writerow(["日期"] + times)

            for day in range(n_days):
                current = (
                    base + dt.timedelta(days=day)
                ).isoformat()

                values = [
                    f"{point[day * n_pts + i]:.2f}"
                    if day * n_pts + i < horizon_pts else ""
                    for i in range(n_pts)
                ]

                writer.writerow([current] + values)

        return path

    def render_chart(
        self,
        width=10,
        height=4.5,
        dpi=130,
    ) -> bytes:
        """无 GUI 后端，返回 PNG 文件内容。"""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        fig = Figure(figsize=(width, height))
        FigureCanvasAgg(fig)

        ax = fig.subplots()
        fig.patch.set_facecolor("#FAFBFC")

        n_hist = len(self.history) if self.history is not None else 0
        point = self.point if self.point is not None else np.empty(0, dtype=float)
        n_pred = len(point)

        if n_hist:
            ax.plot(
                range(n_hist),
                self.history,
                color="#5B9BD5",
                lw=0.6,
                alpha=0.6,
                label="历史",
            )

        x_pred = range(n_hist, n_hist + n_pred)

        ax.plot(
            x_pred,
            point,
            color="#E53935",
            lw=2.0,
            label=f"预测({self.model_name})",
        )

        for lower, upper, alpha, label in (
            (self.lower_80, self.upper_80, 0.15, "80%置信"),
            (self.lower_95, self.upper_95, 0.08, "95%置信"),
        ):
            if lower is not None and upper is not None:
                ax.fill_between(
                    x_pred,
                    lower,
                    upper,
                    alpha=alpha,
                    color="#E53935",
                    label=label,
                )

        if self.scenarios:
            for key, color in (
                ("optimistic", "#4CAF50"),
                ("pessimistic", "#FF9800"),
            ):
                if key in self.scenarios:
                    ax.plot(
                        x_pred,
                        self.scenarios[key],
                        color=color,
                        lw=0.6,
                        ls="--",
                        alpha=0.5,
                        label=key,
                    )

        if n_hist:
            ax.axvline(
                x=n_hist - 1,
                color="#999",
                ls=":",
                lw=1,
            )

        ax.set_ylabel("功率 (kW)", fontsize=10)
        ax.set_title(
            f"🔮 负荷预测 | {self.model_name} | "
            f"MAPE:{self.mape:.1f}% RMSE:{self.rmse:.0f}kW",
            fontsize=11,
            fontweight="bold",
        )
        ax.legend(
            fontsize=8,
            loc="upper left",
            framealpha=0.8,
            ncol=2,
        )
        ax.grid(True, alpha=0.15, ls=":")
        ax.tick_params(labelsize=8)
        fig.tight_layout(pad=2.0)

        output = io.BytesIO()
        fig.savefig(
            output,
            format="png",
            dpi=dpi,
            bbox_inches="tight",
            facecolor=fig.get_facecolor(),
        )
        fig.clear()
        return output.getvalue()


class ForecastEngine:
    def __init__(self, config: ForecastConfig | None = None):
        self.config = config or ForecastConfig()
        self._best_model: str | None = None
        self._last_data: np.ndarray | None = None
        self._metrics_history: list[dict[str, Any]] = []

    def _build_features(
        self,
        series: np.ndarray,
        n_pts: int,
    ) -> np.ndarray:
        n = len(series)
        feats = np.zeros((n, 9))

        for i in range(n):
            feats[i, 0] = series[i - 1] if i >= 1 else series[0]
            feats[i, 1] = (
                series[i - n_pts] if i >= n_pts else series[0]
            )
            feats[i, 2] = (
                series[i - n_pts * 7]
                if i >= n_pts * 7 else series[0]
            )

            window = series[max(0, i - n_pts):i + 1]

            feats[i, 3] = np.mean(window)
            feats[i, 4] = (
                np.std(window) if len(window) > 1 else 0
            )
            feats[i, 5] = np.max(window) - np.min(window)

            hour = (i % n_pts) / n_pts * 24

            feats[i, 6] = np.sin(2 * np.pi * hour / 24)
            feats[i, 7] = np.cos(2 * np.pi * hour / 24)
            feats[i, 8] = (i // n_pts) % 7 / 7.0

        return feats

    @staticmethod
    def _naive(train, horizon):
        # 保留 Ultra 原始切片，不改为新的季节持久模型。
        # 修正：train[-horizon:horizon*2] 在 len(train) >= horizon*3 时会切出空数组，
        # 改为直接取最近 horizon 个点作平铺模板。
        train = np.asarray(train, dtype=np.float64)
        template = train[-horizon:] if horizon > 0 else train[:0]

        if len(template) == 0:
            return np.zeros(horizon, dtype=np.float64), float("nan")

        pred = np.tile(
            template,
            int(np.ceil(horizon / len(template))),
        )[:horizon]

        if len(train) > horizon:
            # True naive (last-period) error: compare each actual point with
            # the value one horizon earlier.  Comparing the tiled template with
            # itself always returned 0.0 and let naive dominate the ensemble.
            lag_diff = np.abs(train[horizon:] - train[:-horizon])
            error = float(np.mean(lag_diff[-horizon:]))
        else:
            error = np.mean(np.abs(train))

        return pred, error

    @staticmethod
    def _holt_winters(train, n_pts, horizon):
        from statsmodels.tsa.holtwinters import ExponentialSmoothing

        model = ExponentialSmoothing(
            train,
            seasonal_periods=n_pts,
            trend="add",
            seasonal="add",
        )
        fitted = model.fit()

        pred = fitted.forecast(horizon)
        error = (
            np.mean(np.abs(
                fitted.fittedvalues[-horizon:] - train[-horizon:]
            ))
            if len(train) > horizon
            else fitted.sse / len(train)
        )
        return pred, error

    @staticmethod
    def _sarima(train, n_pts, horizon):
        from statsmodels.tsa.arima.model import ARIMA

        model = ARIMA(
            train[-min(len(train), n_pts * 14):],
            order=(2, 1, 2),
            seasonal_order=(1, 0, 1, n_pts),
        )
        fitted = model.fit()

        pred = fitted.forecast(horizon)
        error = (
            np.mean(np.abs(fitted.resid[-horizon:]))
            if len(fitted.resid) > horizon
            else np.mean(np.abs(fitted.resid))
        )
        return pred, error

    @staticmethod
    def _stl(train, n_pts, horizon):
        from statsmodels.tsa.seasonal import STL

        fitted = STL(train, period=n_pts, seasonal=13).fit()
        trend = fitted.trend
        valid = ~np.isnan(trend)

        if np.sum(valid) <= 10:
            return None

        x = np.arange(len(trend))
        coeffs = np.polyfit(x[valid], trend[valid], 1)

        trend_pred = np.polyval(
            coeffs,
            np.arange(len(trend), len(trend) + horizon),
        )

        seas_last = fitted.seasonal[-n_pts:]
        seas_pred = np.tile(
            seas_last,
            int(np.ceil(horizon / n_pts)),
        )[:horizon]

        pred = trend_pred + seas_pred
        error = np.mean(
            np.abs(fitted.resid[-min(horizon, len(fitted.resid)):])
        )

        return pred, error, trend_pred, seas_pred

    @staticmethod
    def _ses(train, horizon):
        from statsmodels.tsa.holtwinters import SimpleExpSmoothing

        fitted = SimpleExpSmoothing(train).fit()
        pred = fitted.forecast(horizon)

        error = (
            np.mean(np.abs(
                fitted.fittedvalues[-horizon:] - train[-horizon:]
            ))
            if len(train) > horizon
            else fitted.sse / len(train)
        )
        return pred, error

    def _xgboost(self, train, train_feat, horizon, n_pts=None):
        from xgboost import XGBRegressor

        cutoff = max(1, len(train) - horizon)

        # v3.2.31fix: feats[i] 已含 series[i]（lag1/window），预测目标是 series[i+1]；
        # 原 y=train[:cutoff] 把同一行当目标（泄漏，且与递归预测从 feats[last] 推下一点的口径不一致）。
        n_fit = max(1, min(cutoff, len(train) - 1))
        x_train = train_feat[:n_fit][-min(2000, n_fit):]
        y_train = train[1:n_fit + 1][-min(2000, n_fit):]

        model = XGBRegressor(
            n_estimators=100,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            verbosity=0,
        )

        model.fit(x_train, y_train)

        pred = np.zeros(horizon)
        # v3.2.31fix: 原 np.roll 整个 9 列特征（滞后与日历特征全错位）。
        # 每步把预测值接到序列末尾、用同一 _build_features 重建最后一行特征。
        ext = [float(v) for v in train]
        step_pts = int(n_pts) if n_pts else 96
        for index in range(horizon):
            feats = self._build_features(np.asarray(ext, dtype=np.float64), step_pts)
            value = float(model.predict(feats[-1:])[0])
            pred[index] = value
            ext.append(value)

        if cutoff > 1:
            count = min(horizon, len(x_train))
            validation = model.predict(x_train[-count:])
            error = np.mean(
                np.abs(
                    validation
                    - y_train[-min(horizon, len(y_train)):]
                )
            )
        else:
            error = np.mean(np.abs(y_train)) * 0.8

        return pred, error

    @staticmethod
    def _prophet(train, n_pts, horizon):
        import pandas as pd
        from prophet import Prophet

        n_days = len(train) // n_pts

        daily_vals = np.asarray([
            np.mean(train[i * n_pts:(i + 1) * n_pts])
            for i in range(n_days)
        ])

        frame = pd.DataFrame({
            "ds": pd.date_range(
                "2026-01-01",
                periods=n_days,
                freq="D",
            ),
            "y": daily_vals,
        })

        model = Prophet(
            daily_seasonality=True,
            weekly_seasonality=True,
            yearly_seasonality=False,
        )
        model.fit(frame)

        future_days = int(np.ceil(horizon / n_pts))
        future = model.make_future_dataframe(periods=future_days)
        forecast = model.predict(future)

        daily_pred = forecast["yhat"].values[-future_days:]
        pred = np.repeat(daily_pred, n_pts)[:horizon]

        validation = forecast["yhat"].values[n_days - 1]

        error = (
            abs(validation - daily_vals[-1])
            / max(abs(daily_vals[-1]), 1)
            * np.mean(np.abs(daily_vals))
        )

        return pred, error

    def _fit_candidates(
        self,
        train,
        train_feat,
        n_pts,
        horizon,
    ):
        models = {}
        errors = {}
        stl_parts = {}

        candidates = (
            (
                "naive",
                True,
                lambda: self._naive(train, horizon),
            ),
            (
                "holt_winters",
                len(train) >= n_pts * 3,
                lambda: self._holt_winters(train, n_pts, horizon),
            ),
            (
                "sarima",
                len(train) >= n_pts * 7,
                lambda: self._sarima(train, n_pts, horizon),
            ),
            (
                "stl",
                len(train) >= n_pts * 14,
                lambda: self._stl(train, n_pts, horizon),
            ),
            (
                "ses",
                True,
                lambda: self._ses(train, horizon),
            ),
            (
                "xgboost",
                len(train) >= n_pts * 3 and train_feat.shape[0] >= 30,
                lambda: self._xgboost(train, train_feat, horizon, n_pts),
            ),
            (
                "prophet",
                len(train) >= n_pts * 7,
                lambda: self._prophet(train, n_pts, horizon),
            ),
        )

        unavailable = {}
        for name, enabled, run in candidates:
            if not enabled:
                continue

            try:
                result = run()
                if result is None:
                    continue

                models[name] = result[0]
                errors[name] = result[1]

                if name == "stl":
                    stl_parts = {
                        "trend": result[2],
                        "seasonal": result[3],
                    }

            except Exception as exc:
                errors[name] = 1e9
                unavailable[name] = str(exc)[:200]
                log.debug("预测模型 %s 不可用: %s", name, exc)

        self._last_unavailable = unavailable
        if unavailable:
            log.warning("预测模型不可用（缺依赖或拟合失败）：%s", ", ".join(sorted(unavailable)))
        return models, errors, stl_parts

    def _select_models(self, models, errors, horizon):
        valid = {
            key: value
            for key, value in models.items()
            if key in errors and errors[key] < 1e8
        }

        if len(valid) > 1 and self.config.auto_model:
            weights = {
                name: 1.0 / max(errors[name], 0.001)
                for name in valid
            }
            total_weight = sum(weights.values())

            point = np.zeros(horizon)

            for name, pred in valid.items():
                point += weights[name] / total_weight * pred[:horizon]

            self._best_model = (
                "ensemble(" + "+".join(valid.keys()) + ")"
            )
            return point

        if valid:
            self._best_model = min(errors, key=errors.get)
            return valid.get(self._best_model, np.zeros(horizon))

        self._best_model = "none"
        return np.zeros(horizon)

    def _holiday_adjustment(self, point, date_labels=None, holidays=None):
        try:
            from chinese_calendar import is_holiday, is_workday
        except ImportError:
            is_holiday = is_workday = None

        # v3.2.31fix: 起始日从历史最后一天 +1 天推（原 date.today() 把预测日的节假日
        # 系数按今天套；跨到 2027 还会抛 NotImplementedError 全部失效）。
        # 调用方传入的 holidays 列表现在生效（优先级高于日历库）。
        today = dt.date.today()
        if date_labels:
            try:
                today = dt.date.fromisoformat(str(date_labels[-1])[:10]) + dt.timedelta(days=1)
            except Exception:
                today = dt.date.today()
        holiday_set = set()
        for item in (holidays or []):
            try:
                if hasattr(item, 'year'):
                    holiday_set.add(item)
                else:
                    holiday_set.add(dt.date.fromisoformat(str(item)[:10]))
            except Exception:
                continue
        if is_holiday is None and not holiday_set:
            return point, today

        adjustment = np.ones(len(point))

        for index in range(len(point)):
            day = today + dt.timedelta(
                hours=index * self.config.freq_minutes / 60
            )
            tomorrow = day + dt.timedelta(days=1)

            if day in holiday_set:
                adjustment[index] = 0.45
                continue
            if is_holiday is None:
                continue
            try:
                if is_holiday(day):
                    adjustment[index] = 0.45
                elif is_holiday(tomorrow) and day.weekday() < 5:
                    adjustment[index] = 1.18
                elif not is_workday(day):
                    adjustment[index] = 0.60
            except (ValueError, NotImplementedError):
                # chinese_calendar 的节假日表只到 2026 年；168h 预测跨年（2027）时会抛 NotImplementedError
                continue

        return point * adjustment, today

    def _cold_start(self, load_array, point, today):
        if load_array.shape[0] >= 14 or not load_array.size:
            return point

        daily_pattern = np.mean(load_array, axis=0)
        daily_avg = np.mean(daily_pattern)
        daily_peak = np.max(daily_pattern)

        load_factor = daily_avg / max(daily_peak, 1)
        templates = source("INDUSTRY_TEMPLATES")

        best_match = None
        best_diff = 1e9

        for industry, template in templates.items():
            diff = abs(
                load_factor - template.get("daily_load_factor", 0.5)
            )

            if diff < best_diff:
                best_diff = diff
                best_match = industry

        if best_match and best_diff < 0.2:
            template = templates[best_match]
            pattern = np.asarray(
                template.get("month_factors", [1.0] * 12)
            )

            month_idx = today.month - 1 if today is not None else 0
            factor = (
                pattern[month_idx]
                if 0 <= month_idx < 12 else 1.0
            )

            point = point * 0.6 + (daily_avg * factor) * 0.4
            self._best_model += f"+template({best_match})"

        return point

    def _decompose(
        self,
        point,
        train,
        load_array,
        date_labels,
        stl_parts,
    ):
        if not self.config.enable_decomposition:
            return {}

        horizon = len(point)
        n_days, n_pts = load_array.shape

        result = {}

        try:
            from chinese_calendar import is_workday

            holiday_effect = np.zeros(horizon)
            # horizon 是分钟级步数：旧代码拿历史「逐日」date_labels[index] 去索引，
            # 把前 60 个 15 分钟点套上前 60 个历史日期（v0.6.1 修 PM-06）。
            # 改为：从历史最后一天起 +1 天，每 max(n_pts,1) 个点进一天。
            _last_day = None
            if date_labels:
                try:
                    _last_day = dt.date.fromisoformat(str(date_labels[-1])[:10])
                except Exception:
                    _last_day = None

            for index in range(horizon):
                try:
                    if _last_day is None:
                        break
                    day = _last_day + dt.timedelta(days=1 + index // max(n_pts, 1))
                    if not is_workday(day):
                        holiday_effect[index] = -0.15 * point[index]

                except Exception:
                    continue

            result["holiday"] = holiday_effect

        except ImportError:
            pass

        if self._best_model == "stl":
            result.update(stl_parts)
        else:
            daily_avg = np.mean(train)
            daily_pattern = (
                np.mean(load_array[-min(7, n_days):], axis=0)
                if n_days > 0
                else np.ones(n_pts) * daily_avg
            )

            result["base"] = np.full(horizon, daily_avg)
            result["daily_pattern"] = np.tile(
                daily_pattern,
                int(np.ceil(horizon / n_pts)),
            )[:horizon]

        return result

    def _recommendations(self, point, n_pts):
        if not self.config.enable_recommendations:
            return []

        if not len(point):
            return []

        recs = []
        peak_pred = np.max(point)
        peak_idx = int(np.argmax(point))

        peak_hour = peak_idx * self.config.freq_minutes / 60
        peak_day = int(peak_hour // 24) + 1
        peak_h = peak_hour % 24

        recs.append(
            f"⚡ 峰值 {peak_pred:.0f}kW @ "
            f"第{peak_day}天 {peak_h:.0f}:00"
        )

        energy = (
            np.sum(np.maximum(point, 0))
            * self.config.freq_minutes / 60
        )
        recs.append(f"🔋 预测总电量 {energy:.0f}kWh")

        capacity_line = getattr(self, "_capacity_line", 0)

        if capacity_line:
            over_cap = max(0, peak_pred - capacity_line)

            if over_cap > 0:
                recs.append(
                    f"⚠️ 超容量线 {over_cap:.0f}kW, "
                    f"预计多交需量费 ¥{over_cap * 40:.0f}/月"
                )
                recs.append(
                    f"💡 建议: 在峰值前2小时将储能充至85%, "
                    f"可削峰{over_cap:.0f}kW"
                )

        if peak_idx > 0:
            valley_before = np.min(
                point[max(0, peak_idx - n_pts):peak_idx]
            )

            if peak_pred > valley_before * 1.3:
                recs.append(
                    f"💰 峰谷价差机会: 谷段充电 "
                    f"{valley_before:.0f}kW → "
                    f"峰段放电 {peak_pred:.0f}kW"
                )

        if self._metrics_history:
            latest = self._metrics_history[-1]
            if isinstance(latest, dict) and latest.get("mape", 0) > 15:
                recs.append("⚠️ 近期预测误差较大, 建议重新训练模型")

        return recs

    def fit_predict(
        self,
        load_array: np.ndarray,
        date_labels: list | None = None,
        time_labels: list | None = None,
        holidays: list | None = None,
    ) -> ForecastResult:
        started = time.time()

        n_days, n_pts = load_array.shape
        cfg = self.config

        series = load_array.flatten()
        n_hist = min(cfg.history_days * n_pts, len(series))
        train = series[-n_hist:]

        horizon = int(cfg.horizon_hours * 60 / cfg.freq_minutes)

        features = self._build_features(series, n_pts)
        train_feat = (
            features[-n_hist:] if n_hist < len(features)
            else features
        )

        # Out-of-sample validation: fit on inner train (drop last horizon),
        # predict the holdout window and measure its error.  Those errors feed
        # both the ensemble weights and the reported MAPE/RMSE/intervals; the
        # old code compared the future forecast with the training tail.
        holdout_models = None
        holdout_errors = None
        if horizon > 0 and len(train) > horizon * 2:
            inner = train[:-horizon]
            inner_feat = train_feat[:-horizon]
            h_models, _h_err, _ = self._fit_candidates(
                inner, inner_feat, n_pts, horizon
            )
            actual_hold = train[-horizon:]
            h_errors = {}
            h_valid = {}
            for name, pred in h_models.items():
                arr = np.asarray(pred, dtype=float)[:horizon]
                if arr.shape[0] == horizon and np.all(np.isfinite(arr)):
                    h_errors[name] = float(np.mean(np.abs(arr - actual_hold)))
                    h_valid[name] = arr
            if h_errors:
                holdout_models = h_valid
                holdout_errors = h_errors

        models, errors, stl_parts = self._fit_candidates(
            train,
            train_feat,
            n_pts,
            horizon,
        )

        selection_errors = errors
        if holdout_errors:
            common = {k: v for k, v in holdout_errors.items() if k in models}
            if common:
                selection_errors = common

        point = self._select_models(models, selection_errors, horizon)
        self._last_data = train

        point, today = self._holiday_adjustment(point, date_labels, holidays)
        point = self._cold_start(load_array, point, today)

        resid = np.empty(0)
        mape = rmse = 0.0
        if holdout_errors and holdout_models is not None:
            hp = np.zeros(horizon)
            if len(holdout_errors) > 1 and cfg.auto_model:
                weights = {n: 1.0 / max(e, 0.001) for n, e in holdout_errors.items()}
                total_weight = sum(weights.values())
                for name in holdout_errors:
                    hp += weights[name] / total_weight * holdout_models[name]
            else:
                best = min(holdout_errors, key=lambda n: holdout_errors[n])
                hp = holdout_models[best]
            actual_hold = train[-horizon:]
            resid = actual_hold - hp
            mape = float(np.mean(
                np.abs(resid) / np.maximum(np.abs(actual_hold), 1)
            ) * 100)
            rmse = float(np.sqrt(np.mean(resid ** 2)))

        if len(resid):
            resid_std = np.std(resid)

            lower_80 = point - 1.28 * resid_std
            upper_80 = point + 1.28 * resid_std
            lower_95 = point - 1.96 * resid_std
            upper_95 = point + 1.96 * resid_std
        else:
            lower_80 = upper_80 = lower_95 = upper_95 = point

        decomposition = self._decompose(
            point,
            train,
            load_array,
            date_labels,
            stl_parts,
        )

        if len(resid):
            scenarios = {
                "baseline": point,
                "optimistic": point * 0.92,
                "pessimistic": point * 1.12,
            }
        else:
            scenarios = {
                "baseline": point,
                "optimistic": point,
                "pessimistic": point,
            }

        recommendations = self._recommendations(point, n_pts)

        return ForecastResult(
            point=point,
            lower_80=lower_80,
            upper_80=upper_80,
            lower_95=lower_95,
            upper_95=upper_95,
            history=train[-min(n_pts * 7, len(train)):],
            model_name=self._best_model or "",
            mape=mape,
            rmse=rmse,
            decomposition=decomposition,
            recommendations=recommendations,
            scenarios=scenarios,
            solve_time_s=time.time() - started,
            models_used=sorted(models),
            models_unavailable=dict(getattr(self, "_last_unavailable", {}) or {}),
        )

    def online_update(
        self,
        actual: np.ndarray,
        predicted: np.ndarray,
    ):
        error = np.abs(actual - predicted)

        mape = np.mean(
            error / np.maximum(np.abs(actual), 1)
        ) * 100

        self._metrics_history.append({
            "mape": mape,
            "rmse": np.sqrt(np.mean(error ** 2)),
            "time": dt.datetime.now().isoformat(),
        })

        if len(self._metrics_history) > 100:
            self._metrics_history = self._metrics_history[-100:]
