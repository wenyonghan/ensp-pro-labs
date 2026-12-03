# Lab 03：企业现网平滑割接与改造实战

> **实验定位**：集成交付与企业运维标准流程——现网不停业务平滑割接演练  
> **设备规模**：并发最多 7~8 台网络设备（`ensp-lsw`、`ensp-ar`）+ 2 台业务主机 + `ensp-cloud`（用于 Python 自动化采集）  
> **核心技术**：`现网割接 SOP` · `旁路预搭` · `VRRP 优先级/路由优先级可控切流` · `Python 自动基线 Diff` · `5 分钟快速回退`

---

## 1. 改造背景与工程痛点

在企业真实运维与系统集成交付中，极少有机会“从零新建一张网”，绝大多数项目都是在**业务持续运行的前提下改造单点老旧网络**。本实验模拟如下真实割接场景：

- **老网痛点（Pre-Cutover）**：
  - 仅 1 台老核心交换机 `OLD-CORE` 承担全部终端网关与 VLAN 间路由，存在严重单点故障；
  - 仅 1 台老出口路由器 `OLD-GW` 走静态路由连接对端业务中心 `PEER-DC`，无法自动倒换；
  - 接入交换机 `ACC-SW1` 单上行接老核心。
- **新网目标（Post-Cutover）**：
  - 平滑演进为 **`NEW-CORE1` + `NEW-CORE2` 双核心（MSTP + VRRP + OSPF + BFD）+ 双出口（`NEW-GW1` / `NEW-GW2`）** 高可用架构；
  - 在割接窗口内保持客户端 `PC-BIZ` 与对端服务器 `SRV-DC` 业务最大程度连续（目标中断窗口 < 10 秒），并通过 Python 脚本自动化核验割接前后状态一致性。

---

## 2. 割接前后架构对比图

### 2.1 改造前（Pre-Cutover：单点静态路由老网）

![Lab 03 改造前现网拓扑](./topology/cutover-before.svg)

### 2.2 改造后（Post-Cutover：双核心 + 双出口高可用新网）

![Lab 03 改造后高可用新网拓扑](./topology/cutover-after.svg)

> **18 GB 内存资源控制说明**：在 Phase 1 旁路预搭阶段，老设备（`OLD-CORE`、`OLD-GW`）与新设备（`NEW-CORE1/2`、`NEW-GW1/2`）共存在同一画布时总网络设备为 8 台（`ACC-SW1`、`OLD-CORE`、`OLD-GW`、`NEW-CORE1`、`NEW-CORE2`、`NEW-GW1`、`NEW-GW2`、`PEER-DC`），全部采用轻量的 `ensp-lsw` 与 `ensp-ar`；Phase 3 确认业务稳定后立即关闭 `OLD-CORE`、`OLD-GW` 释放内存。

---

## 3. IP 与过渡迁移规划

| 网段 / 角色 | 老网现网地址 | 割接过渡期策略（旁路预搭） | 割接后最终状态 |
| :--- | :--- | :--- | :--- |
| 业务网段 `VLAN 10` | `10.20.10.0/24`<br/>网关 `OLD-CORE`: `.254` | `NEW-CORE1` 配 `.251`、`NEW-CORE2` 配 `.252`，VRRP VRID 10 先设为**低优先级（80/70）** 或暂不启用 VIP 避免 IP 冲突 | 撤销 `OLD-CORE` VLANIF10，启用 `NEW-CORE1/2` VRRP VIP `.254`（Pri `120/100`）接管网关 |
| 新核心互联 `VLAN 800` | 无 | 提前配置 `10.20.255.8/30` 并调通 OSPF + BFD | 正式承载东西向及备路流量 |
| 老核心 ↔ 老出口 | `10.20.255.0/30` | 保持老链路正常转发业务 | 割接完成并观察稳定后下线 |
| 新核心 ↔ 新出口 | 无 | `10.20.255.16/30`、`10.20.255.20/30` 预搭完成（`PEER-DC` 侧新链 OSPF Cost/静默或路由策略暂时设为低优选） | 放开新链路由优选，业务自动平滑切换至 `NEW-GW1/2` |
| 管理网段 `VLAN 99` | `10.20.99.0/24` | 通过 `ensp-cloud` 桥接至本地宿主机，保证 Python 脚本可同时 SSH 访问新老设备 | 持续纳管新设备 |

