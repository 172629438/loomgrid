# LoomGrid · 批 5：plotting 深度审查

本轮建议落地 **8 项改动：5 项正确性与健壮性修复、2 项性能优化、1 项模块导出修复**。

重点不是调整绘图风格，而是解决能够从现有代码直接推导出的错误，包括偶数窗口拟合长度错误、Windows 文件名清洗漏洞、全 NaN 数据告警、重复计算和任务异常逃逸等。

以下均基于提供的源码进行静态审查，未实际运行仓库的 pytest、e2e 或对拍。行号按所贴源码定位，精确替换以旧代码块为准。

## 一、优先级总览

| 编号 | 文件 | 问题 | 主要收益 | 风险 | 建议 |
|---|---|---|---|---|---|
| PLT-01 | curves.py | 偶数窗口移动平均多出一个点 | 修复直接绘图崩溃 | 低 | P0 |
| PLT-02 | naming.py | Windows 多重扩展名、尾点、截断后保留名 | 避免写盘失败及文件名碰撞 | 中低 | P0 |
| PLT-03 | curves.py | worker 创建目录异常逃逸、相对路径保存失败 | 保持任务返回协议 | 低 | P0 |
| PLT-04 | curves.py | 全 NaN 告警、无穷值污染、重复计算平均值 | 正确性及大矩阵性能 | 中低 | P1 |
| PLT-05 | curves.py | 时间标签真值歧义、日期标签长度不足 | 修复边界输入崩溃 | 低 | P1 |
| PLT-06 | fonts.py | `__all__` 意外成为嵌套元组 | 修复模块导出协议 | 极低 | P1 |
| PLT-07 | fonts.py | 重建全局字体管理器、缺失标志不复位 | 降低首次探测开销 | 低 | P1 |
| PLT-08 | curves.py | 每条日曲线重复构造降采样索引 | 减少重复分配及计算 | 低 | P2 |

**保持不变的约束：**

- 不增加第三方依赖。
- 不引入 PySide6、Qt 或其他 UI 框架。
- 不修改现有函数的公开签名。
- 不修改 `plotting/__init__.py` 的导出集合。
- 保留 Agg 后端。
- 保留 `n_times < 2` 的异常行为。
- 保留降采样阈值 500 及现有采样算法。
- 保留 X 轴两套标签策略。
- 保留图例 `_nolegend_` 过滤规则。
- 保留原子占位、临时文件以及 `os.replace` 提交机制。

---

# 【PLT-01】修复偶数窗口移动平均输出长度错误

**优先级：P0｜风险：低｜文件：`plotting/curves.py`**

## 【为什么】

位置：

- `_smooth_edge_safe`，约 L60–89
- `_compute_fits`，约 L92–143

这是本轮最明确、最值得优先修复的问题。

当前移动平均使用：

```python
pad = w // 2
```

随后左右两侧各填充 `pad` 个元素，最后使用：

```python
np.convolve(..., mode="valid")
```

输出长度为：

```text
n + 2 × floor(w / 2) - w + 1
```

因此：

| 窗口 w | 输入长度 | 输出长度 | 是否正确 |
|---:|---:|---:|---|
| 2 | 4 | 5 | ❌ |
| 3 | 12 | 12 | ✅ |
| 4 | 16 | 17 | ❌ |
| 5 | 96 | 96 | ✅ |

现有 `_compute_fits` 的窗口选择还存在另一个问题：

```python
w = min(5, n//4) if n>=5 else 2
```

当 `n=5、6、7` 时，`w=1`，用户勾选移动平均却不会生成拟合曲线。

实际受影响范围：

| 时间点数量 | 当前窗口 | 当前结果 |
|---|---:|---|
| 2–4 | 2 | 长度错误 |
| 5–7 | 1 | 静默不生成 |
| 8–11 | 2 | 长度错误 |
| 12–15 | 3 | 正常 |
| 16–19 | 4 | 长度错误 |
| ≥20 | 5 | 正常 |

长度错误最终会触发 matplotlib：

```text
ValueError: x and y must have same first dimension
```

### 【改动 1/2】保证卷积前总填充量为 `w - 1`

**旧代码：**

```python
    pad = w // 2
    if pad > 0:
        yf = np.concatenate([np.full(pad, y[0]), y, np.full(pad, y[-1])])
    else:
        yf = y
    wts = ~np.isnan(yf)
    vals = np.where(wts, yf, 0.0)
    num = np.convolve(vals, np.ones(w), mode="valid")
    den = np.convolve(wts.astype(float), np.ones(w), mode="valid")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, np.nan)
```

**→ 新代码：**

```python
    # valid 卷积要求总填充量恰好为 w - 1，才能保证输出长度为 n。
    # 偶数窗口左侧多取一个点，与 numpy 的 same 对齐方向一致。
    left = w // 2
    right = w - 1 - left
    yf = np.pad(y, (left, right), mode="edge")

    wts = np.isfinite(yf)
    vals = np.where(wts, yf, 0.0)
    kernel = np.ones(w, dtype=float)
    num = np.convolve(vals, kernel, mode="valid")
    den = np.convolve(wts.astype(float), kernel, mode="valid")
    return np.divide(
        num, den,
        out=np.full_like(num, np.nan),
        where=den > 0,
    )
```

这里顺便解决两个小问题：

- 卷积核只创建一次。
- 使用 `np.divide(..., where=...)`，避免 `np.where` 先执行无效除法。

对于原本正常的奇数窗口，左右填充和平均算法不变。

### 【改动 2/2】移动平均窗口下限固定为 2

**旧代码：**

```python
    if 'moving_avg' in types:
        w = min(5, n//4) if n>=5 else 2
        if w>=2:
            # v2.3.26：边界不再零填充，NaN 也不参与平均（见 _smooth_edge_safe）
            res['moving_avg'] = (_smooth_edge_safe(avg, w), f'移动平均({w})')
```

**→ 新代码：**

```python
    if 'moving_avg' in types:
        w = max(2, min(5, n // 4))
        # 边界按最近值延展，非有限值不参与平均，输出长度始终与 x 一致。
        res['moving_avg'] = (_smooth_edge_safe(avg, w), f'移动平均({w})')
```

## 【风险】

偶数窗口本来无法正常绘制，因此主要回归风险是窗口对齐方向，以及原有奇数窗口结果是否变化。

建议测试：

