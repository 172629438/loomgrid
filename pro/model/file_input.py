"""文件输入纯逻辑。无 Qt 依赖。"""

from __future__ import annotations

import os
from itertools import islice


SUPPORTED_EXTS = (
    ".csv",
    ".xlsx",
    ".xls",
    ".xlsm",
    ".xlsb",
)

_SUPPORTED_EXTS_SET = frozenset(SUPPORTED_EXTS)

# 拖入探测与实际收集共用的递归边界。
MAX_DEPTH = 6
MAX_FILES = 5000


def is_supported_file(path):
    if not path:
        return False

    return os.path.splitext(
        os.fspath(path)
    )[1].lower() in _SUPPORTED_EXTS_SET


def path_key(path):
    return os.path.normcase(
        os.path.abspath(
            os.path.normpath(os.fspath(path))
        )
    )


def has_supported(
    paths,
    max_probe=64,
    max_depth=MAX_DEPTH,
    max_files=MAX_FILES,
):
    """拖入时判断是否存在可收集的文件。

    目录递归深度与文件数上限必须与 walk_dir / collect_paths 完全一致，
    否则“只含子目录的文件夹”会被 canDrop 拒绝、实际却收得到文件。
    max_probe 只限制一次传入的顶层路径条数。
    """

    for path in islice(paths or (), max_probe):
        if not path:
            continue

        try:
            if os.path.isfile(path):
                if is_supported_file(path):
                    return True

            elif os.path.isdir(path):
                found, _limited = walk_dir(
                    path,
                    max_depth=max_depth,
                    max_files=max_files,
                )

                if found:
                    return True

        except OSError:
            continue

    return False


def walk_dir(root, max_depth=MAX_DEPTH, max_files=MAX_FILES):
    """返回 (支持文件列表, 是否触及数量上限)。"""

    if max_files <= 0:
        return [], True

    root = os.path.abspath(os.fspath(root))
    got = []

    for dirpath, dirnames, filenames in os.walk(
        root,
        followlinks=False,
    ):
        rel = os.path.relpath(dirpath, root)

        depth = (
            0 if rel == "."
            else len(rel.split(os.sep))
        )

        if depth >= max_depth:
            dirnames[:] = []

        for filename in filenames:
            if is_supported_file(filename):
                got.append(os.path.join(dirpath, filename))

                if len(got) >= max_files:
                    return got, True

    return got, False


def collect_paths(paths, max_depth=6, max_files=5000):
    """实际 drop 阶段调用。"""

    files = []
    skipped = 0
    limited = 0

    for path in paths or ():
        if not path:
            skipped += 1
            continue

        try:
            if os.path.isfile(path):
                if is_supported_file(path):
                    files.append(os.path.abspath(path))
                else:
                    skipped += 1

            elif os.path.isdir(path):
                found, hit_limit = walk_dir(
                    path,
                    max_depth=max_depth,
                    max_files=max_files,
                )

                files.extend(found)

                if hit_limit:
                    limited += 1
                    skipped += 1

            else:
                skipped += 1

        except OSError:
            skipped += 1

    return {
        "files": files,
        "skipped": skipped,
        "limited": limited,
    }


def format_size(size):
    if size is None or size < 0:
        return "未知"

    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"

    return f"{size / (1024 * 1024):.1f} MB"


def file_row(path):
    try:
        size = os.path.getsize(path)
    except OSError:
        size = -1

    return {
        "path": path,
        "name": os.path.basename(path),
        "directory": os.path.dirname(path),
        "size": size,
        "size_text": format_size(size),
        "extension": os.path.splitext(path)[1].lower(),
    }


def file_stats(rows):
    known = sum(
        row["size"]
        for row in rows
        if row["size"] >= 0
    )

    unknown = sum(
        row["size"] < 0 for row in rows
    )

    return {
        "count": len(rows),
        "bytes": known,
        "size_text": format_size(known),
        "unknown": unknown,
    }
