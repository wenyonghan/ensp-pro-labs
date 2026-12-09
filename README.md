# Huawei eNSP Pro 企业网工程实验与架构归档

> **项目定位**：面向企业园区网高可用、广域网多出口策略选路与现网平滑割接的 Huawei eNSP Pro 工程化实验作品集  
> **核心技术**：`Enterprise Campus HA` · `BGP Multi-Homing` · `EBGP Multi-Branch` · `Live Cutover SOP` · `Python NetOps`  
> **协作方式**：本仓库采用人机协作方式完成——由 **AI 辅助实验架构设计、排障引导与文档/拓扑归档**，全部 eNSP Pro 实机拓扑搭建、CLI 调试与测试验证均由本人独立完成

---

## 1. 架构主线与设计思路

本仓库基于 **Huawei eNSP Pro** 平台（针对单机 `~20 GB VM RAM / 10 vCPU` 实测边界进行网元选型与内存瘦身，单拓扑严格控制 `ensp-ar ≤ 4`），围绕企业网络工程全生命周期的三个典型阶段构建 3 套互补实验，并配套轻量级 Python 配置备份与基线比对工具：

1. **新建（Greenfield）— Lab 01**：大型企业高可用园区网设计与部署（二层防环、网关冗余、毫秒级故障收敛、边界安全域隔离与 NAT 发布）。
2. **互联与选路（WAN & BGP）— Lab 02**：多分支广域互联与双 ISP 出口策略选路（4 AR + 1 LSW + 4 实机主机，20 GB 虚拟机实测稳态内存 `79%`；OSPF/BGP 双点双向重分发防环与优先级防次优、BGP 出/入向流量工程与防 Transit AS）。
3. **改造与割接（Brownfield Cutover）— Lab 03**：现网单核心静态架构向双核心 VRRP + OSPF 高可用架构平滑割接实战（4 LSW + 1 AR + 1 PC + Cloud、独立二层带外管理、割接前后基线自动 Diff 与 5 分钟回退演练）。

---

## 2. AI 辅助工程协作说明

> 本仓库全部实验在设计与交付过程中显式引入 AI 作为工程协作者，明确界定如下职责边界以保证工程真实性与可复现性：

| 协作环节 | AI 辅助职责 | 本人独立完成职责 |
| :--- | :--- | :--- |
| **架构与规划设计** | 围绕 20 GB 内存边界进行网元选型权衡、HLD/LLD 地址与协议矩阵规划、割接 SOP 设计 | 结合实机镜像约束拍板接口与地址方案，在 eNSP Pro 中完成全部连线与加电调试 |
| **排障与协议联调** | 采用**“只给排障思路与概念提示、不直接代写命令”**的启发式引导定位协议异常（如 `IBGP` 更新源、VRP 跨视图回退、`Route-Policy` 逻辑与覆盖问题） | 独立排查设备状态、编写并敲入全量 Huawei VRP CLI 配置、完成故障定位与修复 |
| **验证与文档归档** | 基于实机 CLI/截图输出整理 SVG 矢量拓扑图、结构化验证报告与排障复盘摘要 | 独立执行全部测试与故障注入、采集并留存真实 `display` / `mtr` / `ping` 证据及本地沙箱包 |

---

## 3. 实验总览表

| 编号 | 项目名称与文档入口 | 拓扑规模与机型 | 核心技术栈 | 交付物清单 | 当前状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Lab 01** | [大型企业高可用园区网设计与部署](./lab01-campus-ha/README.md) | 6 台网络设备 + 5 台主机<br/>(`ensp-lsw`, `ensp-usg`, `ensp-ar`, `pc-client`, `pc-server`) | `Eth-Trunk` · `MSTP` · `VRRP` · `DHCP冗余` · `OSPF` · `BFD` · `USG安全策略/NAT` | 精简速览文档（含设计取舍 + 折叠 LLD）、矢量拓扑图与实机画布截图、[实机验证报告](./lab01-campus-ha/VERIFICATION.md) | `已完成 / 已实机验证` |
| **Lab 02** | [企业多分支广域互联与双 ISP 出口选路](./lab02-multi-branch-wan-bgp/README.md) | 5 台网络设备 + 4 台主机<br/>(`ensp-lsw` ×1, `ensp-ar` ×4, `pc-client` ×3, `pc-server` ×1) | `双 ISP 全 BGP 互联` · `OSPF/BGP 双点双向防环` · `BGP 选路(LP/AS-Path)` · `IP-Prefix 防 Transit AS` | 精简速览文档（含设计取舍 + 折叠 LLD）、矢量拓扑图与实机画布截图、[实机验证与排障复盘](./lab02-multi-branch-wan-bgp/VERIFICATION.md) | `已完成 / 已实机验证` |
| **Lab 03** | [企业现网平滑割接与改造实战](./lab03-live-network-cutover/README.md) | 并发最多 5 台网络设备（退网后 4 台）+ 1 台主机 + `ensp-cloud`<br/>(`ensp-lsw` ×4, `ensp-ar` ×1) | `现网割接SOP` · `旁路预搭` · `MSTP/VRRP 网关接管` · `静态优先级切 OSPF` · `独立带外管理` · `可选 BFD` | 改造前后对比拓扑、五阶段割接 SOP、[割接检查单与验证报告](./lab03-live-network-cutover/VERIFICATION.md)、自动 Diff 流程 | `蓝图完成 / 待实操落地` |
| **Toolkit** | [轻量级配置备份与基线 Diff 工具](./scripts/README.md) | Python 3 + `Netmiko` + `PyYAML` | `SSH自动化采集` · `difflib基线比对` · `Markdown报告生成` | 专为 Lab 03 割接前后状态比对打造，支持 `--dry-run` 离线演示与实机一键采集 | `脚本可用 / 已验证dry-run` |

