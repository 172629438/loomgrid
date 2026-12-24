from __future__ import annotations

import base64
import io

import numpy as np

from . import professional_ports as ports


def _check(area, table):
    area = float(area)
    table = float(table)

    ok = abs(area - table) <= max(
        1e-6,
        abs(table) * 1e-6,
    )

    return {
        "ok": bool(ok),
        "area": area,
        "table": table,
        "text": (
            f"{'✓' if ok else '✗'} 图示 {area:.1f}"
            f" / 表格 {table:.1f} kWh"
        ),
    }


def prepare_preview(model, month: str, day: int) -> dict:
    data = model.work.get(month)

    if data is None:
        raise ValueError("选好月份后自动绘制")

    labels = list(data.get("time_labels", []))
    arr = np.asarray(data["load_array"], dtype=float)

    if (
        arr.ndim != 2
        or arr.shape[1] != len(labels)
        or arr.shape[0] == 0
    ):
        raise ValueError("该月数据形状异常，无法预览")

    day = min(max(1, int(day)), arr.shape[0])
    idx = day - 1

    item = model.spaces.get(month)

    if item is None:
        raise ValueError("该月未生成有效空间测算结果")

    load = arr[idx] * item.multiplier
    hours = ports.time_hours(labels)

    valid = np.isfinite(hours) & (hours <= 24.0)
    hours = hours[valid]
    load = load[valid]

    if not len(hours):
        raise ValueError("该月没有有效时间刻度")

    order = np.argsort(hours)
    hours, load = hours[order], load[order]

    rated = (
        model.p.rated_power
        if model.mode in ("B", "C")
        else None
    )

    charge, discharge, pv = ports.space_curves_for_day(
        load,
        hours,
        item.segments,
        mode=model.mode,
        cap=item.cap,
        rated_power=rated,
        ignore_negative=model.p.ignore_negative,
    )

    charge_area = ports.integrate_by_segments(
        charge,
        hours,
        item.segments,
        "charge",
    )

    discharge_area = ports.integrate_by_segments(
        discharge,
        hours,
        item.segments,
        "discharge",
    )

    pv_area = ports.integrate_by_segments(
        pv,
        hours,
        [{
            "start": 0.0,
            "end": 24.0,
            "type": ports.PeriodType.CHARGE,
        }],
        "charge",
    )

    charge_table = sum(
        float(np.nan_to_num(a[idx], nan=0.0))
        for a in item.charge
        if idx < len(a)
    )

    discharge_table = sum(
        float(np.nan_to_num(a[idx], nan=0.0))
        for a in item.discharge
        if idx < len(a)
    )

    return {
        "month": month,
        "day": day,
        "maxDay": int(arr.shape[0]),
        "mode": model.mode,
        "load": load,
        "hours": hours,
        "chargeCurve": charge,
        "dischargeCurve": discharge,
        "pvCurve": pv,
        "segments": item.segments,
        "cap": item.cap,
        "charge": _check(charge_area, charge_table),
        "discharge": _check(discharge_area, discharge_table),
        "pvEnergy": float(pv_area),
    }


def _fill_segments(
    ax,
    hours,
    segments,
    curve,
    base,
    color,
    label,
    side,
):
    starts = {float(s["start"]) for s in segments}
    ends = {float(s["end"]) for s in segments}

    curve = np.maximum(np.asarray(curve, dtype=float), 0.0)
    base = np.maximum(np.asarray(base, dtype=float), 0.0)

    first = True

    for segment in segments:
        a = float(segment["start"])
        b = float(segment["end"])

        ranges = (
            [(a, 24.0), (0.0, b)]
            if a > b else [(a, b)]
        )

        for start, end in ranges:
            left = int(np.searchsorted(hours, start, side="left"))
            right = int(np.searchsorted(hours, end, side="left"))

            if right <= left:
                continue

            if side == "discharge" and start in ends:
                left = min(right, left + 1)

            if right <= left:
                continue

            x = hours[left:right]
            lo = base[left:right]
            hi = curve[left:right]

            if end not in starts and end < 24.0:
                boundary = min(right, len(hours) - 1)

                x = np.concatenate((x, [end]))
                lo = np.concatenate((lo, [base[boundary]]))
                hi = np.concatenate((hi, [curve[boundary]]))

            ax.fill_between(
                x,
                lo,
                hi,
                color=color,
                alpha=0.38,
                linewidth=0,
                zorder=3,
                label=label if first else None,
            )
            first = False


