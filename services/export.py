# -*- coding: utf-8 -*-
"""导出服务：出图、中间宽表、HTML 报告。

从 UI 类里抽出来的，原来分别是：
  PreviewDialog._export_midwide
  MainWindow._generate_report
  ProcessingThread._generate_charts（出图编排）

抽的原则：**只吃参数，不吃 self**。原来依赖的 self.current_index / self.all_summaries /
self.output_dir / self.progress_bar / self._thread 全部改成显式入参。

这一步顺带是「services 是否真能脱离 UI」的实测：
如果某处发现参数拿不到、只能从 UI 里捞，那说明数据流还有断点——
在阶段 2 发现比在阶段 4 便宜得多。
"""
from __future__ import annotations

import csv
import html as html_mod
import logging
import os
import re
from datetime import datetime

import numpy as np
import pandas as pd

from core.models import GroupSummary
from plotting.curves import _plot_curves, _reserve_output_path
from plotting.naming import _sanitize_name, generate_filename, parse_title_template

log = logging.getLogger(__name__)

# 默认模板必须与主程序一致（L2855 / L2871 处的 QLineEdit 初始值）：
# 用 API 和不传模板的用户，拿到的文件名该跟界面里跑出来的一模一样。
# 只在这里定义一份，api 层从这里 import，不要各写各的。
DEFAULT_TITLE_TEMPLATE = "{table_no}_{year_month}_负荷曲线"
DEFAULT_FILENAME_TEMPLATE = "{table_no}_{year_month}_负荷曲线"

__all__ = ["export_midwide", "generate_report", "plot_group",
           "export_csv", "DEFAULT_TITLE_TEMPLATE", "DEFAULT_FILENAME_TEMPLATE"]


def export_midwide(summary: GroupSummary, data: dict, output_dir: str) -> str:
    """把某个分组的宽表导出成 xlsx，返回文件路径。

    data 来自 DataProvider.get_group_data(summary)。
    """
    os.makedirs(output_dir, exist_ok=True)
    mstr = (summary.month_str or "").replace("-", "")
    # v2.3.8fix: 资产名必须消毒。原为直接用 summary.asset_value，
    # 而资产列的值由 _normalize_asset 处理——只 strip + 空值替换，不做字符过滤。
    # 用户表里写 `A/B栋` 就会往路径里插斜杠（目录不存在 → OSError，
    # 或目录恰好存在 → 文件被写到意外子目录）。plot_group 走了 _sanitize_name，
    # 只有这条中间宽表漏了，两处不一致。
    asset = _sanitize_name(summary.asset_value or "未命名")
    filepath = os.path.join(output_dir, f"中间宽表_{asset}_{mstr}.xlsx")
    filepath, _reserve_err = _reserve_output_path(filepath)
    if _reserve_err:
        raise OSError(_reserve_err)
    df = pd.DataFrame(data["load_array"],
                      index=data["date_labels"],
                      columns=data["time_labels"])
    df.index.name = "日期"
    try:
        df.to_excel(filepath)
    except Exception:
        try:
            os.remove(filepath)
        except OSError:
            pass
        raise
    return filepath


