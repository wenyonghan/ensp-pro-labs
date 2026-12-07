# 项目里程碑与 18 GB 内存容量规划

本文档定义本仓库三套企业网实验的硬件资源边界、推进阶段及工程交付完成标准（Definition of Done），确保所有拓扑可在单机 `18 GB RAM / 10 vCPU` eNSP Pro 环境下稳定运行并具备完整可复现性。

---

## 1. 算力与机型预算表（18 GB RAM / 10 vCPU 边界控制）

在 `18 GB RAM` 实验宿主环境下，扣除操作系统与 eNSP Pro 平台底层开销后，实际可安全分配给虚拟网元的内存约为 **13~14 GB**。因此单套拓扑严格控制在 **6~8 台网络设备 + 轻量终端/服务器**，避免同时堆砌多台高内存网元（如多台 `ensp-usg` + 多台 `ensp-ce`/`ensp-ne`）。

| 实验项目 | 网络设备总数 | 主机/云桥节点 | eNSP Pro 选型方案（稳态优先） | 可选替换机型说明 | 并发内存压力评估 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Lab 01：高可用园区网** | **6 台** | `pc-client` ×2<br/>`pc-server` ×3 | `ensp-lsw` ×4（接入/核心）<br/>`ensp-usg` ×1（边界防火墙）<br/>`ensp-ar` ×1（ISP 模拟） | 核心层在内存充裕环境下可按需替换 `ensp-ce`，稳态运行推荐保留 `ensp-lsw` | **中高（安全）**：仅含 1 台 `ensp-usg`，分批开机可稳跑 |
| **Lab 02：多分支广域与 BGP** | **7 台** | `pc-client` ×2<br/>`pc-server` ×2 | `ensp-lsw` ×1（总部核心，≤10 口）<br/>`ensp-ar` ×6（双出口/双 ISP/双分支 EBGP） | 两台 `ISP` 节点可按需替换为 `ensp-ne` 验证运营商特性，内存紧张则保持 `ensp-ar` | **中等（稳健）**：无 `ensp-usg`，纯路由+交换负载低 |
| **Lab 03：现网平滑割接** | **并发 5 台（退网后 4 台）** | `pc-client` ×1<br/>`pc-server` ×1<br/>`ensp-cloud` ×1 | `ensp-lsw` ×4（接入/老核心/新双核心，≤10 口）<br/>`ensp-ar` ×1（保持不变的出口 `GW-EXIT`） | `ensp-cloud` 固定插在 `ACC-SW1` VLAN 99 全程不拔线；割接后关闭 `OLD-CORE` 释放内存 | **低（极稳）**：稳态仅 4 台设备运行 |

> **选型与端口边界**：所有主力实验**避免在同一张拓扑内同时启动 ≥ 2 台 `ensp-usg` 或多台 `ensp-ce`/`ensp-ne`**；所有 `ensp-lsw` 交换机严格遵守 **10 口物理约束（`GE1/0/1 ~ GE1/0/10`）**。`ensp-ac`/`ensp-ap`/`ensp-ips` 等专项设备建议按需单独建立轻量独立拓扑进行验证。

---

## 2. 四阶段实验里程碑

### Milestone 1：Lab 01 高可用园区网实机落地（已完成）
- [x] 在 eNSP Pro 中按 [Lab 01 HLD/LLD](../lab01-campus-ha/README.md) 搭建 6 台网络设备与 5 台主机拓扑并保存实机截图。
- [x] 开机核对 `display interface brief` 确认物理接口编号（`ensp-usg` 为 `GE0/0/0~3`，`ensp-lsw` 为 `GE1/0/1~10`）。
- [x] 自底向上分 5 阶段完成实机调试并提取脱敏配置归档至 `lab01-campus-ha/configs/`（同步沉淀 [BUILD_NOTES.md](../lab01-campus-ha/BUILD_NOTES.md)）。
- [x] 按 [Lab 01 验证清单](../lab01-campus-ha/verification/CHECKLIST.md) 完成 7 项基线巡检与 4 项 HA 倒换测试并回填实测丢包数/状态。

### Milestone 2：Lab 02 广域网互联与 BGP 流量工程（HCIP 级）
- [ ] 搭建总部双出口（`AS 65001`）+ 双 ISP（`AS 65100/65200`）+ 双分支（`AS 65002/65003`）全网 EBGP 实验拓扑（`configs/` 初始置空，待实操后从沙箱导出提取）。
- [ ] 调试 **OSPF ↔ BGP 双点双向重分发防环与次优防护**（`Route-Policy + Tag + IP-Prefix` 与华为 BGP `preference 20 200 200`），核验无回灌、无次优路径。
- [ ] 调试 BGP Outbound（`Local_Preference`）、Inbound（`AS_Path` 追加）与 `IP-Prefix` 防 Transit AS 策略，实测 `ISP-A` 断链倒换（选做：`MED` 拓展）。
- [ ] 将沙箱配置脱敏提取至 `lab02-multi-branch-wan-bgp/configs/`，验证记录归档至 `verification/`。

### Milestone 3：Lab 03 现网割接与自动化基线比对（HCIP 级）
- [ ] 搭建 5 台设备老网+旁路底座，在 `ACC-SW1` (`GE1/0/2`) 接入 `ensp-cloud` 并开启 `PC-BIZ` 长 Ping，使用 `scripts/backup_and_baseline.py` 采集 `pre-cutover` 基线（`configs/` 初始置空，待实操后提取）。
- [ ] 按 [Lab 03 割接检查单](../lab03-live-network-cutover/docs/CUTOVER_CHECKLIST.md) 旁路预搭 `NEW-CORE1/2`，`GW-EXIT` 配置 `preference 5` 静态路由锁死老路径。
- [ ] 执行可控割接切流（放通上行 → VRRP 接管 `.254` → 撤销 `preference 5` 静态切 OSPF，可选 BFD），记录中断时间，用 `scripts/diff_baseline.py` 生成 Diff 报告并下电 `OLD-CORE`。
- [ ] 独立执行一次**回退演练**，验证 5 分钟内恢复至老网基线。

### Milestone 4：全库实测数据与工程文件收口
- [ ] 将 Lab 02 / Lab 03 验证表格中的占位项替换为真实 eNSP Pro 实测数据与连续测试记录。
- [ ] 同步更新所有拓扑预览图与实机画布截图，并提取脱敏 `.cfg` 归档至对应 `configs/` 目录。

---

## 3. 实验交付完成标准（Definition of Done）

每个实验在归档发布前需满足以下 **4 项工程交付标准**：

1. **拓扑可复现**：`topology/` 中存放与实机同步的标准化矢量拓扑图（`.svg`）及实机画布截图（沙箱 `.zip` 本地保留）。
2. **配置可追溯**：`configs/` 初始置空，实操完成后从 eNSP Pro 沙箱提取并脱敏（去除口令与系统默认冗余段）后归档。
3. **验证有证据**：`verification/` 中保存核心 `display` 命令输出文本及故障倒换测试记录。
4. **指标可量化**：实测倒换耗时、丢包数与业务中断窗口均有真实记录支撑。