---

## 4. 已实机验证成果（Lab 01 & Lab 02）

### Lab 01 · 大型企业高可用园区网

> Lab 01 已在 eNSP Pro 完成全量部署、7 项基线巡检与 4 项高可用倒换/隔离测试，核心量化实测如下：

| 验证场景 | 工程设计目标 | 实机实测结果 | 详细证据 |
| :--- | :--- | :--- | :--- |
| **TC-01 核心上行断链**（VRRP Track + BFD） | 上行断链后自动让主，业务快速切换 | `Vlanif10/99/100` 优先级 `101 → 99` 自动退位；仿真环境断链倒换丢包 **8 个**（`seq 16~23`），回切丢包 12 个 | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#11-tc-01核心上行断链倒换) |
| **TC-02 核心整机宕机**（MSTP + VRRP + DHCP） | 接入侧自动重收敛，备核接管网关与 DHCP | `CORE-SW2` OSPF 邻居缩减为 1，全部 4 个 VRRP 组升为 `Master`；断电倒换丢包 **10 个**（`seq 10~19`） | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#12-tc-02核心整机宕机倒换) |
| **TC-03 接入单上行断链**（MSTP 多实例） | 接入备用上行口无环收敛接管 | `ACC-SW1` `GE1/0/4` 在 MSTID `0/1/2` 全部收敛为 **`ROOT forwarding`** | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#13-tc-03接入单上行断链) |
| **TC-04 DMZ 发布与隔离**（USG 策略 + NAT） | 外网仅放通指定端口，内网私网隔离 | `nat server dmz_web`（`202.100.1.6:80 → 172.16.10.2:80`）生效；外网直 ping `10.10.10.1` 返回 `Destination Net Unreachable` | [Lab 01 验证报告](./lab01-campus-ha/VERIFICATION.md#14-tc-04dmz-对外发布与隔离验证) |

[![Lab 01 高可用园区网拓扑](./lab01-campus-ha/assets/campus-ha-topology.svg)](./lab01-campus-ha/README.md)

### Lab 02 · 企业多分支广域互联与双 ISP 出口选路

> Lab 02 已在 eNSP Pro 完成 **9 节点全实机终端拓扑**（稳态内存 `79%`）部署、5 项基线巡检与 4 项 BGP 选路/防环/倒换实测，核心量化实测如下：

| 验证场景 | 工程设计目标 | 实机实测结果 | 详细证据 |
| :--- | :--- | :--- | :--- |
| **TC-01 BGP 选路属性生效**（`LocPrf` + `AS-Path`） | 总部出向与运营商回程统一优选主路径 `ISP-A` | `HQ-GW1/2` 两分支前缀均优选 `LocPrf 200` 指向 `ISP-A`；`ISP-B` 优选 `65100 65001` 优于 `65001 65001 65001` | [Lab 02 验证报告](./lab02-multi-branch-wan-bgp/VERIFICATION.md#11-tc-01bgp-出入向选路属性生效) |
| **TC-02 防 Transit AS 与往返路径** | 消除双 ISP 经总部过境路由，往返对称走 `ISP-A` | `ISP-B` `10.2.10.0/24` 仅学到直连 `ISP-A`（`Paths: 1`）；`HQ-PC ↔ BR2-PC` 双向 `mtr` 均 5 跳走 `ISP-A` 且 `0.0%` 丢包 | [Lab 02 验证报告](./lab02-multi-branch-wan-bgp/VERIFICATION.md#12-tc-02防-transit-as-与端到端往返路径) |
| **TC-03 双出口断链倒换** | `ISP-A` 断链后业务切至 `HQ-GW2 -> ISP-B` | `HQ-GW1` `shutdown GE0/0/2` 后控制面 `5s` 切至 `10.1.254.12`；备路径稳态 `53/53` 零丢包且 `ttl=61`（较主路径 `ttl=60` 少 1 跳） | [Lab 02 验证报告](./lab02-multi-branch-wan-bgp/VERIFICATION.md#13-tc-03双出口断链倒换) |
| **TC-04 防环与次优路径消除** | 消除 `150 vs 255` 次优绕行，杜绝双向引入回灌 | `HQ-GW1` 优选 `EBGP 20`、`HQ-GW2` 优选 `O_ASE 150`；`HQ-GW2` ASE 携带 `Tag 65100`，`HQ-GW1` `ASE: 0` 无回灌 | [Lab 02 验证报告](./lab02-multi-branch-wan-bgp/VERIFICATION.md#14-tc-04防环与次优路径对比) |

[![Lab 02 多分支广域与 BGP 双出口拓扑](./lab02-multi-branch-wan-bgp/assets/wan-bgp-topology.svg)](./lab02-multi-branch-wan-bgp/README.md)

---

## 5. 后续规划实验预览（蓝图已完成 · 按需展开）

<details>
<summary>展开查看：Lab 03（现网平滑割接）目标拓扑架构与计划验证目标</summary>

### Lab 03 · 现网平滑割接目标架构（[查看详情](./lab03-live-network-cutover/README.md)）
[![Lab 03 改造后双核心高可用拓扑](./lab03-live-network-cutover/assets/cutover-after.svg)](./lab03-live-network-cutover/README.md)

- **计划验证**：单核心静态架构向双核心 VRRP + OSPF 平滑切流（目标业务中断 `< 10` 秒）、脚本自动化 Diff 零异常丢失、5 分钟内快速回退演练。

</details>

---

## 6. 仓库目录规范与归档约定

> **为什么不上传分散的 `.cfg` 文件？**  
> 本仓库采用**扁平极简结构**面向架构评审与工程复盘：不上传易冗余且需反复脱敏的零散 `.cfg` 配置文件，各实验导出的完整 eNSP Pro 沙箱压缩包（`*.zip`，内含全量原始配置与拓扑）统一留存于**本地对应实验根目录**（已由 `.gitignore` 忽略不入库）；在线仓库专注沉淀架构设计决策、LLD 规划与可量化的实机验证证据。

```text
ensp-pro-labs/
├── README.md                          # 项目门户：协作说明、已交付实测看板与目录规范
├── .gitignore                         # 忽略本地沙箱 *.zip、运行输出与敏感清单
├── docs/                              # 全局规划与平台实践指南
│   ├── ROADMAP.md                     # 分阶段里程碑与 20 GB 算力预算
│   └── ENSP_PRO_TIPS.md               # eNSP Pro 机型映射、防卡死开机顺序与归档规范
├── lab01-campus-ha/                   # Lab 1：高可用企业园区网（已实机交付）
│   ├── README.md                      # 精简速览：拓扑、核心设计决策、实测结论与折叠 LLD
│   ├── VERIFICATION.md                # 实机验证报告（高光倒换前置 + 关键 CLI 节选）
│   ├── assets/                        # 矢量拓扑图 (SVG) 与实机画布截图 (JPG)
│   └── campus-ha.zip                  # [仅本地保留，gitignored] eNSP Pro 完整沙箱包
├── lab02-multi-branch-wan-bgp/        # Lab 2：多分支广域互联与双 ISP 选路（已实机交付）
│   ├── README.md                      # 精简速览：拓扑、防环与选路决策、实测结论与折叠 LLD
│   ├── VERIFICATION.md                # 实机验证报告与 7 类排障复盘总结
│   ├── assets/                        # 矢量拓扑图 (SVG) 与实机画布截图 (PNG)
│   └── lab02-multi-branch-wan-bgp.zip # [仅本地保留，gitignored] eNSP Pro 完整沙箱包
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

## 7. 快速查阅指南

- **Lab 01 已交付核心材料**：[Lab 01 架构与设计决策](./lab01-campus-ha/README.md) · [Lab 01 实机验证报告](./lab01-campus-ha/VERIFICATION.md)
- **Lab 02 已交付核心材料**：[Lab 02 架构与设计决策](./lab02-multi-branch-wan-bgp/README.md) · [Lab 02 实机验证与排障复盘](./lab02-multi-branch-wan-bgp/VERIFICATION.md)
- **实施里程碑与硬件分配**：[实验里程碑与 20 GB 内存容量规划](./docs/ROADMAP.md)
- **eNSP Pro 平台实操指南**：[设备选型、分批开机、接口核对与归档规范](./docs/ENSP_PRO_TIPS.md)
