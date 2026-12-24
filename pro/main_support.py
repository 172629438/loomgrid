from __future__ import annotations

import copy
import importlib.util
import json
import logging
import os
import subprocess
import sys
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path
from typing import Any


log = logging.getLogger(__name__)


DEFAULT_OUTPUT_FOLDER = "负荷曲线输出"

READY_STATUS = "就绪 | 可将 Excel/CSV 文件拖入窗口"

RESTORED_STATUS = "就绪 | 配置文件已恢复默认，请检查设置"

CJK_WARNING_LOG = "警告：未找到中文字体，图表中文可能显示为方块。"

CJK_WARNING_TEXT = (
    "系统里没有找到可用的中文字体，生成的图表中文会显示成方块。\n\n"
    "解决办法（任选其一）：\n"
    "  · 安装任一中文字体（微软雅黑、思源黑体、Noto Sans SC 都可以）\n"
    "  · 或者把这个字体文件拷到程序目录，重启即可\n\n"
    "英文版或精简版 Windows 常见此问题，中文版 Windows 一般不会。"
)

CONFIG_RESTORED_TEXT = (
    "配置文件已损坏或丢失，已自动恢复为默认设置。"
    "您可能需要重新配置列映射和策略。"
)

UIPI_WARNING_LOG = (
    "注意：当前以管理员权限运行，Windows 的 UIPI 会拦掉文件拖放"
    "（这是进程完整性隔离，不是程序问题）。"
)

UIPI_WARNING_TEXT = (
    "当前以管理员权限运行，Windows 会拦截文件拖放。\n\n"
    "原因：UIPI（用户界面特权隔离）禁止低权限进程向高权限进程"
    "投递拖放数据。Qt 的拖放走 OLE DnD，没有「放行消息」这种解法。\n\n"
    "拖放是本程序的主入口，建议以普通权限重新启动。\n"
    "普通权限不影响功能。\n\n"
    "是否现在以普通权限重启？"
)

UIPI_SOURCE_TEXT = (
    "\n\n（当前是源码运行，无法自动重启——"
    "请用普通 cmd 重新启动。）"
)

RELAUNCH_FAILED_TEXT = (
    "无法自动降权重启，请手动用普通权限打开程序。\n"
    "或者继续使用「添加文件」按钮选文件。"
)


def initial_output_dir(config_manager: Any) -> str:
    value = config_manager.app_set("last_output_dir", "")

    if isinstance(value, (str, os.PathLike)):
        directory = os.fspath(value)
        if directory and os.path.isdir(directory):
            return directory

    return os.path.join(
        os.path.expanduser("~"),
        "Desktop",
        DEFAULT_OUTPUT_FOLDER,
    )


def cleanup_temp_files(
    output_dir: str | os.PathLike[str],
    *,
    logger: logging.Logger | None = None,
) -> int:
    """
    保持旧版口径：
    仅清理指定输出目录第一层、名称以 .tmp 结尾的文件。

    不递归，不删除目录。
    """
    logger = logger or log
    removed = 0

    try:
        directory = Path(output_dir)

        if not directory.is_dir():
            return 0

        for path in directory.iterdir():
            if not path.name.endswith(".tmp"):
                continue

            try:
                path.unlink()
                removed += 1
                logger.debug("已删除残留临时文件: %s", path.name)
            except OSError:
                logger.debug(
                    "删除残留临时文件失败: %s",
                    path,
                    exc_info=True,
                )

    except OSError:
        logger.debug(
            "检查输出目录残留临时文件失败: %s",
            output_dir,
            exc_info=True,
        )

    return removed


def prepare_output_dir(
    output_dir: str | os.PathLike[str],
    *,
    logger: logging.Logger | None = None,
) -> str:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    if not directory.is_dir():
        raise NotADirectoryError(str(directory))

    cleanup_temp_files(directory, logger=logger)

    return str(directory)


def _is_elevated() -> bool:
    if sys.platform != "win32":
        return False

    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        log.debug("检测管理员权限失败", exc_info=True)
        return False


def _uipi_blocks_drop() -> bool:
    return sys.platform == "win32" and _is_elevated()


def can_relaunch_as_normal() -> bool:
    return (
        sys.platform == "win32"
        and bool(getattr(sys, "frozen", False))
    )


def _relaunch_as_normal() -> bool:
    """
    仅供 Windows 打包版本使用。

    通过用户桌面 Explorer 请求启动新的普通权限实例。
    返回 True 表示请求已经成功发出，并不保证新进程完成初始化。
    """
    if not can_relaunch_as_normal():
        return False

    try:
        windows_dir = os.environ.get("SystemRoot", r"C:\Windows")
        explorer = os.path.join(windows_dir, "explorer.exe")

        subprocess.Popen(
            [explorer, sys.executable],
            shell=False,
        )

        return True

    except OSError as exc:
        log.warning("降权重启失败: %s", exc)
        return False


