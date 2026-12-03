# Lab 03 现网割接实施与回退检查单（Cutover Checklist）

> **变更单号**：`CHG-ENSP-LAB03-001`  
> **变更窗口**：模拟凌晨业务低峰期（预留 30 分钟实施 + 15 分钟回退窗口）  
> **变更目标**：单核心/单出口老网 → 双核心 VRRP + OSPF/BFD 双出口高可用新网

---

## 1. 割接前检查（Pre-Cutover Check）

| 序号 | 检查项 | 核验命令 / 工具 | 预期结果 | 执行人确认 |
| :--- | :--- | :--- | :--- | :--- |
| P-01 | 全网老设备配置备份与基线快照 | `python scripts/backup_and_baseline.py --phase pre-cutover` | `configs/` 与 `baselines/` 生成成功，无超时报错 | `[ ]` |
| P-02 | 业务长 Ping 基线开启 | `PC-BIZ`: `ping 172.20.100.10 -t` | 连续 0 丢包，RTT 稳定 | `[ ]` |
| P-03 | 旁路新设备 OSPF + BFD 预检查 | `NEW-CORE1/2`, `NEW-GW1/2`: `display ospf peer brief` & `display bfd session all` | 新建设备间邻居均为 `Full`，BFD 为 `Up` | `[ ]` |
| P-04 | 确认未提前冲突释放 `.254` 网关 | `NEW-CORE1/2`: `display ip interface brief` | 新核心尚未宣告 `.254` VIP 冲突 | `[ ]` |
| P-05 | 回退命令脚本准备就绪 | 文本编辑器预先备好回退命令块 | 确认触发红线后可直接复制执行 | `[ ]` |

---

## 2. 割接实施步骤记录（In-Cutover Execution）

| 步骤 | 操作对象 | 关键变更动作 | 开始时间 | 结束时间 | 状态 / 备注 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Step 1** | `ACC-SW1` | 放通连往 `NEW-CORE1/2` 上行 Trunk 口，确认 `display stp brief` 收敛 | `[ : ]` | `[ : ]` | `[ ]` |
| **Step 2** | `OLD-CORE` / `NEW-CORE1/2` | `OLD-CORE` 执行 `shutdown Vlanif10`；`NEW-CORE1/2` 启用 VRRP VIP `10.20.10.254` | `[ : ]` | `[ : ]` | `[ ] 实测丢包: __` |
| **Step 3** | `NEW-GW1/2` / `PEER-DC` | 切换路由优先级至新出口 OSPF 动态路径，撤销老静态路由 | `[ : ]` | `[ : ]` | `[ ] 实测丢包: __` |
| **Step 4** | `PC-BIZ` | 观察连续 Ping 恢复情况，测试新网跨核心及双出口主备切换 | `[ : ]` | `[ : ]` | `[ ] 中断总时长: __ 秒` |

---

## 3. 割接后核验（Post-Cutover Verification）

| 序号 | 核验项 | 核验命令 / 工具 | 预期结果 | 确认 |
| :--- | :--- | :--- | :--- | :--- |
| V-01 | 自动化快照与 Diff 比对 | `python scripts/backup_and_baseline.py --phase post-cutover` + `diff_baseline.py` | 生成 `cutover_diff_report.md`，关键业务路由条目零缺失 | `[ ]` |
| V-02 | 新核心 VRRP 主备状态 | `NEW-CORE1/2`: `display vrrp brief` | `NEW-CORE1` 为 `Master`，`NEW-CORE2` 为 `Backup` | `[ ]` |
| V-03 | 双出口链路冗余裕度验证 | `shutdown` `NEW-GW1` 上行口，观察 `PC-BIZ` 长 Ping | 业务经 `NEW-GW2` 自动接管，秒级收敛 | `[ ]` |
| V-04 | 老旧设备安全退网 | 关闭 `OLD-CORE`、`OLD-GW` 电源后再次验证业务 | 业务无任何抖动，确认已彻底脱离老网依赖 | `[ ]` |

---

## 4. 回退演练记录（Rollback Drill）

> **要求**：即使割接一次成功，也建议在测试拓扑里专门完成一次回退演练并记录真实恢复耗时，以验证回退预案的可执行性。

- **模拟触发条件**：`[例如：模拟 Step 3 切换后策略误配导致业务断流]`
- **回退开始时间**：`[ : ]` → **业务恢复时间**：`[ : ]`（回退总耗时：`[ X 分 X 秒 ]`）
- **回退验证结果**：`OLD-CORE` 重新接管 `10.20.10.254` 网关，`PC-BIZ` 到 `SRV-DC` 恢复 0 丢包。