def plot_group(summary: GroupSummary, data: dict, output_dir: str,
               title_template: str | None = None,
               filename_template: str | None = None,
               plot_options: dict | None = None,
               billing: dict | None = None,
               price_periods: list | None = None,
               multiplier: float = 1.0) -> str:
    """给一个分组画一张图，返回 PNG 路径。

    与界面上的出图走同一个 _plot_curves，只是把参数显式传进来。
    """
    os.makedirs(output_dir, exist_ok=True)
    # v2.3.39：删掉 asset / month 两个局部变量。
    # 它们赋值后没用到——下面用的是 ctx 字典里的同名键，
    # 留着会让人误以为这两行参与了后续计算。

    load = np.asarray(data["load_array"], dtype=float)
    if multiplier and multiplier != 1.0:
        load = load * float(multiplier)

    # 模板渲染必须走 plotting.naming（主程序原样实现），不要自己再写一遍：
    #   · 占位符是 year_month / table_no / asset / sheet 四 个
    #   · 逐字 replace，未知占位符原样保留（用 .format() 会 KeyError）
    #   · 文件名要过 _sanitize_name（非法字符 / Windows 保留名 / 长度截断）
    # 自己写一份的后果：资产名 "A/B栋" 会往路径里插斜杠，"CON" 在 Windows 写不进去。
    ctx = {
        "year_month": summary.month_str or "",
        "table_no": summary.asset_value or "未命名",
        "asset": summary.asset_value or "未命名",
        "sheet": summary.sheet_name or "",
    }
    title = parse_title_template(title_template or DEFAULT_TITLE_TEMPLATE, ctx)
    fname = generate_filename(filename_template or DEFAULT_FILENAME_TEMPLATE, ctx)
    outpath = os.path.join(output_dir, fname)

    # v2.3.15fix: 同资产同月、不同 sheet 会算出同一个文件名，原实现直接覆写。
    # 桌面版出图路径（_plot_single_worker）有原子占位会自动加 _1 后缀，
    # 但本函数直接调 _plot_curves，没走那道——两条路径行为不一致，而这里是会覆盖的那条。
    # 实测：同资产同月两个 sheet → 目录里只剩 1 个 png。
    outpath, _reserve_err = _reserve_output_path(outpath)
    if _reserve_err:
        raise OSError(_reserve_err)

    try:
        _plot_curves(list(data["date_labels"]), load, list(data["time_labels"]),
                     title, outpath, opts=plot_options, bill=billing, periods=price_periods)
    except Exception:
        # 失败不留下 0 字节占位 PNG
        try:
            os.remove(outpath)
        except OSError:
            pass
        raise
    return outpath


def _generation_name_index(summaries, filename_template):
    """同名文件 -> [summary, ...]（按 summaries 出现顺序）。

    同资产同月、不同 sheet 会算出同名（见 plot_group 的 _reserve_output_path 注释）；
    文件名顺延 `_1` / `_2` 后，靠 `_match_generation_summary` 取回对应那一个。
    """
    tpl = filename_template or DEFAULT_FILENAME_TEMPLATE
    index = {}
    for s in summaries or []:
        ctx = {
            "year_month": s.month_str or "",
            "table_no": s.asset_value or "未命名",
            "asset": s.asset_value or "未命名",
            "sheet": s.sheet_name or "",
        }
        index.setdefault(generate_filename(tpl, ctx), []).append(s)
    return index


def _match_generation_summary(base, index):
    group = index.get(base)
    if group:
        return group[0]
    stem, ext = os.path.splitext(base)
    match = re.match(r"^(.*)_(\d+)$", stem)
    if match:
        cand = index.get(match.group(1) + ext)
        pos = int(match.group(2))
        if cand and 0 <= pos < len(cand):
            return cand[pos]
    return None


def _produced_path_map(produced):
    """C2-5：导出端回传的权威映射 {basename(实际落盘路径): summary}。

    出图时 outpath 就是 `_reserve_output_path` 返回的实际路径（带 `_1`/`_2` 顺延），
    由 workers.run_plot_tasks 的 path_by_index 按组带回来。报告优先用它，
    不再靠 `_N` 后缀反推是哪一组。
    """
    out = {}
    for item in produced or []:
        try:
            summary, path = item
        except (TypeError, ValueError):
            continue
        if path:
            out[os.path.basename(str(path))] = summary
    return out