def cleanup_old_logs(
    app_dir: str | os.PathLike[str],
    *,
    logger: logging.Logger | None = None,
) -> int:
    """
    与旧版一致，在新时间戳日志创建前，
    把现有 log_*.txt 文件清理到最多 10 个。
    """
    logger = logger or log
    removed = 0

    try:
        directory = Path(app_dir) / "logs"

        if not directory.is_dir():
            return 0

        files = sorted(
            (
                path
                for path in directory.iterdir()
                if path.is_file()
                and path.name.startswith("log_")
                and path.name.endswith(".txt")
            ),
            key=lambda path: path.name,
        )

        while len(files) > 10:
            oldest = files.pop(0)
            oldest.unlink()
            removed += 1

            logger.debug("已删除旧日志文件: %s", oldest.name)

    except OSError as exc:
        logger.debug("日志清理异常: %s", exc)

    return removed


def install_timestamp_log(
    app_dir: str | os.PathLike[str],
    logger: logging.Logger,
    formatter: logging.Formatter,
) -> logging.FileHandler | None:
    try:
        directory = Path(app_dir) / "logs"
        directory.mkdir(parents=True, exist_ok=True)

        filename = f"log_{datetime.now():%Y%m%d_%H%M%S}.txt"
        path = directory / filename

        for handler in logger.handlers:
            if isinstance(handler, logging.FileHandler):
                if os.path.abspath(handler.baseFilename) == os.path.abspath(path):
                    return handler

        handler = logging.FileHandler(
            path,
            encoding="utf-8",
        )

        handler.setFormatter(formatter)
        logger.addHandler(handler)

        return handler

    except OSError as exc:
        logger.warning("创建时间戳日志文件失败: %s", exc)
        return None


def module_available(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def missing_modules(
    module_names: Iterable[str],
) -> list[str]:
    """
    只检查模块是否可发现，不安装依赖。

    必需模块清单由项目已有依赖管理入口提供。
    """
    return [
        name
        for name in module_names
        if not module_available(name)
    ]


def dependency_status() -> dict[str, str]:
    return {
        "scipy": (
            "已安装"
            if module_available("scipy")
            else "未安装 (部分拟合功能不可用)"
        ),
        "chardet": (
            "已安装"
            if module_available("chardet")
            else "未安装 (编码检测降级)"
        ),
        "chinese_calendar": (
            "已安装"
            if module_available("chinese_calendar")
            else "未安装 (节假日识别不可用)"
        ),
        "psutil": (
            "已安装"
            if module_available("psutil")
            else "未安装 (内存自适应不可用)"
        ),
    }


def build_about_text(
    app_name: str,
    version: str,
) -> str:
    status = dependency_status()

    return (
        f"{app_name} v{version}\n\n"
        "主要更新：\n"
        "• 策略架构重构：省份 → 策略组 → 月份，支持多季节电价\n"
        "• 放电空间逻辑修正，等效满足天数\n"
        "• 负荷模拟（基础版）\n"
        "• 专业模式资产号实时更新\n"
        "• 累积示数时间间隔校验\n"
        "• 暗色主题切换（含图表）\n"
        "• 生成报告自动输出\n"
        "• PlotOptions 数据类强化类型安全\n"
        "• 内存敏感缓存替换固定容量\n"
        "• 子进程绘图支持可中断取消\n"
        "• Windows 保留设备名防护\n"
        "• 空异常块增加日志追踪\n"
        "• 配置文件结构校验\n"
        "• MemoryLimitedCache 封装修复\n\n"
        "依赖状态：\n"
        f"• scipy: {status['scipy']}\n"
        f"• chardet: {status['chardet']}\n"
        f"• chinesecalendar: {status['chinese_calendar']}\n"
        f"• psutil: {status['psutil']}\n"
    )


def read_config_candidate(
    path: str | os.PathLike[str],
    validate_schema: Callable[[Any], bool],
) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as stream:
        candidate = json.load(stream)

    if not validate_schema(candidate):
        raise ValueError("配置文件结构无效，拒绝导入。")

    return candidate


def apply_config_candidate(
    config_manager: Any,
    candidate: dict[str, Any],
) -> None:
    """
    对应旧 MainWindow._import_config 的事务部分。

    Config 必须提供：
        _lock
        cfg
        _migrate()
        save()

    使用项目原 Config 的锁与迁移逻辑，不创建第二个 Config。
    """
    with config_manager._lock:
        replacement = copy.deepcopy(candidate)
        previous = config_manager.cfg

        config_manager.cfg = replacement

        try:
            config_manager._migrate()

            saved = config_manager.save()

            if saved is False:
                raise OSError("配置保存失败")

        except Exception:
            config_manager.cfg = previous
            raise


def export_config(
    config_manager: Any,
    path: str | os.PathLike[str],
) -> None:
    with config_manager._lock:
        snapshot = copy.deepcopy(config_manager.cfg)

    with open(path, "w", encoding="utf-8") as stream:
        json.dump(
            snapshot,
            stream,
            ensure_ascii=False,
            indent=2,
        )
