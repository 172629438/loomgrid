"""从旧版 Python 源码提取 HELP_TEXTS。

示例：
python tools/extract_legacy_help.py legacy/fusion.py
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
import tokenize
from pathlib import Path


def extract_help_texts(source):
    with tokenize.open(source) as f:
        tree = ast.parse(
            f.read(),
            filename=str(source),
        )

    candidates = []

    for node in tree.body:
        value = None

        if isinstance(node, ast.Assign):
            if any(
                isinstance(target, ast.Name)
                and target.id == "HELP_TEXTS"
                for target in node.targets
            ):
                value = node.value

        elif isinstance(node, ast.AnnAssign):
            if (
                isinstance(node.target, ast.Name)
                and node.target.id == "HELP_TEXTS"
            ):
                value = node.value

        if value is not None:
            candidates.append(value)

    if not candidates:
        raise ValueError(
            "源码中未找到 HELP_TEXTS 字典定义。"
            "若它来自其他模块，请传入实际定义它的 Python 文件。"
        )

    if len(candidates) != 1:
        raise ValueError(
            "源码中存在多个 HELP_TEXTS 赋值，"
            "需要先确认旧版实际使用的定义。"
        )

    try:
        data = ast.literal_eval(candidates[0])
    except (ValueError, TypeError) as exc:
        raise ValueError(
            "HELP_TEXTS 不是静态字面量字典，"
            "不能在不执行旧代码的情况下直接提取。"
        ) from exc

    if not isinstance(data, dict):
        raise ValueError("HELP_TEXTS 不是字典。")

    if not data:
        raise ValueError("HELP_TEXTS 为空，拒绝覆盖旧资源。")

    for key, spec in data.items():
        if not isinstance(key, str):
            raise ValueError(
                f"帮助键不是字符串：{key!r}"
            )

        if not isinstance(spec, dict):
            raise ValueError(
                f"帮助项 {key!r} 不是字典。"
            )

        for field in ("title", "brief", "detail"):
            if field in spec and not isinstance(
                spec[field],
                str,
            ):
                raise ValueError(
                    f"{key}.{field} 不是字符串。"
                )

    return data


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "source",
        type=Path,
        help="实际定义 HELP_TEXTS 的旧版 Python 文件",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=(
            Path(__file__).resolve().parents[1]
            / "pro"
            / "resources"
            / "help_texts.json"
        ),
    )

    args = parser.parse_args()

    data = extract_help_texts(args.source)

    output = args.output

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    encoded = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
    )

    # 往返校验，确保文案未被修改。
    if json.loads(encoded) != data:
        raise ValueError("帮助资源 JSON 往返校验失败。")

    temp = output.with_suffix(".json.tmp")

    temp.write_text(
        encoded + "\n",
        encoding="utf-8",
    )

    temp.replace(output)

    print(f"已提取 {len(data)} 条帮助文案")
    print(f"输出：{output}")

    for key in data:
        print(f"  {key}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, SyntaxError) as exc:
        print(
            f"提取失败：{exc}",
            file=sys.stderr,
        )
        raise SystemExit(1)