```python
import numpy as np
import pytest

from plotting.curves import _compute_fits, _smooth_edge_safe


@pytest.mark.parametrize("n", range(1, 33))
@pytest.mark.parametrize("w", [2, 3, 4, 5, 6])
def test_smooth_preserves_length(n, w):
    y = np.full(n, 500.0)
    result = _smooth_edge_safe(y, w)

    assert result.shape == y.shape
    np.testing.assert_allclose(result, 500.0)


@pytest.mark.parametrize("n", range(2, 25))
def test_moving_average_fit_length(n):
    x = np.arange(n)
    y = np.full((3, n), 500.0)

    fits = _compute_fits(x, y, ["moving_avg"])

    assert "moving_avg" in fits
    curve, _ = fits["moving_avg"]
    assert len(curve) == n
    np.testing.assert_allclose(curve, 500.0)
```

另外补：

- 全 NaN 输入仍输出等长全 NaN。
- 单点输入不崩溃。
- `w > len(y)` 时长度仍正确。
- 奇数窗口 5 的历史对拍结果不变。

---

# 【PLT-02】补齐 Windows 文件名多重扩展名、尾点和截断边界

**优先级：P0｜风险：中低｜文件：`plotting/naming.py`**

## 【为什么】

位置：

- `_WINDOWS_RESERVED_NAMES`，约 L38–42
- `_sanitize_name`，约 L45–57
- `generate_filename`，约 L60–62

现有代码使用：

```python
base, ext = os.path.splitext(s)
```

只剥离最后一层扩展名。

例如：

```python
os.path.splitext("CON.report.xlsx")
```

结果是：

```python
("CON.report", ".xlsx")
```

但 Windows 保留设备名的判断需要关注**第一个点之前的名称**。

此外，当前清洗还有以下边界：

| 输入 | 当前可能输出 | 问题 |
|---|---|---|
| `CON.report.xlsx` | `CON.report.xlsx` | 多重扩展名绕过保留名 |
| `aux.backup.csv` | `aux.backup.csv` | 同上 |
| `COM1 .txt` | `COM1 .txt` | 设备名前尾空格 |
| `资产.` | `资产.` | Windows 尾点 |
| 超长名称 | `前47字符...` | 尾点可能被系统规范化 |
| `max_len=2` | 长度可能超过 2 | 负切片 |
| `max_len=3` 且输入较长 | `...` | 无有效文件名主体 |
| `COM¹` | `COM¹` | Windows 特殊设备名 |

特别需要注意：`_sanitize_name` 不仅用于生成 PNG 文件名，也直接用于资产分类目录：

```python
asset_name = _sanitize_name(data.get('asset', 'Other')) or 'Other'
```

因此，不能依赖后面追加 `.png` 来消除尾点问题。

### 【改动 1/2】补充 Windows 特殊设备名

**旧代码：**

```python
_WINDOWS_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
}
```

**→ 新代码：**

```python
_WINDOWS_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9',
    'COM¹', 'COM²', 'COM³', 'LPT¹', 'LPT²', 'LPT³',
}
```

### 【改动 2/2】先清洗、再截断、最后检查保留名

**旧代码：**

```python
def _sanitize_name(s, max_len=MAX_FILENAME_LEN):
    if not s:
        s = "未命名"
    s = _CLEAN_RE.sub('', str(s)).strip()
    s = _PATH_ILLEGAL_CHARS_RE.sub('_', s)
    s = _PATH_DOT_RE.sub('_', s)
    s = s.lstrip('.')
    if not s:
        s = "未命名"
    base, ext = os.path.splitext(s)
    if base.upper() in _WINDOWS_RESERVED_NAMES:
        s = base + '_' + ext
    return s[:max_len-3]+"..." if len(s) > max_len else s
```

**→ 新代码：**

```python
def _sanitize_name(s, max_len=MAX_FILENAME_LEN):
    if max_len < 1:
        raise ValueError("文件名最大长度必须大于0")

    if not s:
        s = "未命名"
    s = _CLEAN_RE.sub('', str(s)).strip()
    s = _PATH_ILLEGAL_CHARS_RE.sub('_', s)
    s = _PATH_DOT_RE.sub('_', s)
    s = s.lstrip('. ').rstrip('. ') or "未命名"

    if len(s) > max_len:
        # ASCII 的三个尾点在 Windows 下可能被规范化掉。
        # 使用单字符省略号，同时严格满足 max_len。
        if max_len >= 2:
            s = s[:max_len - 1].rstrip('. ') + '…'
        else:
            s = s[:max_len]

    # Windows 设备名以第一个点为界，不能只剥离最后一层扩展名。
    # 截断之后再检查，避免短长度配置产生新的保留名。
    base, dot, rest = s.partition('.')
    base = base.rstrip(' ')
    if base.upper() in _WINDOWS_RESERVED_NAMES:
        if len(base) < max_len:
            s = (base + '_' + dot + rest)[:max_len]
        else:
            s = ('_' + s)[:max_len]

    return s.rstrip('. ') or "未命名"[:max_len]
```

### 改动后的预期结果

| 输入 | 输出 |
|---|---|
| `CON` | `CON_` |
| `con.txt` | `con_.txt` |
| `CON.report.xlsx` | `CON_.report.xlsx` |
| `aux.backup.csv` | `aux_.backup.csv` |
| `COM1 .txt` | `COM1_.txt` |
| `资产.` | `资产` |
| `COM10` | `COM10` |
| `CONSOLE` | `CONSOLE` |
| `COM¹` | `COM¹_` |
| `""` | `未命名` |
| `"A" * 80` | 49 个 A 加 `…` |

## 【风险】

这是本轮唯一会比较明显改变部分历史输出文件名的改动。

尤其注意：

1. 长文件名从 ASCII `...` 改为 Unicode `…`。
2. 原有尾点名称会被规范化。
3. 非正 `max_len` 由原来的不确定结果改为明确抛出 `ValueError`。

如果仓库对拍把 `...` 作为严格的文件名协议，需要先核查对应断言，再决定是否接受单字符省略号。

建议测试：

```python
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("CON", "CON_"),
        ("con.txt", "con_.txt"),
        ("CON.report.xlsx", "CON_.report.xlsx"),
        ("aux.backup.csv", "aux_.backup.csv"),
        ("COM1 .txt", "COM1_.txt"),
        ("LPT9.csv", "LPT9_.csv"),
        ("COM¹", "COM¹_"),
        ("COM10", "COM10"),
        ("资产.", "资产"),
        ("", "未命名"),
    ],
)
def test_sanitize_windows_names(raw, expected):
    assert _sanitize_name(raw) == expected


@pytest.mark.parametrize("limit", [1, 2, 3, 4, 5, 10, 50])
def test_sanitize_length_bound(limit):
    result = _sanitize_name("CON." + "资产" * 100, limit)

    assert 1 <= len(result) <= limit
    assert not result.endswith((".", " "))
```

