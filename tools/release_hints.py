# -*- coding: utf-8 -*-
"""Release 正文的两段固定指引。

## 为什么要这个文件

GitHub 每个 Release 页面最下方都会自动附 `Source code (zip)` / `(tar.gz)`。
那不是我们上传的，是仓库源码。用户误点后在 zip 里看到一堆 `.py`，
会以为包做错了——这件事真实发生过一次。

所以正文必须有两段说明，位置不同、解决的问题也不同：

    顶部  download_hint()   —— 下载哪个文件（exe 包 vs 自动生成的源码包）
    末尾  version_guide()   —— 该用哪个版本（现役 vs 历史）

## 用法

发版时拼装正文：

    from release_hints import compose
    body = compose(
        core_markdown,
        tag="ultra-v3.2.3",
        zip_name="LoomGrid-Ultra-v3.2.3-win64.zip",
        zip_mb=273,
        prod_fusion="fusion-v2.3.1",
        prod_ultra="ultra-v3.2.3",
    )
    # 再写进文件，gh release create --notes-file

给已有 Release 补：

    python tools/release_hints.py --tag ultra-v3.2.2 --fix-existing

幂等：正文里已有 `<!-- dl-hint -->` / `<!-- ver-guide -->` 标记就跳过。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

GH = r"C:\Users\LENOVO\.hanako\tools\gh\bin\gh.exe"
REPO = "172629438/loomgrid"

MARK_DL = "<!-- dl-hint -->"
MARK_VER = "<!-- ver-guide -->"

# 当前生产版本：改版时只改这里
# 2026-12-23：Ultra 推至 v3.2.10（解冻：同步几何口径 + 12-15 审查修复落 Release）
PROD_FUSION = "fusion-v2.3.40"
PROD_ULTRA = "ultra-v3.2.10"


def download_hint(zip_name: str, zip_mb: float,
                  folder: str | None = None, exe: str | None = None) -> str:
    """顶部：告诉用户点哪个文件。

    v2.3.8fix: 原来直接把 zip 名去掉 `.zip` 当目录名与 exe 名。
    而 pack_release.py 的产物目录用的是 tag（不带 -win64）：
        zip   LoomGrid-Fusion-v2.3.11-win64.zip
        目录  LoomGrid-Fusion-v2.3.11\\
        exe   LoomGrid-Fusion-v2.3.11.exe
    于是说明写「进入 …-win64\\，双击 …-win64.exe」——用户解压后找不到。
    这里改成把 -win64 后缀去掉再推目录名。

    2026-12-26：Pro / Pro Max 的 zip 里面是固定目录名（LoomGrid-Pro\\）与固定 exe 名
    （LoomGrid-Pro.exe，不带版本）→ folder / exe 可显式指定，不传就按老规则推。
    """
    stem = zip_name[:-4] if zip_name.lower().endswith(".zip") else zip_name
    default_folder = stem[:-6] if stem.endswith("-win64") else stem
    folder = folder or default_folder
    exe = exe or folder
    return (
        f"{MARK_DL}\n"
        f"> **下载这个文件：`{zip_name}`**（{zip_mb:.0f} MB）\n"
        f">\n"
        f"> 解压后进入 `{folder}\\` 目录，双击 `{exe}.exe` 即可运行，"
        f"不需要装 Python 或任何运行库。\n"
        f">\n"
        f"> 页面最下方 GitHub 自动附带的 **`Source code (zip)` / `Source code (tar.gz)`** "
        f"是**源代码**，不是程序——那是给开发者读代码用的，下载后双击不了任何东西。\n"
        f">\n"
        f"> 解压后的目录里会看到 `_internal\\`，那是运行时依赖，**不要移动或删除**；"
        f"其中若有个别 `.py` 文件（来自第三方库 `qt_material` 的资源配置），"
        f"属于正常，不影响使用。\n\n"
        f"---\n\n"
    )


def version_guide(tag: str, prod_fusion: str = PROD_FUSION,
                  prod_ultra: str = PROD_ULTRA) -> str:
    """末尾：告诉用户该用哪个版本。"""
    is_current = tag in (prod_fusion, prod_ultra)
    fv = prod_fusion.replace("fusion-", "")
    uv = prod_ultra.replace("ultra-", "")

    if is_current:
        line = "**你正在看的这一版就是当前生产版本，可以直接用。**\n\n"
    else:
        line = ("**这是历史版本，不建议用于正式方案。** "
                "本版留着是为了复现当时的行为、做版本对比——"
                "它和最新版之间已经积累了一批修复。\n\n")

    f_mark = "（本页）" if tag == prod_fusion else ""
    u_mark = "（本页）" if tag == prod_ultra else ""

    table = (
        "| 你要什么 | 用哪个 | 说明 |\n"
        "|---|---|---|\n"
        f"| 正式做方案，稳定优先 | **Fusion {fv}**{f_mark} | "
        "轻量、批处理快，9.5k 行，跑一整个文件夹不卡 |\n"
        f"| MILP 容量规划 / Pareto / 13 步诊断 | **Ultra {uv}**{u_mark} | "
        "功能最全，36.5k 行，LP + MILP + 仿真 + 贪心四引擎 |\n"
        "| 复现历史行为、版本对比 | 本页所属版本 | 历史快照，不建议用于正式方案 |\n"
    )

    tail = (
        "\n不确定就看 **[在线介绍](https://172629438.github.io/loomgrid/)**——"
        "里面那条负荷曲线可以用鼠标查任意时刻的数据，"
        "还有三个引擎的收益对照器可以自己调参数。\n\n"
        "全部版本：[Releases](https://github.com/172629438/loomgrid/releases)　"
        "·　源码：[main](https://github.com/172629438/loomgrid)\n"
    )

    return f"{MARK_VER}\n---\n\n## 该下载哪个版本\n\n{line}{table}{tail}"


def compose(core: str, tag: str, zip_name: str, zip_mb: float,
            prod_fusion: str = PROD_FUSION, prod_ultra: str = PROD_ULTRA,
            folder: str | None = None, exe: str | None = None) -> str:
    """拼出完整正文：下载指引 → 正文 → 版本指引。"""
    return (download_hint(zip_name, zip_mb, folder=folder, exe=exe).rstrip() + "\n\n"
            + core.strip() + "\n\n"
            + version_guide(tag, prod_fusion, prod_ultra))


# ── Pro / Pro Max（v0.4 Beta 起）────────────────────────────────────
# 前三版（v0.1–v0.3 Beta）的 Release 正文是手写的版本指引；从 v0.4 Beta 起走这里，
# 保持「开头下载指引 + 末尾版本指引」两段与主旧线一致（小老板 2026-10-29 定的铁律）。
PROD_PRO = "pro-v0.8-beta"
PROD_PROMAX = "pro-max-v0.8-beta"
PREV_PRO = "pro-v0.7-beta"
PREV_PROMAX = "pro-max-v0.7-beta"


def version_guide_pro(tag: str, prod_pro: str = PROD_PRO,
                      prod_promax: str = PROD_PROMAX) -> str:
    """Pro / Pro Max 线的末尾版本指引（与 v0.3 正文同结构）。"""
    is_current = tag in (prod_pro, prod_promax)
    line = ("**你正在看的这一版就是当前生产版本，可以直接用。**\n\n"
            if is_current else
            "**这是历史版本，不建议用于正式方案。**\n\n")
    pv = prod_pro.replace("pro-", "").replace("-beta", " Beta")
    mv = prod_promax.replace("pro-max-", "").replace("-beta", " Beta")
    p_mark = "（本页）" if tag == prod_pro else ""
    m_mark = "（本页）" if tag == prod_promax else ""
    table = (
        "| 你要什么 | 用哪个 |\n"
        "|---|---|\n"
        f"| 新界面（QML）、与 Fusion 同功能 | **Pro {pv}**{p_mark} |\n"
        f"| 全功能线（MILP / Pareto / 13 步诊断）的新界面版 | [Pro Max {mv}](https://github.com/172629438/loomgrid/releases/tag/{prod_promax}){m_mark} |\n"
        "| 求稳、用旧界面 | [Fusion v2.3.40](https://github.com/172629438/loomgrid/releases/tag/fusion-v2.3.40) · "
        "[Ultra v3.2.10](https://github.com/172629438/loomgrid/releases/tag/ultra-v3.2.10) |\n"
        f"| 上一个 Beta | [Pro {PREV_PRO.replace('pro-', '').replace('-beta', ' Beta')}](https://github.com/172629438/loomgrid/releases/tag/{PREV_PRO}) · "
        f"[Pro Max {PREV_PROMAX.replace('pro-max-', '').replace('-beta', ' Beta')}](https://github.com/172629438/loomgrid/releases/tag/{PREV_PROMAX}) |\n"
        "| 读源码 | [main](https://github.com/172629438/loomgrid)（页面底部 Source code zip 是源码，不是程序） |\n"
    )
    return f"{MARK_VER}\n---\n\n## 该用哪个版本\n\n{line}{table}"


def compose_pro(core: str, tag: str, zip_name: str, zip_mb: float,
                folder: str | None = None, exe: str | None = None) -> str:
    """Pro / Pro Max 版拼装：下载指引 → 正文 → Pro 版本指引。"""
    return (download_hint(zip_name, zip_mb, folder=folder, exe=exe).rstrip() + "\n\n"
            + core.strip() + "\n\n"
            + version_guide_pro(tag))



# ── 给已有 Release 补（命令行） ──────────────────────────────────────

def _gh(*args):
    r = subprocess.run([GH] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:300])
    return r.stdout


def _guide_for(tag: str) -> str:
    """按 tag 选版本指引：Pro / Pro Max 走 version_guide_pro，Fusion / Ultra 走老表。"""
    if tag.startswith("pro-") or tag.startswith("pro-max-"):
        return version_guide_pro(tag)
    return version_guide(tag)


def _is_current(tag: str) -> bool:
    return tag in (PROD_FUSION, PROD_ULTRA, PROD_PRO, PROD_PROMAX)


def _patch(rel_id, body):
    r = subprocess.run(
        [GH, "api", "-X", "PATCH", f"repos/{REPO}/releases/{rel_id}", "--input", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        input=json.dumps({"body": body}))
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:300])


def fix_existing(only_tag: str | None = None, force: bool = False):
    """给已有 Release 补齐两段指引。

    force=False（默认）：幂等补录。已有 <!-- ver-guide --> 就跳过。
        适合「第一次给旧版补说明」。

    force=True：强制刷新版本指引。
        适合「新发版后把全部旧版的推荐指向改到新版本」。
        默认的幂等模式永远做不到这件事——它看到已有段就跳过，
        于是旧 Release 会一直挂着「你正在看的这一版就是当前生产版本」。
        2026-11-03 发 Ultra v3.2.9 时就撞到这一点，只能另写脚本手工刷。

    force 只动 ver-guide，不动 dl-hint——下载指引是各版本自己的 zip 名，
    不应该被串改。
    """
    rels = json.loads(_gh("api", f"repos/{REPO}/releases?per_page=100").lstrip("\ufeff"))
    for r in sorted(rels, key=lambda x: x["tag_name"]):
        tag = r["tag_name"]
        if only_tag and tag != only_tag:
            continue
        zips = [a for a in r.get("assets", []) if a["name"].lower().endswith(".zip")]
        if not zips:
            print(f"  {tag:<22} 无 zip，跳过")
            continue
        a = zips[0]
        body = r.get("body") or ""

        if force:
            idx = body.find(MARK_VER)
            core = body[:idx].rstrip() if idx >= 0 else body.rstrip()
            new_body = core + "\n\n" + _guide_for(tag)
            if not core:
                # 没有正文只剩指引没意义，垫上 dl-hint
                new_body = download_hint(a["name"], a["size"] / 1024 / 1024) + new_body
            if new_body.strip() == body.strip():
                print(f"  {tag:<22} 指引已是最新")
                continue
            _patch(r["id"], new_body)
            kind = "现役" if _is_current(tag) else "历史"
            print(f"  {tag:<22} 强制刷新  [{kind}]")
            continue

        changed = False
        if MARK_DL not in body:
            body = download_hint(a["name"], a["size"] / 1024 / 1024) + body.lstrip()
            changed = True
        if MARK_VER not in body:
            body = body.rstrip() + "\n\n" + _guide_for(tag)
            changed = True

        if not changed:
            print(f"  {tag:<22} 已有两段，跳过")
            continue
        _patch(r["id"], body)
        kind = "现役" if _is_current(tag) else "历史"
        print(f"  {tag:<22} OK  [{kind}]  {a['name']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", help="只处理指定的 tag")
    ap.add_argument("--fix-existing", action="store_true",
                    help="给已有 Release 补齐两段指引（幂等）")
    ap.add_argument("--force", action="store_true",
                    help="配合 --fix-existing：强制刷新版本指引（发新版后必跑）")
    args = ap.parse_args()

    if args.fix_existing:
        fix_existing(args.tag, force=args.force)
    else:
        # 无参数时打印一段样例，方便复制
        print(compose("（正文内容写这里）", "ultra-v3.2.2",
                      "LoomGrid-Ultra-v3.2.2-win64.zip", 272.8))
