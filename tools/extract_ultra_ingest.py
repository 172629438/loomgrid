# -*- coding: utf-8 -*-
"""从 Ultra v3.2.10 的源码里，把它的绘图栈（3 个入口 + 自由依赖）抽成独立模块。"""
import ast
import io
import symtable
import sys

import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ULTRA = os.path.join(ROOT, 'apps', '负荷曲线批量生成Ultra.py')
OUT = os.path.join(ROOT, 'pro_max', 'plot', 'ultra_ingest.py')

src = io.open(ULTRA, encoding='utf-8').read()
lines = src.splitlines()
tree = ast.parse(src)
st = symtable.symtable(src, ULTRA, 'exec')

WANT = ['_scan_long_chunk', '_convert_accumulated_to_power']


def find_func(tbl, name):
    for ch in tbl.get_children():
        if ch.get_name() == name and ch.get_type() == 'function':
            return ch
    return None


# ---- 1) 函数闭包：函数名互相依赖 ----
func_names = set()
todo = list(WANT)
while todo:
    nm = todo.pop()
    if nm in func_names:
        continue
    t = find_func(st, nm)
    if t is None:
        continue
    func_names.add(nm)
    for s in t.get_symbols():
        if s.is_referenced() and s.is_global():
            nm2 = s.get_name()
            if nm2 not in func_names and find_func(st, nm2) is not None:
                todo.append(nm2)

free = set()
for nm in func_names:
    t = find_func(st, nm)
    for s in t.get_symbols():
        if s.is_referenced() and (s.is_global() or s.is_free()):
            free.add(s.get_name())

built = set(dir(__builtins__))
need = {n for n in free if n not in built and n != '__builtins__'}


# ---- 1b) 选中的类，还要把其方法里引用的全局名并入 need ----
def class_free(clsname):
    for ch in st.get_children():
        if ch.get_name() == clsname and ch.get_type() == 'class':
            out = set()
            for s in ch.get_symbols():
                if s.is_referenced() and s.is_global():
                    out.add(s.get_name())
            for m in ch.get_children():
                for s in m.get_symbols():
                    if s.is_referenced() and (s.is_global() or s.is_free()):
                        out.add(s.get_name())
            return out
    return set()


class_names = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
for _ in range(10):
    add = set()
    for nm in list(need):
        if nm in class_names:
            add |= class_free(nm)
    new = {x for x in add if x not in need and x not in built and x != '__builtins__'}
    if not new:
        break
    need |= new

FORCED = []
need |= set(FORCED)

# ---- 2) 模块级语句 → 名字定义表 ----
def stmt_names(node):
    out = set()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            for t in sub.targets:
                if isinstance(t, ast.Name):
                    out.add(t.id)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    for e in t.elts:
                        if isinstance(e, ast.Name):
                            out.add(e.id)
        elif isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
            out.add(sub.target.id)
        elif isinstance(sub, (ast.Import, ast.ImportFrom)):
            for a in sub.names:
                out.add(a.asname or a.name.split('.')[0])
    return out


def stmt_used(node):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        # 函数的全局依赖已由 symtable free 覆盖，不再展开（否则会把函数内局部变量当依赖）
        return set()
    if isinstance(node, ast.ClassDef):
        # 类：只看类体级语句（不挖方法体），避免把方法内局部变量当依赖
        out = set()
        for stmt in node.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                    out.add(sub.id)
        return out
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
            out.add(sub.id)
    return out


body = list(tree.body)
defmap = {}
for idx, node in enumerate(body):
    for nm in stmt_names(node):
        defmap.setdefault(nm, idx)

chosen = set()
queue = set(need)
while queue:
    nm = queue.pop()
    idx = defmap.get(nm)
    if idx is None or idx in chosen:
        continue
    chosen.add(idx)
    node = body[idx]
    for u in stmt_used(node):
        if u in built or u == '__builtins__':
            continue
        if u in defmap:
            queue.add(u)
    if isinstance(node, ast.ClassDef):
        for u in class_free(node.name):
            if u in defmap:
                queue.add(u)