另建议在 Windows runner 上实际创建目录和文件，而不只验证字符串。

---

# 【PLT-03】修复 worker 异常逃逸、相对路径保存失败及清理异常静默吞掉

**优先级：P0｜风险：低｜文件：`plotting/curves.py`**

## 【为什么】

位置：

- `_plot_curves`，约 L390–433
- `_plot_single_worker`，约 L460–550

当前 worker 的目录创建发生在主 `try` 外：

```python
os.makedirs(out_dir, exist_ok=True)
```

如果发生以下情况：

- 输出目录没有写权限；
- 目标路径存在同名普通文件；
- 网络共享盘断开；
- Windows 路径非法；

异常将直接逃出 worker，而不会按照既有协议返回：

```python
(False, "错误信息")
```

另外，直接调用：

```python
_plot_curves(..., outpath="result.png")
```

会执行：

```python
os.makedirs("", exist_ok=True)
```

即使当前工作目录完全可写，也可能得到 `FileNotFoundError`。

最后，worker 清理失败时当前代码直接：

```python
except Exception:
    pass
```

这会让残留的零字节 PNG、临时文件无法被追踪。

### 【改动 1/3】将 worker 的准备阶段纳入异常处理

**旧代码：**

```python
    _setup_font()
    ctx = {
        'year_month': data.get('month_str', ''),
        'table_no': data.get('table_no', ''),
        'asset': data.get('asset', ''),
        'sheet': data.get('sheet', '')
    }
    title = parse_title_template(title_template, ctx) if title_template else generate_default_title(ctx)
    filename = generate_filename(filename_template, ctx)

    out_dir = output_dir
    if classify_by_asset:
        asset_name = _sanitize_name(data.get('asset', 'Other')) or 'Other'
        out_dir = os.path.join(out_dir, asset_name)
    os.makedirs(out_dir, exist_ok=True)
    outpath = os.path.join(out_dir, filename)

    try:
        load_array = np.array(data['load_array']) * actual_multiplier
```

**→ 新代码：**

```python
    # 准备阶段也必须遵守 worker 的 (成功标记, 路径或错误信息) 返回协议。
    outpath = output_dir
    try:
        if cancel_event and cancel_event.is_set():
            return False, "已取消"

        _setup_font()
        ctx = {
            'year_month': data.get('month_str', ''),
            'table_no': data.get('table_no', ''),
            'asset': data.get('asset', ''),
            'sheet': data.get('sheet', '')
        }
        title = parse_title_template(title_template, ctx) if title_template else generate_default_title(ctx)
        filename = generate_filename(filename_template, ctx)

        out_dir = output_dir
        if classify_by_asset:
            asset_name = _sanitize_name(data.get('asset', 'Other')) or 'Other'
            out_dir = os.path.join(out_dir, asset_name)

        outpath = os.path.join(out_dir, filename)
        os.makedirs(out_dir, exist_ok=True)

        load_array = np.array(data['load_array']) * actual_multiplier
```

保留后面现有全部 `except` 分支，不需要修改函数签名。

提前检查取消事件还能避免已经取消的任务继续执行：

- 字体探测；
- 模板替换；
- 目录创建；
- 负荷矩阵复制。

### 【改动 2/3】支持直接保存到当前工作目录

**旧代码：**

```python
            os.makedirs(os.path.dirname(outpath), exist_ok=True)
            if cancel_event and cancel_event.is_set():
```

**→ 新代码：**

```python
            parent_dir = os.path.dirname(outpath)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            if cancel_event and cancel_event.is_set():
```

### 【改动 3/3】消除清理阶段的 exists/remove 竞态，保留失败日志

**旧代码：**

```python
                for _p in (tmp_path, outpath):
                    try:
                        if os.path.exists(_p):
                            os.remove(_p)
                    except Exception:
                        pass
```

**→ 新代码：**

```python
                for _p in (tmp_path, outpath):
                    try:
                        os.remove(_p)
                    except FileNotFoundError:
                        # 文件尚未创建，或已由其他清理流程移除。
                        continue
                    except OSError:
                        # 不覆盖原始绘图错误，但必须留下残留文件的诊断信息。
                        log.warning("绘图失败后无法清理文件: %s", _p, exc_info=True)
```

这里不改变原有文件提交语义，只改进失败清理。

## 【风险】

主要测试任务返回协议以及原子文件机制。

| 场景 | 预期 |
|---|---|
| `os.makedirs` 抛 `PermissionError` | 返回 `(False, 权限错误信息)` |
| 输出目录为普通文件 | 返回 `(False, 磁盘错误信息)` |
| `outpath="result.png"` | 当前目录保存成功 |
| 进入 worker 前已取消 | 返回 `(False, "已取消")` |
| `savefig` 失败 | 占位文件和临时文件均被清理 |
| `os.replace` 失败 | 不残留零字节 PNG |
| 清理时文件不存在 | 不产生 warning |
| 清理时权限不足 | warning 含文件路径及异常栈 |
| 两个 worker 同名输出 | 仍分别占用原名和 `_1` 文件 |

特别建议保留现有多进程同名文件对拍，不要为了优化目录操作删掉 `_reserve_output_path`。

---

# 【PLT-04】统一有效值平均计算，消除空切片告警及重复矩阵扫描

**优先级：P1｜风险：中低｜文件：`plotting/curves.py`**

## 【为什么】

位置：

- `_compute_fits`，约 L92–143
- `_draw_curves_core`，约 L250–275

当前存在四个可以一起解决的问题。

### 问题 A：全 NaN 列产生 RuntimeWarning

```python
avg = np.nanmean(load_array, axis=0)
```

例如：

```python
load_array = np.array([
    [100.0, np.nan, 300.0],
    [110.0, np.nan, 310.0],
])
```

第二列没有有效负荷值，将产生：

```text
RuntimeWarning: Mean of empty slice
```

这不是 `np.errstate(invalid="ignore")` 就能完整解决的，因为 `np.nanmean` 对空切片会主动发出 warning。

### 问题 B：关闭平均曲线也在计算平均值

当前：

```python
avg = np.nanmean(load_array, axis=0)
if show_avg:
```

即便：

```python
show_avg = False
fit_types = []
```

仍会扫描整个负荷矩阵。

### 问题 C：平均曲线与拟合重复计算