def render_preview(prepared: dict) -> str:
    from matplotlib import rc_context
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    from plotting.fonts import _get_cached_font

    hours = prepared["hours"]
    load = prepared["load"]
    segments = prepared["segments"]

    with rc_context({
        "font.sans-serif": [_get_cached_font()],
        "axes.unicode_minus": False,
    }):
        fig = Figure(figsize=(9.0, 3.6), dpi=110)
        FigureCanvasAgg(fig)

        try:
            ax = fig.add_subplot(111)

            ax.plot(
                hours,
                load,
                color="#1c1c1a",
                lw=1.2,
                zorder=6,
                label="负荷",
            )

            _fill_segments(
                ax,
                hours,
                segments,
                load + prepared["chargeCurve"],
                load,
                "#2e7d32",
                "充电空间（向上）",
                "charge",
            )

            _fill_segments(
                ax,
                hours,
                segments,
                load,
                load - prepared["dischargeCurve"],
                "#c62828",
                "放电空间（向下）",
                "discharge",
            )

            ax.fill_between(
                hours,
                0,
                np.minimum(load, 0.0),
                where=load < 0,
                color="#f9a825",
                alpha=0.55,
                linewidth=0,
                zorder=4,
                label="光伏返送",
            )

            for segment in segments:
                for edge in (
                    float(segment["start"]),
                    float(segment["end"]),
                ):
                    if 0 < edge < 24:
                        ax.axvline(
                            edge,
                            color="#9a9384",
                            lw=0.6,
                            ls=":",
                            zorder=1,
                        )

            cap = prepared["cap"]

            if cap > 0 and prepared["mode"] == "A":
                ax.axhline(
                    cap,
                    color="#7a5c2e",
                    lw=0.9,
                    ls="--",
                    zorder=4,
                    label=f"容量线 {cap:.0f}",
                )

            ax.axhline(0, color="#8a8579", lw=0.7, zorder=1)
            ax.set_xlim(0, 24)
            ax.set_xticks(range(0, 25, 2))

            ax.set_xlabel("时刻", fontsize=8)
            ax.set_ylabel("功率 (kW)", fontsize=8)
            ax.tick_params(labelsize=7)
            ax.grid(True, ls=":", lw=0.4, alpha=0.4, zorder=0)

            ax.set_title(
                f"{prepared['month']} 第 {prepared['day']} 天　"
                "绿=充电空间　红=放电空间　金=光伏返送",
                fontsize=9,
            )

            ax.legend(
                fontsize=7,
                loc="upper center",
                bbox_to_anchor=(0.5, -0.14),
                ncol=4,
                frameon=False,
            )

            for side in ("top", "right"):
                ax.spines[side].set_visible(False)

            fig.tight_layout(pad=0.5)

            buf = io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight")

            return (
                "data:image/png;base64,"
                + base64.b64encode(buf.getvalue()).decode("ascii")
            )
        finally:
            fig.clear()


def preview_snapshot(model, month: str, day: int) -> dict:
    data = prepare_preview(model, month, day)
    image = render_preview(data)

    return {
        "month": data["month"],
        "day": data["day"],
        "maxDay": data["maxDay"],
        "charge": data["charge"],
        "discharge": data["discharge"],
        "pvEnergy": data["pvEnergy"],
        "source": image,
        "error": "",
    }
