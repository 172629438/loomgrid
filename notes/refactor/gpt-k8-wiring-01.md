### A. 接哪里：只接 billing，四处物理约束另案

**K8 的主链接点是 `preview_model.make_billing()`，不是 `result()`。** 在容量写入 `GroupSettings` 之前统一折算为 kW，保持内部数据契约 `{"type":"capacity","value": <kW>}` 不变。

`result()`、runner、render_worker 全部不动。尤其不能只在 `result()` 构造 `billing_dict` 时折算，因为 runner 优先读取 `per_group_billing`，自定义组会绕过折算。

四处 transformer 折算属于设备物理约束，不属于容量线输入口径。建议独立为 **K8b｜变压器折算收口**，不作为 K8 验收前提。

### B. billing 怎么接：参数层先行，不改 UI schema

`preview_model.py` 导入 `services.capacity.resolve_capacity_kw`，修改：

```python
def make_billing(
    value=None,
    *,
    capacity_basis="active_kw",
    transformer_kva=None,
    power_factor=0.9,
):
    active = capacity_basis == "active_kw"

    kw = resolve_capacity_kw(
        capacity_basis=capacity_basis,
        capacity_kw=capacity_value(value) if active else None,
        transformer_kva=transformer_kva,
        power_factor=power_factor,
    )

    if kw is None:
        raise ValueError("请提供变压器容量(kVA)")

    return {
        "type": "capacity",
        "value": kw if active else capacity_value(kw),
    }
```

默认路径仍先执行原 `capacity_value()`，保留原校验、范围及舍入语义；kVA 路径折算后再校验、舍入，避免提前损失精度。

在实际调用 `make_billing` 的 bill 动作入口（若位于 `GroupSettings.apply`，就在该处分支）增加同名 keyword-only 参数并透传，其他动作不处理。

```python
make_billing(900)  # 原调用不变
make_billing(
    capacity_basis="transformer_kva",
    transformer_kva=1000,
    power_factor=0.9,
)
```

**本轮不新增 form 字段。** 程序调用方可指定口径，现有 GUI 用户仍只能输入 kW。验收标注“参数层主链已接，UI 未开放”，不把它描述成用户端已支持切换。缺失 kVA 不静默回退到 kW，也不解释为零。

### C. 四处 transformer 折算：可收口，但保留各自因数来源

K8b 可统一替换乘法表达式：

```python
limit_kw = resolve_capacity_kw(
    capacity_basis="transformer_kva",
    transformer_kva=transformer,
    power_factor=pf,
)
```

| 位置 | pf 来源 | 保留逻辑 |
|---|---|---|
| engineer:501 | `api.XFMR_POWER_FACTOR` | 原限功率及 round |
| engineer:689 | `api.XFMR_POWER_FACTOR` | `power > limit_kw * 1.05` |
| optimizer:545 | 显式 `0.9` | 原净负荷扣减 |
| professional:501 | `factor` | `min(rated, limit_kw)` |

professional 必须保留原检查：

```python
factor = self.services.transformer_power_factor
if factor is None:
    raise ServiceUnavailable("尚未接入变压器功率因数")
```

检查通过后再调用 helper。不能用 `factor or 0.9`。四处原条件守卫不改，不引入 `capacity_value()` 的舍入。普通数值输入下等价，但 helper 强制转 float，不能无条件宣称所有数值类型完全等价。

### D. 测试判据

- **默认回归**：原 `make_billing` 的正常值、字符串、小数、零、越界、非法输入行为不变；原 preview/pipeline 测试全绿。
- **等价性**：`1000 kVA × 0.9 == 900 kW`，完整 billing 字典相等；另测 `0.8 → 800`，防止写死因数。
- **主链集成**：分别覆盖全局容量、自定义组覆盖、未覆盖组继承；断言 `result()` 两个 dict 及 runner 最终 task 中对应值均为 900，而非 810。
- **异常**：非法 basis、缺失 kVA、折算后超界均拒绝；零值沿用原渲染行为。
- **K8b 独立回归**：限功率、风险阈值、优化约束、rated_power 前后等价；professional 缺因数仍抛原异常。

**最终建议：本轮只提交 K8 billing 参数层及集成测试，K8b 和 UI 分开提交。** 当前代码能验证的是容量线配置及绘图输入等价，不应将其扩大为实际电费账单金额等价。