同时显示平均曲线和拟合曲线时：

```python
_draw_curves_core → np.nanmean(...)
_compute_fits    → np.nanmean(...)
```

对同一矩阵做两遍统计。

### 问题 D：`np.nanmean` 不忽略正负无穷值

```python
np.nanmean([100, np.inf])
```

返回 `inf`，还可能继续污染：

- 多项式拟合；
- 高斯平滑；
- 最大需量；
- 样条插值。

### 【改动 1/4】新增内部统计辅助函数，保留 `_compute_fits` 原签名

**旧代码：**

```python
def _compute_fits(x, y, types):
    res = {}
    avg = np.nanmean(y,axis=0)
    n = y.shape[1]
    try:
        from scipy import interpolate, ndimage
        SCIPY = True
    except ImportError:
        SCIPY = False
        log.debug("scipy 未安装，部分拟合功能不可用。")
```

**→ 新代码：**

```python
def _finite_column_mean(y):
    """按列统计有限值均值；无有效样本的列保留 NaN，不产生空切片告警。"""
    y = np.asarray(y)
    valid = np.isfinite(y)
    counts = np.count_nonzero(valid, axis=0)
    totals = np.sum(y, axis=0, dtype=np.float64, where=valid)
    return np.divide(
        totals, counts,
        out=np.full(totals.shape, np.nan, dtype=np.float64),
        where=counts > 0,
    )


def _compute_fits(x, y, types):
    if not types:
        return {}
    return _compute_fits_from_avg(x, _finite_column_mean(y), types)


def _compute_fits_from_avg(x, avg, types):
    """使用已计算的平均负荷拟合，避免重新扫描原始负荷矩阵。"""
    res = {}
    n = len(avg)

    SCIPY = False
    if 'gaussian' in types or 'spline' in types:
        try:
            from scipy import interpolate, ndimage
            SCIPY = True
        except ImportError:
            log.debug("scipy 未安装，部分拟合功能不可用。")
```

后面的多项式、移动平均、高斯平滑和样条逻辑保持原样。

这里还有一项额外收益：仅使用移动平均或多项式时，不再无条件导入 SciPy。

`_compute_fits` 的外部调用方式没有变化：

```python
_compute_fits(x, y, types)
```

### 【改动 2/4】只在需要时计算平均曲线

**旧代码：**

```python
    # 平均曲线
    avg = np.nanmean(load_array, axis=0)
    if show_avg:
        xp, yp = (_downsample(x, avg, thresh) if n_times > thresh else (x, avg))
        ax.plot(xp, yp, label=CurveLabel.AVERAGE, color='black', ls='--', lw=2.0, zorder=20)
```

**→ 新代码：**

```python
    # 平均曲线与所有拟合共享一份统计结果。
    if show_avg or fit_types:
        avg = _finite_column_mean(load_array)
    if show_avg:
        xp, yp = (_downsample(x, avg, thresh) if n_times > thresh else (x, avg))
        ax.plot(xp, yp, label=CurveLabel.AVERAGE, color='black', ls='--', lw=2.0, zorder=20)
```

### 【改动 3/4】最大需量只使用有限值

**旧代码：**

```python
        max_val = np.nanmax(load_array) if load_array.size > 0 else 0
        if max_val > 0:
```

**→ 新代码：**

```python
        # initial=0 与原有“只绘制正最大需量”的规则一致。
        max_val = np.max(
            load_array,
            where=np.isfinite(load_array),
            initial=0,
        )
        if max_val > 0:
```

无需：

```python
load_array[np.isfinite(load_array)]
```

这种写法会额外创建一份包含所有有效元素的一维数组，当前方案只需要有效性掩码。

### 【改动 4/4】拟合复用统计结果

**旧代码：**

```python
        for nm, (curve, lab) in _compute_fits(x, load_array, fit_types).items():
```

**→ 新代码：**

```python
        for nm, (curve, lab) in _compute_fits_from_avg(x, avg, fit_types).items():
```

### 性能变化

以 `D` 表示日期数，`T` 表示时间点数。

| 配置 | 原平均统计次数 | 修改后 |
|---|---:|---:|
| 只显示日曲线 | 1 | 0 |
| 只显示平均曲线 | 1 | 1 |
| 只显示拟合 | 2 | 1 |
| 平均 + 多种拟合 | 2 | 1 |

依然是 `O(D × T)`，但消除了不必要的整矩阵统计。

这里不宣称整个绘图速度翻倍，因为 matplotlib 渲染和 PNG 编码仍可能是主要耗时。

## 【风险】

主要有三处：

1. `float32` 输入改用 `float64` 累加，可能出现微小浮点差异。
2. `±inf` 从原来的参与计算改为视作缺失样本。
3. 内部绘制改用 `_compute_fits_from_avg`，若旧测试 monkeypatch `_compute_fits` 去观察内部调用，需要调整测试关注点。

另外需要确认仓库现有 NumPy 支持 `np.sum(..., where=...)`，该参数需要 NumPy 1.20 或更高版本，不建议为此单独提升项目依赖版本。

建议测试：

```python
import warnings


def test_finite_column_mean_without_warning():
    y = np.array([
        [100.0, np.nan, np.inf, -np.inf],
        [200.0, np.nan, 300.0, np.nan],
    ])

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        result = _finite_column_mean(y)

    np.testing.assert_allclose(
        result,
        [150.0, np.nan, 300.0, np.nan],
        equal_nan=True,
    )


def test_empty_date_matrix_mean():
    result = _finite_column_mean(np.empty((0, 96)))

    assert result.shape == (96,)
    assert np.isnan(result).all()
```

再补以下对拍：

- 有限值矩阵结果与原 `np.nanmean` 一致。
- 全 NaN 矩阵没有空切片 warning。
- 全 NaN 矩阵不生成最大需量线。
- `show_avg=False`、`fit_types=[]` 时不调用统计函数。
- 平均加拟合时统计函数只调用一次。
- SciPy 缺失时，多项式和移动平均仍可使用。

---

# 【PLT-05】修复日期标签越界与时间标签的布尔真值歧义

**优先级：P1｜风险：低｜文件：`plotting/curves.py`**

## 【为什么】

位置：

- `_draw_curves_core` 初始化，约 L145–175
- 日曲线循环，约 L205–245
- 小于 25 点的时间标签分支，约 L290–320

这里有两类真实问题。

### 问题 A：日期数量不足直接越界

```python
n_dates, n_times = load_array.shape
```

后续循环：

```python
for i in range(n_dates):
    day_type = _get_day_type(dates[i], ...)
```

