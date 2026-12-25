### A. EXT_CONFIG：先补配置入口，不默认激活扩展

建议在 `pro_max/analysis/extensions.py` 定义 `DEFAULT_EXT_CONFIG`，内容照搬 Ultra 的四个子配置，补上 C 的两个口径键。**不要 import Ultra，也不要在模块加载时自动 bind_source。**

给 `_shared.source()` 增加可选的 `default` 参数（用 sentinel 区分未传；未传仍抛原异常）。L732 改为：

```python
cfg = source("EXT_CONFIG", default=None) if config is None else config
if cfg is None:
    return {}
```

`engineer.py:248` 改为：

```python
ext = extension(raw, report)
if ext:
    report["extensions"] = ext
```

需要启用时，在启动绑定处显式 `bind_source(EXT_CONFIG=DEFAULT_EXT_CONFIG)`。未绑定时仍无 extensions，保持当前主链对拍；绑定后属于恢复扩展功能，会改变报告，建议单独提交。注意不能用 `cfg={}` 代替提前返回，L826 的 `sequential_plan` 没有 enabled 门控。

### B. K6：接 L768 后，用 SOC 增量估算电池侧能量

不改两个公共雨流函数，也不改 `_rainflow_cycle_count`。在 `_run_extensions` 内，旧雨流结果组装后追加：

```python
from algorithms.battery import compute_cycles

rc = cfg["rainflow"]
metric = rc.get("cycle_metric", "efc")
basis = rc.get("efc_capacity_basis", "rated")
low, high = soc_limits()
usable = capacity_kwh * (high - low)

delta = np.diff(soc_seq)
chg = float(delta.clip(min=0).sum() * capacity_kwh)
dis = float((-delta).clip(min=0).sum() * capacity_kwh)

results["rainflow"]["k6"] = {
    "value": compute_cycles(
        chg, dis, capacity_kwh, metric, basis, usable
    ),
    "cycle_metric": metric,
    "efc_capacity_basis": basis,
    "charge_kwh": chg,
    "discharge_kwh": dis,
    "source": "simulated_soc_delta",
}
```

可以这样估算，但这是**模拟电池侧净能量变化，不是电表侧实际充放电量**，不再乘除效率。L726 记录的是动作后 SOC，`diff` 会漏首步；最小版明确按相邻观测点统计。L760 模拟异常时设 `soc_valid=False`（进入 try 前置 True），跳过 K6，不能拿兜底直线算指标。短序列、非有限值、非正容量同样跳过 K6，不影响旧雨流。

### C. 配置：沿用 rainflow 子字典

```python
"rainflow": {
    "enabled": True,
    "cycle_metric": "efc",
    "efc_capacity_basis": "rated",
},
```

不加 `_run_extensions` 新参数。旧显式 config 通过 `.get` 自动兼容；usable 基数取模拟所用 SOC 窗口对应容量。非法枚举沿用 helper 校验，建议局部捕获 `ValueError` 并记录 warning，避免整个扩展丢失。

### D. 两种结果并列，禁止互相覆盖

会不同。例 `soc=[0.8,0.2,0.4]`，rated 下旧雨流为 `0.40`，K6 efc 为 `0.60`，cycles 为 `0.20`。此外还有阈值、雨流闭合、舍入差异。

保留 `equivalent_full_cycles`、`total_throughput_kwh` 和 L811 退化输入不动。HTML 在旧雨流展示块**外**独立判断 `rf.get("k6")`，展示“放电等效循环（SOC估算）”或“配对能量循环（SOC估算）”，注明容量基数。避免旧雨流为零时漏展示 K6。

### E. 测试判据

- **默认回归**：未绑定、config=None 不抛异常，主报告仍无 extensions；原对拍不变。
- **显式配置**：旧雨流全部原字段逐项相等，退化结果不变，仅新增 k6。
- **口径矩阵**：上述轨迹验证 `0.60/0.20`；usable=额定×0.8 时验证 `0.75/0.25`，用 `pytest.approx`。
- **边界**：纯充、纯放、平坦、微幅波动、模拟失败、非法配置；确认不污染旧指标。
- **主链验收**：显式绑定后通过 engineer 生成报告，断言 `extensions.rainflow.k6.value` 存在且 HTML 可见。

**建议拆两单：K6-1 修配置入口及默认回归；K6-2 接指标、展示及显式启用验收。**