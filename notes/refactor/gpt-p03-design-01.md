## 推荐：P0-3 首批接 K4 + K5，其余 K 明确延期

不建议只做可达性清单——你已经把清单核实得足够清楚了。P0-3 的目标应是**打通真实消费链，而不是让 Conventions 对象流遍所有层**。

### 改动点

1. **配置入口**：`ui_logic.defaults()` 加 `conventions: {}`，确认 `validated_settings`、读写回环能保留嵌套配置。
2. **快照**：AppBridge 在每次任务启动时 `resolve_conventions(self._cfg)`，任务内复用同一份不可变快照，不做进程级缓存。
3. **K5**：在 dialog answer 和 auto_mapping 两条路径的最终 mapping 上复用一个注入 helper，不改 provider/ultra_ingest 签名。
4. **K4**：给 `preview_demand` → `_demand` 增加可选 policy 参数，最终传给 `DemandConfig`。只透传消费点需要的字段，不改整个 `build_app_services`。
5. **暂缓**：K8 保持原 form 链；K2、K1/K7/K9/K10 等待真实消费入口。不急着把完整快照写入 result/测算参数，避免记录成“已生效口径”。

### K5 注入规则

```python
def with_conventions(mapping, conv):
    m = dict(mapping)
    if conv.midnight_24_belongs_to != "auto":
        m.setdefault("midnight_24_belongs_to",
                     conv.midnight_24_belongs_to)
    return m
```

默认 auto 不写键，完全沿用旧行为；显式配置才补键；已有 mapping 值优先（包括已有 auto）。

### 完成判据

- 空配置：原回归通过，K4 保持旧 `None` 语义，K5 mapping 不新增键。
- 修改 workbench.json，经真实 AppBridge 入口，用跨月 24:00 样本验证月份归属变化，用可区分策略的负荷样本验证最大需量数值变化。
- 断言实际结果，不只断言参数传递。

### 风险

重点核实 `Conventions.demand_policy` 默认值是否等价于旧 `None`；若不等价，未配置时必须保留旧路径。K5 注意自动映射不能漏接。

## 备选：只接 K5

若 K4 默认语义尚未厘清，先做上述配置、快照、K5 双入口注入，以跨月结果变化验收。风险是仅证明导入口径链打通，计算策略链仍待补。

**我的建议：优先双接；若 K4 存在兼容性疑点，就拆 P0-3a（K5）/ P0-3b（K4），不要为凑齐所有 K 扩大重构。**