当：

```python
load_array.shape == (3, 96)
dates == ["2026-01-01", "2026-01-02"]
```

第三行会直接抛：

```text
IndexError: list index out of range
```

同时，日期过多时，原有周末背景判断可能读到矩阵里根本没有的日期，导致整张图出现错误背景。

### 问题 B：时间标签依赖容器真值

当前分支：

```python
_n = min(n_times, len(time_labels)) if time_labels else 0
```

如果传入：

```python
np.array(["00:00", "01:00", "02:00"])
```

且标签长度与时间点数不一致，会触发：

```text
ValueError: The truth value of an array with more than one element is ambiguous
```

Pandas Series 同样存在这个问题。

此外：

```python
len(None)
```

会在进入回退分支前就抛异常。

### 【改动 1/2】在修改 Axes 之前验证日期标签

**旧代码：**

```python
    n_dates, n_times = load_array.shape
    if n_times < 2:
        raise ValueError("时间点数量小于2，无法绘制有意义曲线")
    x = np.arange(n_times)
```

**→ 新代码：**

```python
    n_dates, n_times = load_array.shape
    if n_times < 2:
        raise ValueError("时间点数量小于2，无法绘制有意义曲线")

    # 日期与负荷矩阵按位置对应，不能依赖 Series 的整数标签索引。
    if show_daily or (show_weekend_bg and highlight_mode != 'none'):
        dates = list(dates) if dates is not None else []
        if len(dates) < n_dates:
            raise ValueError(
                f"日期标签数量不足：负荷数据有{n_dates}行，"
                f"日期标签只有{len(dates)}个"
            )
        if len(dates) > n_dates:
            dates = dates[:n_dates]

    x = np.arange(n_times)
```

日期不足时选择明确报错，而不是虚构日期。

原因是日期与以下业务逻辑直接相关：

- 工作日和周末；
- 节假日；
- 周末背景；
- 日期图例。

静默补充伪日期可能绘制出业务含义错误的图。

同时，如果完全不显示日曲线及周末背景，不强制要求日期标签存在。

### 【改动 2/2】将三层时间标签分支收敛为长度判断

**旧代码：**

```python
        if len(time_labels) == n_times:
            ax.set_xticks(range(n_times))
            ax.set_xticklabels([_clean_plot(lb) for lb in time_labels],
                               rotation=45, fontsize=9)
        else:
            _n = min(n_times, len(time_labels)) if time_labels else 0
            if _n == n_times:
                ax.set_xticks(range(n_times))
                ax.set_xticklabels([_clean_plot(lb) for lb in time_labels[:_n]],
                                   rotation=45, fontsize=9)
            else:
                ax.set_xticks(range(n_times))
                ax.set_xticklabels(
                    [_clean_plot(f"{int(i // pp):02d}:00" if pp > 0 else f"{i}")
                     for i in range(n_times)],
                    rotation=45, fontsize=9)
```

**→ 新代码：**

```python
        label_count = len(time_labels) if time_labels is not None else 0
        if label_count >= n_times:
            # 使用迭代顺序，兼容非默认索引的 Series 和 numpy 数组。
            labels = []
            for lb in time_labels:
                labels.append(_clean_plot(lb))
                if len(labels) == n_times:
                    break
        else:
            labels = [
                _clean_plot(f"{int(i // pp):02d}:00" if pp > 0 else f"{i}")
                for i in range(n_times)
            ]

        ax.set_xticks(range(n_times))
        ax.set_xticklabels(labels, rotation=45, fontsize=9)
```

保留原有语义：

| 输入情况 | 行为 |
|---|---|
| 标签数量正好 | 使用传入标签 |
| 标签数量过多 | 截取前 `n_times` 个 |
| 标签数量不足 | 使用原有时间回退算法 |
| `None` | 使用时间回退算法 |
| 空 Series | 使用时间回退算法 |
| `n_times >= 25` | 原有整点策略完全不动 |

采用迭代取前几个标签，而不是直接 `list(time_labels)`，可以避免在实际只需要 2 个标签时完整复制很长的标签序列。

## 【风险】

主要风险是依赖旧 `IndexError` 的测试，以及特殊场景下调用方是否有意传入少于负荷行数的日期。

建议测试：

| 矩阵形状 | 标签输入 | 预期 |
|---|---|---|
| `(1, 1)` | 任意 | 保留原 ValueError 信息 |
| `(2, 2)` | `time_labels=None` | 2 个回退标签 |
| `(2, 2)` | `time_labels=[]` | 2 个回退标签 |
| `(2, 2)` | 96 个 NumPy 标签 | 使用前两个 |
| `(2, 2)` | 1 个 Series 标签 | 回退 |
| `(2, 2)` | 日期只有 1 个 | 明确 ValueError |
| `(2, 2)` | 日期有 3 个 | 仅使用前两个 |
| `(2, 96)` | 时间标签为空 | 保持整点策略 |
| `(2, 96)` | `show_daily=False` 且日期为空 | 可正常绘制平均曲线 |

另建议检查 `n_times=24` 和 `n_times=25` 两个边界，确保两套标签策略没有被合并。

---

# 【PLT-06】修复 fonts.py 的 `__all__` 嵌套元组错误

**优先级：P1｜风险：极低｜文件：`plotting/fonts.py`**

## 【为什么】

位置：`plotting/fonts.py`，约 L31。

当前写法：

```python
__all__ = ["_find_cjk_font", "_get_cached_font", "_setup_font"],
```

末尾多了一个逗号。

Python 实际解释为：

```python
__all__ = (
    ["_find_cjk_font", "_get_cached_font", "_setup_font"],
)
```

因此：

```python
type(__all__) is tuple
```

但其第一个元素是 `list`，不是字符串。

执行：

```python
from plotting.fonts import *
```

会出现类似错误：

```text
TypeError: Item in plotting.fonts.__all__ must be str, not list
```

同时也会影响部分自动化工具：

- API 导出扫描；
- 文档生成；
- 模块依赖检查；
- 对 `__all__` 内容进行遍历的测试。

目前显式导入：

```python
from plotting.fonts import _get_cached_font, _setup_font
```

不受影响，因此该问题很容易长期未被发现。

## 【改动】

**旧代码：**

```python
__all__ = ["_find_cjk_font", "_get_cached_font", "_setup_font"],
```

**→ 新代码：**

```python
__all__ = ["_find_cjk_font", "_get_cached_font", "_setup_font"]
```

仅删除一个逗号。

不增加、不删除任何导出名称。

