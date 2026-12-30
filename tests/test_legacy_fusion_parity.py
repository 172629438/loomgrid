# -*- coding: utf-8 -*-
"""旧版《负荷曲线批量生成工具 Pro 融合版》v1.1–v2.3 功能保持契约。

依据 8 个桌面旧版快照的 AST 审计（LoomGrid-旧版Pro融合版全量审计报告）：
把「旧版设计过、当前 Pro / Pro Max 必须保留」的功能点钉成静态契约，
后续任何迭代删掉入口/模型/能力，本文件会立即变红。
不依赖桌面旧版文件，可在任何环境运行。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return ROOT.joinpath(*parts).read_text(encoding="utf-8", errors="ignore")


def _corpus(*roots: str) -> str:
    chunks: list[str] = []
    for root in roots:
        base = ROOT / root
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if path.suffix in (".py", ".qml") and "__pycache__" not in str(path):
                chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(chunks)


PRO = _corpus("pro")
PROMAX = _corpus("pro_max")
SHARED = _corpus("core", "services", "plotting", "algorithms")


def _has(text: str, *tokens: str) -> None:
    missing = [token for token in tokens if token not in text]
    assert not missing, f"旧版功能契约缺失: {missing}"


def test_core_ingest_keeps_four_formats_and_safety_chain() -> None:
    ingest = _read("core", "ingest.py")
    _has(ingest, "_detect_transposed_wide", "_detect_accumulated_pattern", "_convert_accumulated_to_power",
         "_wide_row_accumulated_to_power", "_parse_long_to_standard", "_safe_read_excel",
         "_safe_excel_sheets", "_get_excel_engine", "_detect_csv_delimiter", "_detect_enc",
         "_normalize_asset", "_normalize_fullwidth_chars", "_translate_error")
    timegrid = _read("core", "timegrid.py")
    _has(timegrid, "_parse_date_flexible", "_get_day_type", "_normalize_time_column_name",
         "_normalize_fullwidth_chars")
    for corpus in (PRO, PROMAX):
        _has(corpus, "长表", "宽表", "转置宽表", "正向有功示数表")


def test_mapping_dialog_keeps_skip_auto_refresh_and_apply_all() -> None:
    for corpus in (PRO, PROMAX):
        _has(corpus, "跳过此文件", "自动识别", "相同结构", "工作表", "标题行", "编码", "分隔符")
    _has(PRO, "refreshColumns", "def undo(self)", "撤销上次映射")
    _has(PROMAX, "root.api.refresh()", "undoAuto", "撤销上次映射")


def test_preview_keeps_multiplier_billing_assets_templates_and_navigation() -> None:
    for corpus in (PRO, PROMAX):
        _has(corpus, "倍率", "计费", "一键最大需量", "导入模板", "导出模板", "中间宽表",
             "快速模式", "扫描摘要", "上一组", "下一组")
    _has(PRO, "assetDialog", "undoCheck", "searchField", "sortCombo", "zoom")
    _has(PROMAX, "selectAssets", "undoSelection", "filterTree", "sortTree")


def test_preview_display_options_keep_weekday_weekend_holiday_and_fonts() -> None:
    for corpus in (PRO, PROMAX):
        _has(corpus, "weekday_color", "weekend_color", "holiday_color", "chinesecalendar")
    _has(SHARED, "parse_title_template", "generate_default_title", "generate_filename")


def test_export_confirm_keeps_batch_edit_filter_and_return_to_preview() -> None:
    for corpus in (PRO, PROMAX):
        _has(corpus, "倍率", "计费", "返回预览")
    _has(PRO, "selectAll", "deselectAll", "invert", "仅显示自定义项", "重置自定义")
    _has(PROMAX, "全选", "全不选", "反选", "customOnly")


def test_professional_analysis_windows_and_capacity_days_roundtrip_survive() -> None:
    required_files = [
        ("pro", "qml", "ProfessionalWindow.qml"),
        ("pro", "qml", "ProfessionalModeDialog.qml"),
        ("pro", "qml", "SimulationConfigDialog.qml"),
        ("pro", "qml", "PVFeedbackDialog.qml"),
        ("pro_max", "qml", "ProfessionalWindow.qml"),
        ("pro_max", "qml", "auxiliary", "ProfessionalModeDialog.qml"),
        ("pro_max", "qml", "auxiliary", "SimulationConfigDialog.qml"),
        ("pro_max", "qml", "auxiliary", "PVFeedbackDialog.qml"),
    ]
    for parts in required_files:
        assert ROOT.joinpath(*parts).exists(), parts
    for corpus in (PRO, PROMAX):
        _has(corpus, "需量限制", "DOD", "容量线", "光伏")
        assert ("忽略负" in corpus) or ("ignore_negative" in corpus) or ("ignoreNegative" in corpus)
    _has(SHARED, "calc_capacity_for_days", "calc_days_for_capacity")
    _has(PRO, "target_days")
    _has(PROMAX, "target_days", "计算满足天数", "计算配置容量")


def test_strategy_architecture_province_group_months_and_templates_survive() -> None:
    config = _read("services", "config.py")
    _has(config, "get_province_groups", "add_group", "update_group", "delete_group",
         "get_season_map", "24h_belongs_current_month")
    for corpus in (PRO, PROMAX):
        _has(corpus, "经典模板", "夏季模板", "冲突", "跨夜")
        _has(corpus, "省份")
    _has(PRO, "selectNode", "generatorMode")
    _has(PROMAX, "selectGroupRow", "generatorMode")


def test_main_window_keeps_quick_mode_theme_config_io_report_and_cleanup() -> None:
    for corpus in (PRO, PROMAX):
        _has(corpus, "快速模式", "导入配置", "导出配置", "chinesecalendar")
    _has(PRO, "generation_report", "cleanup_temp", "resolve_worker_plan")
    _has(PROMAX, "cleanup_orphan", "resolve_worker_plan")
    assert (ROOT / "pro" / "pipeline" / "generation_report.py").exists()
    assert (ROOT / "pro_max" / "analysis" / "html_report.py").exists()
    config = _read("services", "config.py")
    _has(config, "_restore_backup", "get_template_names", "save_template", "delete_template", "recommend")


def test_shared_caches_plot_options_and_worker_guards_survive() -> None:
    _has(SHARED, "MemoryLimitedCache", "PlotOptions")
    _has(SHARED, "_draw_curves_core")
    _has(PRO, "PlotOptions")
    _has(PROMAX, "PlotOptions")


def test_memory_adaptive_worker_plan_restores_v23_commit_clamp() -> None:
    """旧版 v2.3 的 _get_commit_free_gb / _suggest_plot_workers / _clamp_workers_by_commit。

    - 提交内存余量 → 绘图并行度按 free_gb * 0.6 / 0.55 收敛，最低 1，只动绘图不动扫描；
    - 读不到余量（None）时保持原并行度；
    - 两端 Runner 都接回 resolve_worker_plan（Pro Max 补回整条内存自适应）。
    """
    from services import batch_policy

    assert batch_policy.suggest_plot_workers(8, 0.5) == 1
    assert batch_policy.suggest_plot_workers(8, 1.0) == 1
    assert batch_policy.suggest_plot_workers(8, 2.0) == 2
    assert batch_policy.suggest_plot_workers(8, 3.0) == 3
    assert batch_policy.suggest_plot_workers(8, 100.0) == 8
    assert batch_policy.suggest_plot_workers(8, None) == 8

    free_gb = batch_policy.windows_commit_free_gb()
    assert free_gb is None or (isinstance(free_gb, float) and free_gb >= 0.0)

    plan = batch_policy.resolve_worker_plan(
        plot_workers=8, scan_workers=6, maximum_size=0, huge_file_size=100,
        available_bytes=8 * 1024 ** 3, commit_free_gb=1.0)
    assert plan.plot_workers == 1
    assert plan.scan_workers == 6
    assert any("提交内存余量" in m for m in plan.messages)

    untouched = batch_policy.resolve_worker_plan(
        plot_workers=8, scan_workers=6, maximum_size=0, huge_file_size=100,
        available_bytes=8 * 1024 ** 3)
    assert untouched.plot_workers == 8
    assert untouched.scan_workers == 6

    for corpus in (PRO, PROMAX):
        _has(corpus, "commit_free_gb=windows_commit_free_gb()")
    _has(PRO, "get_scan_workers", "get_plot_processes")

    ingest = _read("core", "ingest.py")
    _has(ingest, "BrokenProcessPool", "terminated abruptly", "页面文件太小")
