# -*- coding: utf-8 -*-
"""发版脚本：参数化（fusion / pro / pro_max），取代之前每次重写的 release_23xx.py。

用法：
    python tools/publish_release.py --version 2.3.40 --title "..." --notes-file body.md
    python tools/publish_release.py --product pro --version 0.8-beta --notes-file body.md
    python tools/publish_release.py --product pro_max --version 0.7-beta

它做的事：
  ① 校验 zip 存在、算 SHA-256、打印体积
  ② 校验本地 HEAD == origin/main（不许用未推送的代码发版）
  ③ 用 release_hints 拼正文（下载提示 + 版本指引；按 product 选 Fusion 或 Pro/Pro Max 指引）
  ④ 建 draft → 传 zip → 转正 → 标 latest
  ⑤ 回读核验：isDraft / 资产 digest 与本地一致 / 正文含 SHA；gh release view 失败返回非 0

正文里的 `{sha256}` `{zip_size}` `{version}` `{tag}` 会被替换。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GH = os.path.normpath(os.path.join(os.path.dirname(REPO), "..", "tools", "gh", "bin", "gh.exe"))

PRODUCTS = {
    'fusion': {
        'tag_prefix': 'fusion-v',
        'title_prefix': 'Fusion',
        'zip_rel': 'dist/LoomGrid-Fusion-v{version}-win64.zip',
        'folder': 'LoomGrid-Fusion-v{version}',
        'exe': 'LoomGrid-Fusion-v{version}',
        'guide': 'legacy',
    },
    'pro': {
        'tag_prefix': 'pro-v',
        'title_prefix': 'Pro',
        'zip_rel': 'build_release/ui_exe/pro/dist/LoomGrid-Pro-v{version}-win64.zip',
        'folder': 'LoomGrid-Pro',
        'exe': 'LoomGrid-Pro',
        'guide': 'pro',
    },
    'pro_max': {
        'tag_prefix': 'pro-max-v',
        'title_prefix': 'Pro Max',
        'zip_rel': 'build_release/ui_exe/pro_max/dist/LoomGrid-ProMax-v{version}-win64.zip',
        'folder': 'LoomGrid-ProMax',
        'exe': 'LoomGrid-ProMax',
        'guide': 'pro',
    },
}


def run(args, cwd=None):
    return subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=cwd or REPO)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gh_bin() -> str:
    if os.path.exists(GH):
        return GH
    # 退化：PATH 里找
    return "gh"


def product_spec(product: str, version: str) -> dict:
    """按 product 计算 tag / 默认 zip / 标题 / 正文指引；供 main 与单测共用。"""
    if product not in PRODUCTS:
        raise ValueError(f"unknown product: {product}")
    p = PRODUCTS[product]
    return {
        'tag': p['tag_prefix'] + version,
        'title_prefix': p['title_prefix'],
        'zip_path': os.path.join(REPO, p['zip_rel'].format(version=version)),
        'folder': p['folder'].format(version=version),
        'exe': p['exe'].format(version=version),
        'guide': p['guide'],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="发 LoomGrid Release（fusion / pro / pro_max）")
    ap.add_argument("--version", required=True, help="如 2.3.40 或 0.8-beta")
    ap.add_argument("--product", default="fusion", choices=sorted(PRODUCTS),
                    help="产物线（默认 fusion）")
    ap.add_argument("--title", default=None, help="Release 标题（默认自动）")
    ap.add_argument("--notes-file", default=None,
                    help="正文模板文件；支持 {sha256} {zip_size} {version} {tag} 占位符")
    ap.add_argument("--zip", default=None, help="zip 路径（默认按 product + 版本号推）")
    ap.add_argument("--body-only", action="store_true",
                    help="只生成正文并打印路径，不建 Release")
    args = ap.parse_args(argv)

    spec = product_spec(args.product, args.version)
    tag = spec['tag']
    zip_path = args.zip or spec['zip_path']

    if not os.path.exists(zip_path):
        print(f"找不到 zip: {zip_path}", file=sys.stderr)
        print(f"先跑： python tools/pack_ui_exe.py {args.product} 或 tools/pack_release.py",
              file=sys.stderr)
        return 2

    size_mb = os.path.getsize(zip_path) / 1024 / 1024
    digest = sha256_file(zip_path)
    print(f"zip      {os.path.basename(zip_path)}  {size_mb:.1f} MB")
    print(f"SHA-256  {digest}")

    # v3.2.31fix: 脏工作树不允许发布（zip 可能来自未提交代码，HEAD==origin 也看不出来）。
    dirty = run(["git", "status", "--porcelain"]).stdout.strip()
    if dirty:
        print("工作树有未提交改动 —— 先 commit（python tools/source_gate.py --check 复核）再发版",
              file=sys.stderr)
        return 8

    local = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    remote = run(["git", "rev-parse", "origin/main"]).stdout.strip()
    print(f"HEAD     local={local[:8]} remote={remote[:8]}")
    if local != remote:
        print("本地与远端不一致 —— 先 push，否则发的是旧代码", file=sys.stderr)
        return 3

    # 正文
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import importlib
    import release_hints
    importlib.reload(release_hints)
    hint = release_hints.download_hint(
        os.path.basename(zip_path), size_mb,
        folder=spec['folder'], exe=spec['exe'],
    )
    if spec['guide'] == 'pro':
        guide = release_hints.version_guide_pro(tag)
    else:
        guide = release_hints.version_guide(tag)

    if args.notes_file and os.path.exists(args.notes_file):
        tpl = open(args.notes_file, encoding="utf-8").read()
        tpl = (tpl.replace("{sha256}", digest)
                  .replace("{zip_size}", f"{size_mb:.1f}")
                  .replace("{version}", args.version)
                  .replace("{tag}", tag))
        body = tpl
        if "<!-- dl-hint" not in body:
            body = hint + "\n\n---\n\n" + body
        if "<!-- ver-guide" not in body:
            body = body + "\n\n---\n\n" + guide
    else:
        body = hint + "\n\n---\n\n## v" + args.version + "\n\n" + guide

    body_path = os.path.join(os.environ.get("TEMP", "."), f"rel_body_{args.version}.md")
    open(body_path, "w", encoding="utf-8").write(body)
    print(f"正文     {len(body)} 字 → {body_path}")

    if args.body_only:
        return 0

    title = args.title or f"v{args.version}"
    prefix = spec['title_prefix']
    if not title.startswith(prefix):
        title = f"{prefix} {title}"
    if args.version not in title:
        print(f"警告：标题里没有版本号 {args.version} —— {title}", file=sys.stderr)
    gh = gh_bin()

    r = run([gh, "release", "create", tag, zip_path, "--title", title,
             "--notes-file", body_path, "--draft"])
    if r.returncode != 0:
        print("create 失败:", (r.stderr or r.stdout)[-500:], file=sys.stderr)
        return 4

    r = run([gh, "release", "edit", tag, "--draft=false", "--latest"])
    if r.returncode != 0:
        print("转正失败:", (r.stderr or r.stdout)[-500:], file=sys.stderr)
        return 5

    r = run([gh, "release", "view", tag,
             "--json", "isDraft,isPrerelease,assets,body"])
    if r.returncode != 0:
        print("回读核验失败（gh release view）:", (r.stderr or r.stdout)[-500:],
              file=sys.stderr)
        return 7
    try:
        d = json.loads(r.stdout)
    except Exception as exc:
        print(f"回读核验失败（JSON 解析）: {exc}", file=sys.stderr)
        return 7
    print(f"draft={d.get('isDraft')}  pre={d.get('isPrerelease')}")
    target_name = os.path.basename(zip_path)
    asset = next((a for a in d.get("assets", []) if a.get("name") == target_name), None)
    if asset is None:
        print(f"核验未通过：Release 里找不到资产 {target_name}", file=sys.stderr)
        return 6
    rd = (asset.get("digest") or "").replace("sha256:", "")
    ok_digest = rd == digest
    print(f"  {asset.get('name')}  {asset.get('size', 0) / 1048576:.1f} MB  "
          f"state={asset.get('state')}  digest一致={ok_digest}")
    has_sha = digest in (d.get("body") or "")
    print(f"  正文含 SHA: {has_sha}")
    if d.get("isDraft") or not ok_digest or not has_sha:
        print("核验未通过", file=sys.stderr)
        return 6

    print(f"\n完成: https://github.com/172629438/loomgrid/releases/tag/{tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