注意这不是修改 `plotting/__init__.py`。

## 【风险】

几乎为零。

建议增加一个模块级导出一致性检查，顺便覆盖整个绘图层：

```python
import importlib

import pytest


@pytest.mark.parametrize(
    "module_name",
    [
        "plotting.curves",
        "plotting.fonts",
        "plotting.naming",
    ],
)
def test_plotting_exports_are_valid(module_name):
    module = importlib.import_module(module_name)

    assert all(isinstance(name, str) for name in module.__all__)
    assert len(module.__all__) == len(set(module.__all__))

    for name in module.__all__:
        assert hasattr(module, name)
```

以及：

```python
def test_fonts_star_import():
    namespace = {}
    exec("from plotting.fonts import *", namespace)

    assert "_find_cjk_font" in namespace
    assert "_get_cached_font" in namespace
    assert "_setup_font" in namespace
```

这是可以独立提交、无需等待其他改动的一项修复。

---

# 【PLT-07】避免重建全局字体管理器，并修复字体缺失状态不复位

**优先级：P1｜风险：低｜文件：`plotting/fonts.py`**

## 【为什么】

位置：

- `_register_local_fonts`，约 L72–101
- `_find_cjk_font`，约 L104–135
- `_get_cached_font`，约 L150–158

当前存在一处明显的内部矛盾。

`_register_local_fonts` 中已经说明：

```python
# **千万不要在这里调 fontManager.__init__()**
```

但 `_find_cjk_font` 入口仍然执行：

```python
fontManager.__init__()
```

虽然之后会重新注册程序目录里的字体，但这个操作仍然会：

1. 重建 matplotlib 全局字体管理器的索引。
2. 重新扫描系统字体，绕过现成的初始化结果。
3. 丢失其他模块通过 `fontManager.addfont()` 动态注册、而本模块不会重新注册的字体。
4. 在每个新绘图进程首次字体探测时额外执行工作。

`fontManager` 在导入 matplotlib 字体管理模块时已经初始化，不应把显式调用其构造函数当成普通刷新 API。

第二个问题：

```python
CJK_FONT_MISSING = True
```

一旦探测失败，标志被置为 `True`。

如果随后用户补充字体、清除字体名称缓存、重新探测成功，当前成功分支不会将它恢复为 `False`。

于是可能出现：

```text
实际使用 Noto Sans SC
但 CJK_FONT_MISSING 仍为 True
```

第三个问题：当前字体目录访问异常直接 `continue`，无法区分字体缺失和目录访问失败。

### 【改动 1/3】删除手动全局重建，修正函数文档

**旧代码：**

```python
def _find_cjk_font():
    """查找可用的中文字体。

    顺序：① 系统已安装的（fontManager.ttflist）
          ② 程序目录里放的字体文件（自动注册后重查）
    两处都没有才降级成 DejaVu Sans 并打标记，由主窗口提示用户。
    """
    try:
        fontManager.__init__()
    except Exception:
        log.debug("fontManager 初始化异常，继续尝试查找字体。", exc_info=True)

    # v2.3.22：**先注册自带字体再用**。
```

**→ 新代码：**

```python
def _find_cjk_font():
    """查找可用的中文字体。

    先注册程序目录字体，再按候选名称、关键词依次选择；
    均未找到时降级为 DejaVu Sans 并设置缺失标记。
    """
    global CJK_FONT_MISSING

    # fontManager 在导入时已经初始化。不要手动重建全局字体索引，
    # 否则会丢失其他模块通过 addfont 注册的进程内字体。
    # v2.3.22：**先注册自带字体再用**。
```

不改变原有候选名称、关键词、DejaVu 三层回退顺序。

### 【改动 2/3】成功探测后复位缺失标志

**旧代码：**

```python
    name = _pick_from_installed()
    if name:
        if local:
            log.info(f"使用中文字体: {name}（本次已额外加载 {len(local)} 个自带字体）")
        else:
            log.info(f"使用系统中文字体: {name}")
        return name

    global CJK_FONT_MISSING
    CJK_FONT_MISSING = True
```

**→ 新代码：**

```python
    name = _pick_from_installed()
    if name:
        CJK_FONT_MISSING = False
        if local:
            log.info(f"使用中文字体: {name}（本次已额外加载 {len(local)} 个自带字体）")
        else:
            log.info(f"使用系统中文字体: {name}")
        return name

    CJK_FONT_MISSING = True
```

注意：这里需要和改动 1/3 一起应用，确保 `global CJK_FONT_MISSING` 位于函数第一次赋值之前。

### 【改动 3/3】保留本地字体加载和目录读取失败的诊断信息

**旧代码：**

```python
                except Exception as e:
                    log.debug(f"字体加载失败 {fp}: {e}")
        except OSError:
            continue
```

**→ 新代码：**

```python
                except Exception:
                    # 单个字体损坏不应阻止其他候选字体继续注册。
                    log.debug("字体加载失败: %s", fp, exc_info=True)
        except OSError:
            log.debug("无法读取本地字体目录: %s", d, exc_info=True)
            continue
```

这里不建议把每个字体加载失败都提升到 WARNING。

原因是部分机器可能存在多个不可用字体文件，只要最终成功选择可用中文字体，就不应该大量刷屏。

保留：

- 单个字体失败：DEBUG；
- 单个目录访问失败：DEBUG；
- 全部候选失败：WARNING；
- 成功选择字体：INFO。

## 【风险】

移除全局索引重建以后，运行期间新安装到操作系统、但尚未被 matplotlib 索引发现的字体，可能需要重启进程才能被识别。

程序目录的显式 `addfont` 仍然保留，不受该限制。

建议测试：

```python
def test_font_missing_flag_recovers(monkeypatch):
    import plotting.fonts as fonts

    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", False)
    monkeypatch.setattr(fonts, "_register_local_fonts", lambda: [])
    monkeypatch.setattr(fonts, "_pick_from_installed", lambda: None)

    assert fonts._find_cjk_font() == "DejaVu Sans"
    assert fonts.CJK_FONT_MISSING is True

    monkeypatch.setattr(
        fonts,
        "_pick_from_installed",
        lambda: "Noto Sans SC",
    )

    assert fonts._find_cjk_font() == "Noto Sans SC"
    assert fonts.CJK_FONT_MISSING is False
```

再覆盖：

