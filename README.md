# Huawei eNSP Pro 企业网工程实验与架构归档

> **项目定位**：面向企业园区网高可用、广域网多出口策略选路与现网平滑割接的 Huawei eNSP Pro 工程化实验作品集  
> **核心技术**：`Enterprise Campus HA` · `BGP Multi-Homing` · `EBGP Multi-Branch` · `Live Cutover SOP` · `Python NetOps`

---

## 1. 架构主线与设计思路

本仓库基于 **Huawei eNSP Pro** 平台（针对单机 `~20 GB VM RAM / 10 vCPU` 实测边界进行网元选型与内存瘦身，单拓扑严格控制 `ensp-ar ≤ 4`），围绕企业网络工程全生命周期的三个典型阶段构建 3 套互补实验，并配套轻量级 Python 配置备份与基线比对工具：

1. **新建（Greenfield）— Lab 01**：大型企业高可用园区网设计与部署（二层防环、网关冗余、毫秒级故障收敛、边界安全域隔离与 NAT 发布）。
2. **互联与选路（WAN & BGP）— Lab 02**：多分支广域互联与双 ISP 出口策略选路（4 AR + 1 LSW + 2 PC 轻量拓扑、OSPF/BGP 双点双向重分发防环与优先级防次优、BGP 出/入向流量工程与防 Transit AS）。
3. **改造与割接（Brownfield Cutover）— Lab 03**：现网单核心静态架构向双核心 VRRP + OSPF 高可用架构平滑割接实战（4 LSW + 1 AR + 1 PC + Cloud、独立二层带外管理、割接前后基线自动 Diff 与 5 分钟回退演练）。

---

## 2. 实验总览表

| 编号 | 项目名称与文档入口 | 拓扑规模与机型 | 核心技术栈 | 交付物清单 | 当前状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Lab 01** | [大型企业高可用园区网设计与部署](./lab01-campus-ha/README.md) | 6 台网络设备 + 5 台主机<br/>(`ensp-lsw`, `ensp-usg`, `ensp-ar`, `pc-client`, `pc-server`) | `Eth-Trunk` · `MSTP` · `VRRP` · `DHCP冗余` · `OSPF` · `BFD` · `USG安全策略/NAT` | 精简速览文档（含设计取舍 + 折叠 LLD）、矢量拓扑图与实机画布截图、[实机验证报告](./lab01-campus-ha/VERIFICATION.md) | `已完成 / 已实机验证` |
| **Lab 02** | [企业多分支广域互联与双 ISP 出口选路](./lab02-multi-branch-wan-bgp/README.md) | 5 台网络设备 + 2 台主机<br/>(`ensp-lsw` ×1, `ensp-ar` ×4, `pc-client` ×2) | `双 ISP 全 BGP 互联` · `OSPF/BGP 双点双向防环` · `BGP 选路(LP/AS-Path)` · `IP-Prefix 防 Transit AS` | 架构蓝图（LoopBack 模拟 `HQ-SRV`/`BR1` + 设计决策 + 折叠 LLD）、矢量拓扑图、[验证清单与实测模板](./lab02-multi-branch-wan-bgp/VERIFICATION.md) | `蓝图完成 / 待实操落地` |
| **Lab 03** | [企业现网平滑割接与改造实战](./lab03-live-network-cutover/README.md) | 并发最多 5 台网络设备（退网后 4 台）+ 1 台主机 + `ensp-cloud`<br/>(`ensp-lsw` ×4, `ensp-ar` ×1) | `现网割接SOP` · `旁路预搭` · `MSTP/VRRP 网关接管` · `静态优先级切 OSPF` · `独立带外管理` · `可选 BFD` | 改造前后对比拓扑、五阶段割接 SOP、[割接检查单与验证报告](./lab03-live-network-cutover/VERIFICATION.md)、自动 Diff 流程 | `蓝图完成 / 待实操落地` |
| **Toolkit** | [轻量级配置备份与基线 Diff 工具](./scripts/README.md) | Python 3 + `Netmiko` + `PyYAML` | `SSH自动化采集` · `difflib基线比对` · `Markdown报告生成` | 专为 Lab 03 割接前后状态比对打造，支持 `--dry-run` 离线演示与实机一键采集 | `脚本可用 / 已验证dry-run` |

---

## 3. 已实机验证成果（Lab 01）

> Lab 01 已在 eNSP Pro 完成全量部署、7 项基线巡检与 4 项高可用倒换/隔离测试，核心量化实测如下：

| 验证场景 | 工程设计目标 | 实机实测结果 | 详细证据 |
| :--- | :--- | :--- | :--- |
| **TC-01 核心上行断链**（VRRP Track + BFD） | 上行断链后自动让主，业务快速切换 | `Vlanif10/99/100` 优先级 `101 → 99` 自动退位；仿真环境断链倒换丢包 **8 个**（`seq 16~23`），回切丢包 12 个 | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#11-tc-01核心上行断链倒换) |
| **TC-02 核心整机宕机**（MSTP + VRRP + DHCP） | 接入侧自动重收敛，备核接管网关与 DHCP | `CORE-SW2` OSPF 邻居缩减为 1，全部 4 个 VRRP 组升为 `Master`；断电倒换丢包 **10 个**（`seq 10~19`） | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#12-tc-02核心整机宕机倒换) |
| **TC-03 接入单上行断链**（MSTP 多实例） | 接入备用上行口无环收敛接管 | `ACC-SW1` `GE1/0/4` 在 MSTID `0/1/2` 全部收敛为 **`ROOT forwarding`** | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#13-tc-03接入单上行断链) |
| **TC-04 DMZ 发布与隔离**（USG 策略 + NAT） | 外网仅放通指定端口，内网私网隔离 | `nat server dmz_web`（`202.100.1.6:80 → 172.16.10.2:80`）生效；外网直 ping `10.10.10.1` 返回 `Destination Net Unreachable` | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#14-tc-04dmz-对外发布与隔离验证) |

