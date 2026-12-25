from __future__ import annotations

import html
import logging
import os
import re
from collections.abc import Callable, Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any


log = logging.getLogger(__name__)


DEFAULT_FILENAME_TEMPLATE = "{table_no}_{year_month}_负荷曲线"


def _escape(value: Any) -> str:
    return html.escape(str(value))


def _summary_context(
    summary: Any,
) -> dict[str, Any]:
    return {
        "year_month": summary.month_str or "",
        "table_no": summary.asset_value or "未命名",
        "asset": summary.asset_value or "未命名",
        "sheet": summary.sheet_name or "",
    }


def _build_filename_index(
    summaries: Iterable[Any],
    filename_template: str,
    generate_filename: Callable[[str, dict[str, Any]], str],
) -> dict[str, tuple[Any, Any, str]]:
    """
    必须使用与实际生成相同的 generate_filename。

    不允许使用 startswith(asset)：
        资产 1 不能匹配资产 10 的图表。

    多个 summary 产生同名文件时不丢弃：按出现顺序存成列表，
    文件名带 `_N` 后缀（_reserve_output_path 挡下同名时的顺延名）时取第 N 项。
    """
    index: dict[str, list[tuple[Any, Any, str]]] = {}

    for summary in summaries:
        context = _summary_context(summary)

        expected = generate_filename(
            filename_template,
            context,
        )

        index.setdefault(expected, []).append((
            summary.asset_value,
            summary.month_str,
            os.path.basename(summary.file_path),
        ))

    return index


def _produced_rows(produced: Iterable[Any] | None) -> dict[str, tuple[Any, Any, str]]:
    """C2-5：导出端按组回传的权威映射 {basename(实际路径): (表号, 月份, 源文件)}。

    命中的行直接用它；未命中才回退到 `_build_filename_index` + `_N` 后缀反查。
    """
    out: dict[str, tuple[Any, Any, str]] = {}

    for item in produced or []:
        try:
            summary, path = item
        except (TypeError, ValueError):
            continue

        if not path:
            continue

        out[os.path.basename(str(path))] = (
            getattr(summary, "asset_value", None) or "?",
            getattr(summary, "month_str", None) or "?",
            os.path.basename(getattr(summary, "file_path", "") or ""),
        )

    return out


def render_generation_report(
    *,
    output_dir: str,
    paths: Sequence[str],
    failed: Sequence[Any],
    summaries: Sequence[Any],
    filename_template: str,
    generate_filename: Callable[[str, dict[str, Any]], str],
    generated_at: datetime | None = None,
    produced: Iterable[Any] | None = None,
) -> str:
    now = generated_at or datetime.now()

    timestamp = now.strftime("%Y-%m-%d %H:%M:%S")

    success_count = len(paths)
    fail_count = len(failed)
    total = success_count + fail_count

    template = filename_template or DEFAULT_FILENAME_TEMPLATE

    parts: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN">',
        "<head>",
        '<meta charset="utf-8">',
        "<title>负荷曲线生成报告</title>",
        "<style>",
        "body { font-family: 'Microsoft YaHei', sans-serif; margin: 40px; }",
        "h1 { color: #333; }",
        ".success { color: green; }",
        ".failure { color: red; }",
        "table { border-collapse: collapse; width: 100%; margin-top: 20px; }",
        "th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }",
        "th { background-color: #4CAF50; color: white; }",
        "tr:nth-child(even) { background-color: #f2f2f2; }",
        "</style>",
        "</head>",
        "<body>",
        "<h1>负荷曲线批量生成报告</h1>",
        f"<p>生成时间: {_escape(timestamp)}</p>",
        f"<p>输出目录: {_escape(output_dir)}</p>",
        (
            f'成功 <span class="success">{success_count}</span> 张，'
            f'失败 <span class="failure">{fail_count}</span> 张，'
            f"总计 {total} 张。"
        ),
    ]

    if success_count > 0:
        filename_index = _build_filename_index(
            summaries,
            template,
            generate_filename,
        )
        produced_rows = _produced_rows(produced)

        parts.extend(
            [
                "<h2>成功列表</h2>",
                "<table>",
                "<tr>"
                "<th>序号</th>"
                "<th>文件名</th>"
                "<th>表号</th>"
                "<th>月份</th>"
                "<th>源文件</th>"
                "</tr>",
            ]
        )

        for number, path in enumerate(paths, start=1):
            basename = os.path.basename(path)

            if basename in produced_rows:
                # C2-5：导出端回传的权威映射优先（不靠后缀猜）
                asset, month, source = produced_rows[basename]
            else:
                candidates = filename_index.get(basename, [])
                if not candidates:
                    # 同名顺延名：xxx_1.png / xxx_2.png → 取同名列表的第 N 项
                    stem, ext = os.path.splitext(basename)
                    match = re.match(r"^(.*)_(\d+)$", stem)
                    if match:
                        group = filename_index.get(match.group(1) + ext, [])
                        pos = int(match.group(2))
                        if 0 <= pos < len(group):
                            candidates = [group[pos]]

                if candidates:
                    asset, month, source = candidates[0]
                else:
                    asset, month, source = ("?", "?", "?")

            parts.append(
                "<tr>"
                f"<td>{number}</td>"
                f"<td>{_escape(basename)}</td>"
                f"<td>{_escape(asset)}</td>"
                f"<td>{_escape(month)}</td>"
                f"<td>{_escape(source)}</td>"
                "</tr>"
            )

        parts.append("</table>")

    if fail_count > 0:
        parts.extend(
            [
                "<h2>失败列表</h2>",
                "<ul>",
            ]
        )

        for failure in failed:
            parts.append(
                f'<li class="failure">{_escape(failure)}</li>'
            )

        parts.append("</ul>")

    parts.extend(
        [
            "</body>",
            "</html>",
        ]
    )

    return "\n".join(parts)


def generate_report(
    *,
    output_dir: str,
    paths: Sequence[str],
    failed: Sequence[Any],
    summaries: Sequence[Any],
    filename_template: str,
    generate_filename: Callable[[str, dict[str, Any]], str],
    emit_log: Callable[[str], None] | None = None,
    produced: Iterable[Any] | None = None,
) -> str | None:
    report_path = Path(output_dir) / "生成报告.html"

    def write_log(message: str) -> None:
        if emit_log is None:
            log.info(message)
            return

        try:
            emit_log(message)
        except Exception:
            log.exception("发送报告日志失败")

    try:
        document = render_generation_report(
            output_dir=output_dir,
            paths=paths,
            failed=failed,
            summaries=summaries,
            filename_template=filename_template,
            generate_filename=generate_filename,
            produced=produced,
        )

        with report_path.open(
            "w",
            encoding="utf-8",
        ) as stream:
            stream.write(document)

    except Exception as exc:
        log.exception("生成报告失败")

        write_log(
            f"生成报告失败: {exc}"
        )

        return None

    write_log(
        f"生成报告已保存至: {report_path}"
    )

    return str(report_path)


def completion_text(
    output_dir: str,
    success_count: int,
    report_path: str | None,
) -> str:
    if report_path:
        tail = f"\n报告: {report_path}"
    else:
        tail = "\n（报告生成失败，图表不受影响）"

    return (
        f"图表已成功生成至:\n{output_dir}\n"
        f"共 {success_count} 张{tail}"
    )


def failure_text(
    failed: Sequence[Any],
) -> str:
    lines = "\n".join(
        f"- {item}"
        for item in failed
    )

    return f"以下图表生成失败:\n{lines}"