---

## 4. 五阶段标准割接作业程序（Live Cutover SOP）

### Phase 0：割接前基线固化（Pre-Cutover Baseline）
1. 在 `PC-BIZ` 开启连续长 Ping 监控对端业务：`ping 172.20.100.10 -t`。
2. 使用 [scripts/backup_and_baseline.py](../scripts/backup_and_baseline.py) 采集现网配置与基线快照：
   ```powershell
   python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase pre-cutover
   ```
3. 记录关键指标：当前网关 ARP 表、核心路由表条目数、端到端平均时延。

### Phase 1：旁路新架构预搭（Side-by-Side Pre-Staging，业务零影响）
1. 启动 `NEW-CORE1/2` 与 `NEW-GW1/2`，完成接口、Eth-Trunk、MSTP、OSPF+BFD 及管理 SSH 基础配置（暂不启用与老网冲突的 `.254` 网关 IP）。
2. 完成 `NEW-CORE1/2` 与 `ACC-SW1` 之间的备用链路物理连线，先保持接入侧端口 `shutdown` 或 STP 次优，确保老路径 100% 稳定。
3. 验证新核心与新出口、`PEER-DC` 之间的 OSPF + BFD 邻居全部达到 `Full / Up`（此时通过调节优先级保证业务回程仍走老出口 `OLD-GW`）。

### Phase 2：可控流量迁移（Controlled Cutover Window）
按“**先接通二层上行 → 再切换三层网关 → 最后切换出口路由**”的顺序执行：
1. 在 `ACC-SW1` 放开连往 `NEW-CORE1/2` 的 Trunk 端口，确认 `MSTP` 收敛无环；
2. 在 `OLD-CORE` 上 `shutdown Vlanif10`（释放 `.254`），同时在 `NEW-CORE1/2` 启用 `Vlanif10` VRRP VIP `10.20.10.254` 并发送免费 ARP（或调整事先预配好的低优先级 VRRP 抢占升主）；
3. 提升 `NEW-GW1/2` 到 `PEER-DC` 的路由优先级（或撤销老静态路由），观察 `PC-BIZ` 长 Ping 丢包数（实测目标：仅丢 1~3 个包后自动恢复）。

### Phase 3：割接后自动化核验与老网退网（Post-Cutover Verification）
1. 运行脚本采集割接后状态并生成 Diff 报告：
   ```powershell
   python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase post-cutover
   python scripts/diff_baseline.py --before scripts/output/pre-cutover --after scripts/output/post-cutover --report lab03-live-network-cutover/verification/cutover_diff_report.md
   ```
2. 审阅 `cutover_diff_report.md`，核对业务网段 `10.20.10.0/24` 与对端 `172.20.100.0/24` 双向可达、VRRP/OSPF/BFD 状态全绿。
3. 执行老旧设备下电退网（关闭 `OLD-CORE`、`OLD-GW`），并将退网前配置归档至 `configs/pre-cutover/`，新网配置归档至 `configs/post-cutover/`。

### Phase 4：回退红线与 5 分钟应急回退演练（Rollback Plan）
**回退触发红线（任一触发即果断回退，不恋战排障）**：
- 业务中断持续超过 **3 分钟** 仍未恢复；
- 关键业务路由缺失或出现严重环路/CPU > 85% 且 3 分钟内无法定位；
- 对端业务访问丢包率 > 5%。

**回退操作步骤（目标 < 5 分钟恢复）**：
1. 在 `NEW-CORE1/2` 上 `shutdown Vlanif10`（或撤销 VRRP VIP `.254`）；
2. 在 `OLD-CORE` 上 `undo shutdown Vlanif10` 并发送免费 ARP；
3. 在 `ACC-SW1` 上 `shutdown` 通往新核心的上行口，恢复老网唯一转发路径；
4. 恢复 `PEER-DC` 侧静态路由优先指向 `OLD-GW`，确认 `PC-BIZ` 长 Ping 恢复 0 丢包。

---

## 5. 本实验配套交付物

- 可打印/勾选实施单：[割接实施与回退检查单](./docs/CUTOVER_CHECKLIST.md)
- 自动化配套工具：[scripts/README.md](../scripts/README.md)