def generate_report(paths: list[str], failed: list, summaries: list[GroupSummary],
                    output_dir: str, filename_template: str | None = None,
                    produced=None) -> str:
    """生成批量出图的 HTML 报告，返回文件路径。

    与原 MainWindow._generate_report 的逻辑一致，只是把 self.output_dir /
    self._thread.all_summaries / self._log 换成了显式参数。

    `produced`（可选）：`[(summary, actual_path), ...]` —— 导出端按组回传的权威
    文件→组映射（C2-5）。命中的行直接用那一组；未命中的才回退到 `_N` 后缀反查。

    注意 html 变量名：本模块用 html_mod 别名，因为函数内有局部变量 html。
    原程序曾因此抛 UnboundLocalError（v2.3.7 引入，v2.3.9 修）。
    """
    os.makedirs(output_dir, exist_ok=True)
    # 原子占位：并发/连续导出不互相覆盖（旧：固定名 生成报告.html，v0.6.1 修 S-10）。
    from plotting.curves import _reserve_output_path
    report_path, _reserve_err = _reserve_output_path(
        os.path.join(output_dir, "生成报告.html"))
    if report_path is None:
        raise OSError(_reserve_err or "无法占用报告文件名")
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    success_count = len(paths)
    fail_count = len(failed)
    total = success_count + fail_count

    parts = [
        '<!DOCTYPE html>',
        '<html>',
        '<head>',
        '<meta charset="utf-8">',
        '<title>负荷曲线生成报告</title>',
        '<style>',
        "body { font-family: 'Microsoft YaHei', sans-serif; margin: 40px; }",
        'h1 { color: #333; }',
        '.success { color: green; }',
        '.failure { color: red; }',
        'table { border-collapse: collapse; width: 100%; margin-top: 20px; }',
        'th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }',
        'th { background-color: #4CAF50; color: white; }',
        'tr:nth-child(even) { background-color: #f2f2f2; }',
        '</style>',
        '</head>',
        '<body>',
        '<h1>负荷曲线批量生成报告</h1>',
        f'<p>生成时间: {now}</p>',
        f'<p>输出目录: {html_mod.escape(str(output_dir))}</p>',
        f'<p>成功 <span class="success">{success_count}</span> 张，'
        f'失败 <span class="failure">{fail_count}</span> 张，总计 {total} 张。</p>',
    ]

    if success_count > 0:
        parts.append('<h2>成功列表</h2><table><tr><th>序号</th><th>文件名</th>'
                     '<th>表号</th><th>月份</th><th>源文件</th></tr>')
        # 同名（同资产同月不同 sheet）不再只认第一个：先看导出端回传的权威映射
        # （produced，C2-5），没有记录时才按 `_N` 顺延名回查。
        name_index = _generation_name_index(summaries, filename_template)
        produced_map = _produced_path_map(produced)
        for i, p in enumerate(paths, 1):
            info = {}
            base = os.path.basename(p)
            matched = produced_map.get(base)
            if matched is None:
                matched = _match_generation_summary(base, name_index)
            if matched is not None:
                info = {"asset": matched.asset_value, "month": matched.month_str,
                        "file": os.path.basename(matched.file_path)}
            parts.append(
                f"<tr><td>{i}</td>"
                f"<td>{html_mod.escape(base)}</td>"
                f"<td>{html_mod.escape(str(info.get('asset', '?')))}</td>"
                f"<td>{html_mod.escape(str(info.get('month', '?')))}</td>"
                f"<td>{html_mod.escape(str(info.get('file', '?')))}</td></tr>"
            )
        parts.append('</table>')

    if fail_count > 0:
        parts.append('<h2>失败列表</h2><ul>')
        for f in failed:
            parts.append(f"<li class='failure'>{html_mod.escape(str(f))}</li>")
        parts.append('</ul>')

    parts.append('</body></html>')
    # P-opt：旧实现是几十次 `body += ...`（O(n²) 字符串拼接）；改列表 join。
    body = "".join(parts)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(body)
    log.info(f"生成报告已保存至: {report_path}")

    return report_path


def export_csv(rows: list[dict], output_dir: str, name: str = "导出.csv") -> str:
    """把结构化行导成 CSV（供空间表等使用）。"""
    os.makedirs(output_dir, exist_ok=True)
    from plotting.curves import _reserve_output_path
    path, _reserve_err = _reserve_output_path(os.path.join(output_dir, name))
    if path is None:
        raise OSError(_reserve_err or "无法占用 CSV 文件名")
    if not rows:
        open(path, "w", encoding="utf-8-sig", newline="").close()
        return path
    # v2.3.24：fieldnames 取**所有行**的键并集，不能只取 rows[0]。
    # csv.DictWriter 遇到 fieldnames 里没有的键会抛
    # ValueError: dict contains fields not in fieldnames。
    # 实测：第一行 {月份, 充电空间}、第二行多一个 {容量建议} → 整次导出崩。
    # 保序：按首次出现顺序，让表头顺序稳定可预期。
    # dict 按首次插入顺序保序，哈希去重避免宽表反复线性扫描表头。
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    return path
