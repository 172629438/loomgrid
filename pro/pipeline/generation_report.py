# -*- coding: utf-8 -*-
"""生成完成后的提示文案（v0.6.1 P-08）。

报告本身只有一份实现：`services.export.generate_report`（Runner / headless 都调它）。
这里只保留主窗收尾提示要用的 completion_text / failure_text；
原先并存的第二套生成器（render_generation_report / generate_report）从未被生产代码调用，
已删除，测试改测 services.export。
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any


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