- 自带 Noto Sans SC 与系统 SimHei 同时存在，仍优先 Noto。
- 候选名称全部缺失，但关键词匹配成功。
- 所有字体缺失，降级为 DejaVu Sans 并出现 WARNING。
- 损坏的 `.ttf` 不阻止其他字体加载。
- 不调用 `fontManager.__init__()`。
- `_get_cached_font` 并发情况下仍只执行一次首次探测。

---

# 【PLT-08】日曲线共享降采样索引，避免循环内重复 linspace

**优先级：P2｜风险：低｜文件：`plotting/curves.py`**

## 【为什么】

位置：

- `_downsample`，约 L53–57
- `_draw_curves_core` 日曲线分支，约 L205–245

当前每一条日曲线都会执行：

```python
_downsample(x, load_array[i], thresh)
```

内部又执行：

```python
idx = np.linspace(0,len(x)-1,target,dtype=int)
return x[idx], y[idx]
```

但是同一张图中：

```text
x         完全相同
n_times   完全相同
thresh    完全相同
idx       完全相同
x[idx]    完全相同
```

以一个月 31 天、每分钟 1440 点为例：

| 操作 | 修改前 | 修改后 |
|---|---:|---:|
| 日曲线 `np.linspace` | 31 次 | 1 次 |
| 日曲线 `x[idx]` | 31 次 | 1 次 |
| 日曲线 `y[idx]` | 31 次 | 31 次 |

这不是 O(n²) 算法问题，而是典型的循环不变量没有外提。

此外，无高亮模式下，当前仍调用：

```python
_get_day_type(dates[i], enable_holiday=False)
```

但最终颜色直接来自：

```python
plt.cm.tab10(i % 10)
```

日期类型结果完全没有使用，也可以一并避免计算。

### 【改动 1/4】提取共享采样索引生成逻辑

**旧代码：**

```python
def _downsample(x, y, target=500):
    if len(x)<=target:
        return x,y
    idx = np.linspace(0,len(x)-1,target,dtype=int)
    return x[idx], y[idx]
```

**→ 新代码：**

```python
def _downsample_indices(n, target):
    """生成等距采样索引；无需采样时返回 None。"""
    if n <= target:
        return None
    return np.linspace(0, n - 1, target, dtype=int)


def _downsample(x, y, target=500):
    idx = _downsample_indices(len(x), target)
    if idx is None:
        return x, y
    return x[idx], y[idx]
```

原函数签名及返回协议不变。

不改变 `np.linspace` 算法，不引入 LTTB、分桶最大最小值等可能改变曲线形态的新采样策略。

### 【改动 2/4】日曲线循环前构建共享索引及 X 坐标

**旧代码：**

```python
    # 日负荷曲线
    if show_daily:
        too_many = n_dates > max_legend_dates and highlight_mode not in ('grouped', 'none')
        if highlight_mode == 'grouped':
            for i in range(n_dates):
                day_type = _get_day_type(dates[i], enable_holiday=_is_holiday_available())
```

**→ 新代码：**

```python
    # 日负荷曲线：同一张图共享采样位置与 X 坐标。
    if show_daily:
        daily_idx = _downsample_indices(n_times, thresh)
        daily_x = x if daily_idx is None else x[daily_idx]
        too_many = n_dates > max_legend_dates and highlight_mode not in ('grouped', 'none')
        if highlight_mode == 'grouped':
            holiday_available = _is_holiday_available()
            for i in range(n_dates):
                day_type = _get_day_type(dates[i], enable_holiday=holiday_available)
```

将 `_is_holiday_available()` 同样移到循环外。

### 【改动 3/4】分组模式复用采样结果，普通模式跳过无用日期计算

**旧代码：**

```python
                xp, yp = (_downsample(x, load_array[i], thresh) if n_times > thresh else (x, load_array[i]))
                ax.plot(xp, yp, color=color, alpha=0.6, lw=lw, zorder=10, label='_nolegend_')
        else:
            for i in range(n_dates):
                day_type = _get_day_type(dates[i], enable_holiday=(highlight_mode == 'holiday'))
                if highlight_mode != 'none':
```

**→ 新代码：**

```python
                daily_y = load_array[i]
                if daily_idx is not None:
                    daily_y = daily_y[daily_idx]
                ax.plot(daily_x, daily_y, color=color, alpha=0.6, lw=lw, zorder=10, label='_nolegend_')
        else:
            for i in range(n_dates):
                if highlight_mode != 'none':
                    day_type = _get_day_type(dates[i], enable_holiday=(highlight_mode == 'holiday'))
```

注意：这里保留后续原有 `if day_type == 'holiday':` 等代码，不需要再修改其缩进。

### 【改动 4/4】普通模式同样复用共享索引

**旧代码：**

```python
                xp, yp = (_downsample(x, load_array[i], thresh) if n_times > thresh else (x, load_array[i]))
                ax.plot(xp, yp, label=label, color=color, alpha=0.75, lw=lw, zorder=10)
```

**→ 新代码：**

```python
                daily_y = load_array[i]
                if daily_idx is not None:
                    daily_y = daily_y[daily_idx]
                ax.plot(daily_x, daily_y, label=label, color=color, alpha=0.75, lw=lw, zorder=10)
```

### 为什么不直接一次性处理全部日期？

可以写成：

```python
sampled_load = load_array[:, daily_idx]
```

这样代码更短，但会一次性创建完整采样矩阵。

当前方案仅缓存：

```text
daily_idx：500 个整数
daily_x：500 个坐标
```

每次处理一行负荷数据，对内存峰值更友好，也更接近原始实现。

## 【风险】

重点是确保图片对拍不变化。

建议测试：

```python
@pytest.mark.parametrize("n", [2, 24, 96, 499, 500, 501, 1440, 86400])
def test_downsample_matches_original(n):
    x = np.arange(n)
    y = np.sin(x / 10.0)

    actual_x, actual_y = _downsample(x, y, 500)

    if n <= 500:
        assert actual_x is x
        assert actual_y is y
    else:
        expected_idx = np.linspace(0, n - 1, 500, dtype=int)

        np.testing.assert_array_equal(actual_x, x[expected_idx])
        np.testing.assert_array_equal(actual_y, y[expected_idx])
```

另外对 `_draw_curves_core` 做数据级对拍：

```python
for i, line in enumerate(ax.lines[:n_dates]):
    np.testing.assert_array_equal(
        line.get_xdata(),
        expected_x,
    )
    np.testing.assert_array_equal(
        line.get_ydata(),
        expected_y[i],
    )
```

覆盖：

