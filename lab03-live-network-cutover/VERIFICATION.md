# Lab 03 现网割接实施检查单与验证报告

> **变更单号**：`CHG-ENSP-LAB03-001`  
> **变更窗口**：模拟凌晨业务低峰期（预留 30 分钟实施 + 15 分钟回退窗口）  
> **变更目标**：单核心静态路由老网 → 双核心 VRRP + OSPF 高可用新网（出口 `GW-EXIT` 保持不变，以 `LoopBack1` 模拟业务服，可选 `BFD`）  
> **归档说明**：当前为待实操状态；实操完成后，在此文档补充实测中断窗口、`PC-BIZ` 长 Ping 关键跳号节选，以及 `scripts/diff_baseline.py` 生成的 `cutover_diff_report.md` 关键对比结论。

---

## 1. 割接前检查（Pre-Cutover Check）

| 序号 | 检查项 | 核验命令 / 工具 | 预期结果 | 执行人确认 |
| :--- | :--- | :--- | :--- | :---: |
| **P-01** | 全网 5 台设备 SSH 连通与基线快照 | `python scripts/backup_and_baseline.py --phase pre-cutover` | 经 `ACC-SW1 GE1/0/2` (`ensp-cloud`) 与 `GE1/0/6` (`GW-EXIT` 带外口) 成功采集 5 台设备，无超时报错 | `[ ]` |
| **P-02** | 业务长 Ping 基线开启 | `PC-BIZ`: `ping 172.20.100.10 -t` | 连续 0 丢包，RTT 稳定 | `[ ]` |
| **P-03** | 旁路新双核与出口 OSPF 预检查 | `NEW-CORE1/2`, `GW-EXIT`: `display ospf peer brief` | 新建设备间邻居均为 `Full`；`GW-EXIT LoopBack1` 已配 `ospf network-type p2p` | `[ ]` |
| **P-04** | 确认未提前冲突且回程锁死老路径 | `NEW-CORE1/2`: `display ip interface brief`；`GW-EXIT`: `display ip routing-table 10.20.10.0` | 新核心 `Vlanif10` 处于 `down`；`GW-EXIT` 优选 `Static (Pre 5)` 指向 `10.20.255.1` | `[ ]` |
| **P-05** | 回退命令脚本准备就绪 | 文本编辑器预先备好回退命令块 | 确认触发红线后可直接复制执行 | `[ ]` |

---

## 2. 割接实施步骤记录（In-Cutover Execution）

| 步骤 | 操作对象 | 关键变更动作 | 开始时间 | 结束时间 | 状态 / 备注 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Step 1** | `ACC-SW1` | `undo shutdown GE1/0/4`、`GE1/0/5`，确认 `display stp brief` 收敛 | `[ : ]` | `[ : ]` | `[ ]` |
| **Step 2** | `OLD-CORE` / `NEW-CORE1/2` | `OLD-CORE` `shutdown Vlanif10`；`NEW-CORE1/2` `undo shutdown Vlanif10` 启用 VRRP VIP `.254` | `[ : ]` | `[ : ]` | `[ ] 实测丢包: __` |
| **Step 3** | `GW-EXIT` | `undo ip route-static 10.20.10.0 24 10.20.255.1 preference 5`，回程平滑切入 OSPF ECMP | `[ : ]` | `[ : ]` | `[ ] 实测丢包: __` |
| **Step 4** | `PC-BIZ` | 观察连续 Ping `172.20.100.10` 恢复情况，核验端到端时延 | `[ : ]` | `[ : ]` | `[ ] 中断总时长: __ 秒` |

---

## 3. 割接后核验与基线 Diff（Post-Cutover Verification）

| 序号 | 核验项 | 核验命令 / 工具 | 预期结果 | 确认 |
| :--- | :--- | :--- | :--- | :---: |
| **V-01** | 自动化快照与 Diff 比对 | `python scripts/backup_and_baseline.py --phase post-cutover` + `diff_baseline.py` | 生成 `cutover_diff_report.md`，`GW-EXIT` 回程路由由 `Static(5)` 切为 `OSPF(10)` ECMP，业务零缺失 | `[ ]` |
| **V-02** | 新核心 VRRP 主备状态 | `NEW-CORE1/2`: `display vrrp brief` | `NEW-CORE1` 为 `Master`，`NEW-CORE2` 为 `Backup` | `[ ]` |
| **V-03** | 核心上行链路冗余验证 | `shutdown` `NEW-CORE1` `GE1/0/10`，观察 `PC-BIZ` 长 Ping | VRRP Track 减 2 让主，业务经 `NEW-CORE2` 自动接管 | `[ ]` |
| **V-04** | 老核心安全退网 | `ACC-SW1` `shutdown GE1/0/3` 后关闭 `OLD-CORE` 电源并复测业务 | 业务无任何抖动，确认已彻底脱离老核心依赖 | `[ ]` |

> **实测证据归档位（待实操回填）**：完成后在此补充 `cutover_diff_report.md` 关键对比结论（如 `GW-EXIT` 路由切换前后、`NEW-CORE1/2` VRRP/OSPF 状态与 `PC-BIZ` 长 Ping 跳号节选）。

---

## 4. 回退演练记录（Rollback Drill）

> **要求**：即使割接一次成功，也建议在测试拓扑里专门完成一次回退演练并记录真实恢复耗时，以验证回退预案的可执行性。

- **模拟触发条件**：`[例如：模拟 Step 3 切流后策略误配导致业务断流]`
- **回退开始时间**：`[ : ]` → **业务恢复时间**：`[ : ]`（回退总耗时：`[ X 分 X 秒 ]`）
- **回退操作顺序**：`NEW-CORE1/2` `shutdown Vlanif10` → `OLD-CORE` `undo shutdown Vlanif10` → `GW-EXIT` 恢复 `preference 5` 静态路由 → `ACC-SW1` `shutdown GE1/0/4-5`
- **回退验证结果**：`OLD-CORE` 重新接管 `10.20.10.254` 网关，`PC-BIZ` 到 `172.20.100.10`（`GW-EXIT LoopBack1`）恢复 0 丢包。
