# 项目里程碑与 20 GB 虚拟机内存容量规划

本文档定义本仓库三套企业网实验的硬件资源边界、推进阶段及工程交付完成标准（Definition of Done），确保所有拓扑可在 **32 GB 宿主机 / ~20 GB eNSP Pro 虚拟机（实测上限 `19.59 GB`） / 10 vCPU** 环境下无需扩容即可稳定运行。

---

## 1. 算力与机型预算表（实测内存红线控制）

根据实机压测数据：单台 `ensp-ar` 启动及运行需占用约 **2~3 GB** 连续内存配额；当拓扑同时运行 6 台 `ensp-ar` + 1 台 `ensp-lsw` + 4 台 `pc-client` 时，WebUI Memory 会触及 **88%~90% 准入红线**并触发挂起保护（节点进度卡在 **49%**）。因此，在 `~20 GB` 虚拟机不扩容的前提下，所有主力拓扑严格遵守 **`ensp-ar ≤ 4 台`**、非必要服务端尽量用 `LoopBack` 模拟的原则。

| 实验项目 | 网络设备总数 | 主机/云桥节点 | eNSP Pro 选型方案（稳态优先） | 实测/预估内存水位 | 并发内存压力评估 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Lab 01：高可用园区网** | **6 台** | `pc-client` ×2<br/>`pc-server` ×3 | `ensp-lsw` ×4（接入/核心，≤10 口）<br/>`ensp-usg` ×1（边界防火墙）<br/>`ensp-ar` ×1（ISP 模拟） | ~65%~75%（已实机跑通） | **中高（安全）**：仅含 1 台 `ensp-usg` + 1 台 `ensp-ar`，分批开机稳跑 |
| **Lab 02：多分支广域与 BGP** | **5 台** | `pc-client` ×3<br/>`pc-server` ×1 | `ensp-lsw` ×1（总部核心，≤10 口）<br/>`ensp-ar` ×4（`HQ-GW1/2` + `ISP-A/B`） | ~79%（共 9 节点，已实机跑通） | **中高（安全）**：严控 4 台 `ensp-ar`，实测保留 ~20% 准入安全余量 |
| **Lab 03：现网平滑割接** | **并发 5 台（退网后 4 台）** | `pc-client` ×1<br/>`ensp-cloud` ×1<br/>（`LoopBack1` 模拟业务服） | `ensp-lsw` ×4（接入/老核心/新双核心，≤10 口）<br/>`ensp-ar` ×1（保持不变的出口 `GW-EXIT`） | ~50%~55%（共 7 节点） | **低（极稳）**：仅 1 台 `ensp-ar`；`GW-EXIT` 独立二层管理口直连 `ACC-SW1` |

> **选型与端口边界**：所有主力实验**避免在同一张拓扑内同时启动 ≥ 5 台 `ensp-ar` 或 ≥ 2 台 `ensp-usg` / 多台 `ensp-ce`/`ensp-ne`**（如需强跑 6+ 台 `ensp-ar`，需将虚拟机内存调至 `22~24 GB` 且确保宿主机留足 ≥ `8 GB`）；所有 `ensp-lsw` 交换机严格遵守 **10 口物理约束（`GE1/0/1 ~ GE1/0/10`）**。

---

## 2. 四阶段实验里程碑

### Milestone 1：Lab 01 高可用园区网实机落地（已完成）
- [x] 在 eNSP Pro 中按 [Lab 01 HLD/LLD](../lab01-campus-ha/README.md) 搭建 6 台网络设备与 5 台主机拓扑并保存实机截图。
- [x] 开机核对 `display interface brief` 确认物理接口编号（`ensp-usg` 为 `GE0/0/0~3`，`ensp-lsw` 为 `GE1/0/1~10`）。
- [x] 自底向上分 5 阶段完成实机调试，将设计取舍与折叠 LLD 整合至 [Lab 01 README](../lab01-campus-ha/README.md)，完整沙箱包 `campus-ha.zip` 本地留存（gitignored）。
- [x] 按 [Lab 01 验证报告](../lab01-campus-ha/VERIFICATION.md) 完成 7 项基线巡检与 4 项 HA 倒换测试并回填实测丢包数/状态。