- `highlight_mode='none'`
- `highlight_mode='grouped'`
- `highlight_mode='weekend'`
- `highlight_mode='holiday'`
- `n_times=500`
- `n_times=501`
- 31 天 × 1440 点
- 原始矩阵含 NaN
- 输入矩阵未被修改

---

# 二、`plotting/__init__.py` 审查结论

**不修改。**

当前内容：

```python
from __future__ import annotations

__all__ = ["fonts", "naming", "curves"]
```

符合本轮限制。

特别不建议为了方便使用而引入：

```python
from .curves import _draw_curves_core
from .fonts import _setup_font
```

因为这将使普通的：

```python
import plotting
```

间接触发：

- matplotlib 初始化；
- Agg 后端设置；
- pyplot 加载；
- 字体管理器初始化；
- core 模块导入。

现有包级轻量导出设计是合理的。

---

# 三、建议保留、不在本轮贸然修改的实现

以下几项虽然也存在优化空间，但当前源码不足以证明修改后能保持现有协议，因此不纳入上述 8 项。

| 实现 | 为什么本轮不改 |
|---|---|
| `matplotlib.use("Agg")` | 已明确解决服务端线程及无界面后端问题 |
| `gc.collect()` 每图调用 | 可能影响批量性能，但需先测长时间任务 RSS、Figure 回收及吞吐量 |
| `np.linspace` 等距降采样 | 可能遗漏瞬时尖峰，但替换算法会改变历史曲线及对拍结果 |
| `plt.rc_context` | matplotlib 全局状态仍有线程安全问题，需要结合外层线程池、进程池架构判断 |
| `np.polyfit` 退化输入 | 当前核心绘图 X 坐标来自 `np.arange`，正常路径不会出现重复 X；直接调用的退化输入需先定义拟合失败协议 |
| `_get_cached_font` 双重检查锁 | 当前首次探测已有互斥保护，没有必要引入新缓存框架 |
| `O_CREAT \| O_EXCL` 原子占位 | 现有跨进程防覆盖逻辑正确，不应退回 exists 判断 |
| `parse_title_template` 顺序替换 | 存在占位符二次展开可能，但是否允许嵌套替换属于模板协议，需要先核查既有调用方 |
| `generate_filename` 的 `ext` 参数 | 当前调用路径采用默认 `.png`；若允许外部输入扩展名，应另行定义合法扩展名协议 |

尤其是 `gc.collect()`，不建议仅凭静态阅读就删除。绘图库长时间批处理的内存增长与短基准测试的吞吐量，很可能给出不同结论。

---

# 四、推荐回归验证矩阵

## 1. 单元测试

| 测试组 | 核心断言 | 对应改动 |
|---|---|---|
| `test_smooth_preserves_length` | 奇偶窗口长度始终正确 | PLT-01 |
| `test_moving_average_fit_length` | 2–24 点均可生成移动平均 | PLT-01 |
| `test_sanitize_windows_names` | 单扩展名、多扩展名、特殊设备名 | PLT-02 |
| `test_sanitize_length_bound` | 长度、尾点、短长度边界 | PLT-02 |
| `test_worker_mkdir_failure` | 错误不逃逸 worker | PLT-03 |
| `test_plot_relative_filename` | 当前目录保存成功 | PLT-03 |
| `test_worker_cleanup_failure` | 清理失败保留 warning | PLT-03 |
| `test_finite_column_mean_without_warning` | 全 NaN、Inf 不污染统计 | PLT-04 |
| `test_plot_mean_computed_once` | 平均和拟合共享统计 | PLT-04 |
| `test_time_label_array_mismatch` | NumPy、Series 长度不一致 | PLT-05 |
| `test_date_label_validation` | 日期不足明确报错 | PLT-05 |
| `test_plotting_exports_are_valid` | 模块导出合法 | PLT-06 |
| `test_font_missing_flag_recovers` | 字体恢复后状态复位 | PLT-07 |
| `test_font_manager_not_reinitialized` | 无全局字体索引重建 | PLT-07 |
| `test_downsample_matches_original` | 采样结果逐元素一致 | PLT-08 |

## 2. 图像对拍

建议至少保留以下组合：

| 场景 | 预期 |
|---|---|
| 31 天 × 96 点，默认配置 | 图像一致 |
| 31 天 × 1440 点，普通模式 | 图像一致 |
| 31 天 × 1440 点，节假日分组 | 图像一致 |
| 24 点，自定义标签 | 图像一致 |
| 25 点，自动整点标签 | 图像一致 |
| 96 点，移动平均窗口 5 | 图像一致 |
| 96 点，深色主题 | 图像一致 |
| 96 点，跨夜充放电时段 | 图例及背景一致 |
| 仅充电、无放电时段 | 不出现放电图例 |
| 16 点，移动平均窗口 4 | 从失败变为成功 |
| 全 NaN 列 | 无空切片告警 |
| 含 Inf 数据 | 不生成无穷最大需量线 |

对于 PLT-04，浮点累加精度变化应优先比较 `Axes` 的数据和业务结果，再判断是否存在实际像素差异，不建议直接通过放宽所有图像对拍阈值来消除失败。

## 3. 仓库级校验

```bash
python tools/check_layering.py
python -m pytest -q
```

随后按仓库现有入口执行：

- 全部 1349 条 pytest 基线及新增测试；
- 9 个第一组 e2e 场景；
- 8 个第二组 e2e 场景；
- 图像、文件名及批量输出对拍；
- Windows 实际写盘验证；
- 多进程同名文件及取消任务验证。

---

# 五、推荐提交顺序

建议拆成 5 个小提交，方便 `git bisect` 和单项回滚。

| 提交 | 包含改动 | 建议 commit message |
|---|---|---|
| 1 | PLT-06 | `fix(plotting): correct malformed fonts __all__` |
| 2 | PLT-01、PLT-05 | `fix(plotting): preserve smoothing length and validate curve labels` |
| 3 | PLT-02、PLT-03 | `fix(plotting): harden Windows names and worker output handling` |
| 4 | PLT-04 | `fix(plotting): reuse finite-value statistics across averages and fits` |
| 5 | PLT-07、PLT-08 | `perf(plotting): reuse font registry and daily sampling indices` |

---

**最终建议：优先合入 PLT-01、PLT-03、PLT-06。** 这三项都有明确的可复现错误，修改范围小，几乎不影响正常输入的绘图结果。PLT-02 随后进行 Windows 文件名对拍，PLT-04 单独验证统计精度，最后再合入字体和降采样优化。

本轮无需重写 `_draw_curves_core`，也无需引入新的绘图抽象层，即可解决主要正确性问题并减少实际重复工作。