### Lab 01 · 大型企业高可用园区网拓扑

[![Lab 01 高可用园区网拓扑](./lab01-campus-ha/assets/campus-ha-topology.svg)](./lab01-campus-ha/README.md)

---

## 4. 后续规划实验预览（蓝图已完成 · 按需展开）

<details>
<summary>展开查看：Lab 02（广域多出口 BGP）与 Lab 03（现网平滑割接）拓扑架构与计划验证目标</summary>

### Lab 02 · 多分支广域互联与双 ISP 出口选路（[查看详情](./lab02-multi-branch-wan-bgp/README.md)）
[![Lab 02 多分支广域与 BGP 双出口拓扑](./lab02-multi-branch-wan-bgp/assets/wan-bgp-topology.svg)](./lab02-multi-branch-wan-bgp/README.md)

- **计划验证**：双 ISP 链路主备倒换（`ISP-A` 断链自动切 `ISP-B`）、`OSPF/BGP` 双点双向重分发防环与 `preference 20 200 200` 次优消除、`IP-Prefix` 防 Transit AS。

### Lab 03 · 现网平滑割接目标架构（[查看详情](./lab03-live-network-cutover/README.md)）
[![Lab 03 改造后双核心高可用拓扑](./lab03-live-network-cutover/assets/cutover-after.svg)](./lab03-live-network-cutover/README.md)

- **计划验证**：单核心静态架构向双核心 VRRP + OSPF 平滑切流（目标业务中断 `< 10` 秒）、脚本自动化 Diff 零异常丢失、5 分钟内快速回退演练。

</details>

---

## 5. 仓库目录规范与归档约定

> **为什么不上传分散的 `.cfg` 文件？**  
> 本仓库采用**扁平极简结构**面向架构评审与工程复盘：不上传易冗余且需反复脱敏的零散 `.cfg` 配置文件，各实验导出的完整 eNSP Pro 沙箱压缩包（`*.zip`，内含全量原始配置与拓扑）统一留存于**本地对应实验根目录**（已由 `.gitignore` 忽略不入库）；在线仓库专注沉淀架构设计决策、LLD 规划与可量化的实机验证证据。

```text
ensp-pro-labs/
├── README.md                          # 项目门户：已交付实测看板、拓扑预览与目录规范
├── .gitignore                         # 忽略本地沙箱 *.zip、运行输出与敏感清单
├── docs/                              # 全局规划与平台实践指南
│   ├── ROADMAP.md                     # 分阶段里程碑与 20 GB 算力预算
│   └── ENSP_PRO_TIPS.md               # eNSP Pro 机型映射、防卡死开机顺序与归档规范
├── lab01-campus-ha/                   # Lab 1：高可用企业园区网（已实机交付）
│   ├── README.md                      # 精简速览：拓扑、核心设计决策、实测结论与折叠 LLD
│   ├── VERIFICATION.md                # 实机验证报告（高光倒换前置 + 关键 CLI 节选）
│   ├── assets/                        # 矢量拓扑图 (SVG) 与实机画布截图 (JPG)
│   └── campus-ha.zip                  # [仅本地保留，gitignored] eNSP Pro 完整沙箱包
├── lab02-multi-branch-wan-bgp/        # Lab 2：多分支广域互联与双 ISP 选路
│   ├── README.md                      # 精简速览：架构蓝图、防环与选路设计决策、折叠 LLD
│   ├── VERIFICATION.md                # 验证清单与实测记录模板（待实机回填）
│   └── assets/                        # 矢量拓扑图 (SVG)
├── lab03-live-network-cutover/        # Lab 3：企业现网平滑割接与改造实战
│   ├── README.md                      # 精简速览：割接前后对比、五阶段 SOP 与折叠 LLD
│   ├── VERIFICATION.md                # 可勾选割接实施检查单与验证报告
│   └── assets/                        # 改造前后对比矢量拓扑图 (SVG)
└── scripts/                           # 轻量级 Python NetOps 工具集
    ├── README.md                      # 工具使用说明与 ensp-cloud 桥接指南
    ├── requirements.txt               # netmiko / PyYAML 依赖
    ├── inventory.example.yaml         # 设备清单模板（无硬编码密码）
    ├── backup_and_baseline.py         # 批量配置备份与 display 基线采集
    └── diff_baseline.py               # 割接前后基线比对并生成 Markdown 报告
```

---

## 6. 快速查阅指南

- **Lab 01 已交付核心材料**：[Lab 01 架构与设计决策](./lab01-campus-ha/README.md) · [Lab 01 实机验证报告](./lab01-campus-ha/VERIFICATION.md)
- **实施里程碑与硬件分配**：[实验里程碑与 20 GB 内存容量规划](./docs/ROADMAP.md)
- **eNSP Pro 平台实操指南**：[设备选型、分批开机、接口核对与归档规范](./docs/ENSP_PRO_TIPS.md)