### Milestone 2：Lab 02 广域网互联与 BGP 流量工程（已完成）
- [x] 搭建 4 AR + 1 LSW + 4 实机主机（9 节点）拓扑（`AS 65001` 双出口 + `AS 65100/65200` 双 ISP；`HQ-Server` 与 `BR1-PC`/`BR2-PC` 均实机上线，`79%` 稳态内存运行），保存实机截图与重绘 SVG 拓扑图。
- [x] 调试 **OSPF ↔ BGP 双点双向重分发防环与次优防护**（`HQ-Core` 独立 `VLAN 801/802` 对接三层口、`Route-Policy + Tag 65100 + IP-Prefix` 与华为 BGP `preference 20 200 200`），核验无回灌、无次优路径。
- [x] 调试 BGP Outbound（`Local_Preference 200`）、Inbound（单行 `AS_Path 65001 65001` 追加）与 `ip-prefix hq-pc&server` 防 Transit AS 策略，实测 `HQ-GW1 GE0/0/2` 断链倒换至 `ISP-B`（`ttl=60 → 61`）。
- [x] 将完整沙箱包 `lab02-multi-branch-wan-bgp.zip` 留存于本地 `lab02-multi-branch-wan-bgp/` 目录，实机验证记录、关键 CLI 节选与 7 类排障复盘沉淀至 [Lab 02 验证报告](../lab02-multi-branch-wan-bgp/VERIFICATION.md)。

### Milestone 3：Lab 03 现网割接与自动化基线比对（HCIP 级 · 20 GB 内存优化）
- [ ] 搭建 4 LSW + 1 AR + 1 PC + Cloud 拓扑（`GW-EXIT` 用 `LoopBack1` 模拟业务服，用 `GE0/0/3` 连 `ACC-SW1 GE1/0/6` 接入 VLAN 99 独立带外管理），使用 `scripts/backup_and_baseline.py` 采集 `pre-cutover` 基线。
- [ ] 按 [Lab 03 割接检查单](../lab03-live-network-cutover/VERIFICATION.md) 旁路预搭 `NEW-CORE1/2`，`GW-EXIT` 配置 `preference 5` 静态路由锁死老路径。
- [ ] 执行可控割接切流（放通上行 → VRRP 接管 `.254` → 撤销 `preference 5` 静态切 OSPF，可选 BFD），记录中断时间，用 `scripts/diff_baseline.py` 生成 Diff 报告并下电 `OLD-CORE`。
- [ ] 独立执行一次**回退演练**，验证 5 分钟内恢复至老网基线。

### Milestone 4：全库实测数据与工程文件收口
- [x] 将 Lab 02 实机验证结果、排障复盘与关键 CLI 节选回填至 `lab02-multi-branch-wan-bgp/VERIFICATION.md` 及根 `README.md`，并同步实机画布截图与本地 `.zip` 沙箱包。
- [ ] 完成 Lab 03 实机验证后，将实测中断窗口、Diff 结果、实机画布截图及本地沙箱 `.zip` 同步收口至 `lab03-live-network-cutover/` 与根 `README.md`。

---

## 3. 实验交付完成标准（Definition of Done）

每个实验在归档发布前需满足以下 **4 项工程交付标准**：

1. **拓扑可复现**：`assets/` 中存放与实机同步的标准化矢量拓扑图（`.svg`）及实机画布截图（完整沙箱 `.zip` 仅在本地实验根目录保留，不入库）。
2. **设计与取舍清晰**：`README.md` 采用精简速览结构，直呈核心设计决策与权衡，详细 LLD 规划表收纳于默认折叠块。
3. **验证有证据**：`VERIFICATION.md` 采用“高光倒换前置 + 折叠 CLI 关键节选”组织核心实测证据。
4. **指标可量化**：实测倒换耗时、丢包数与业务中断窗口均有真实记录支撑。