# 函数 def 的语句也选上
for nm in func_names:
    idx = defmap.get(nm)
    if idx is not None:
        chosen.add(idx)

pieces = []
covered = []
for idx in sorted(chosen):
    node = body[idx]
    decs = getattr(node, 'decorator_list', None) or []
    start = min([node.lineno] + [d.lineno for d in decs]) - 1
    end = getattr(node, 'end_lineno', node.lineno)
    seg = '\n'.join(lines[start:end])
    pieces.append(seg)
    covered.append((start + 1, end))

header = '''# -*- coding: utf-8 -*-
"""Ultra v3.2.10 的扫描栈（长表 + 示数转换，原样抽自 apps/负荷曲线批量生成Ultra.py，勿手改）。

来源：`_scan_long_chunk` / `_convert_accumulated_to_power` 及其自由依赖（%d 个函数 / %d 段）。
由 tools/extract_ultra_ingest.py 生成（重跑可复现）。
"""
# ruff: noqa
from __future__ import annotations
from enum import Enum
from PySide6.QtWidgets import QApplication
''' % (len(func_names), len(pieces))

text = header + '\n\n'.join(pieces) + '\n'

# ---- 3) K5 口径接线补丁（手工，重跑可重放）：只改 __ym__ 的归属月 ----
_K5_PATCHES = [
    (
        "def _parse_long_to_standard(df, date_col, time_col, load_col, multiplier=1.0, "
        "asset_col=None, cancel_event=None, convert_accumulated=False):",
        "def _parse_long_to_standard(df, date_col, time_col, load_col, multiplier=1.0, "
        "asset_col=None, cancel_event=None, convert_accumulated=False, "
        "midnight_24_belongs_to='auto'):",
    ),
    (
        "    df['__dt__'] = _to_dt(combined)\n"
        "    load_series = _safe_get_col(df, load_col)",
        "    df['__dt__'] = _to_dt(combined)\n"
        "    # K5 24:00 归月（口径接线补丁，extract_ultra_ingest.py 有同款后处理可重放）：\n"
        "    # 默认 auto 与旧行为逐字等价；prev_day 只改 __ym__，物理时间不动。\n"
        "    from core.timegrid import resolve_24h_ym as _resolve_24h_ym\n"
        "    df['__ym__'] = _resolve_24h_ym(df['__dt__'], combined, midnight_24_belongs_to)\n"
        "    load_series = _safe_get_col(df, load_col)",
    ),
    (
        "    df_clean['__ym__'] = df_clean['__dt__'].dt.strftime('%Y-%m')\n"
        "    df_clean['__date__'] = df_clean['__dt__'].dt.date\n"
        "    if asset_col and asset_col in df_clean.columns:",
        "    df_clean['__date__'] = df_clean['__dt__'].dt.date\n"
        "    if asset_col and asset_col in df_clean.columns:",
    ),
    (
        "        date_col, time_col, load_col, 1.0, asset_col, cancel_event, convert_accumulated\n"
        "    )",
        "        date_col, time_col, load_col, 1.0, asset_col, cancel_event, convert_accumulated,\n"
        "        midnight_24_belongs_to=mapping.get('midnight_24_belongs_to', 'auto'),\n"
        "    )",
    ),
]
for _old, _new in _K5_PATCHES:
    if _old not in text:
        raise SystemExit('K5 patch miss: %r' % _old[:70])
    text = text.replace(_old, _new, 1)

# T-09（v0.6.1）：默认 dry-run，只有显式 --write 才覆盖入库源码（旧：import 即覆盖，
# 且提取逻辑已过期会把后续修好的函数冲掉）
if '--write' in sys.argv:
    io.open(OUT, 'w', encoding='utf-8').write(text)
    print('wrote', OUT)
else:
    print('dry-run: 未写盘（加 --write 才覆盖 %s；生成 %d 行）' % (OUT, text.count('\n')))
print('functions:', len(func_names), 'pieces:', len(pieces), 'lines:', len(text.splitlines()))
print('first segments:', covered[:5], '...', covered[-3:])
