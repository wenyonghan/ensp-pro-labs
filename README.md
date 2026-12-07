# Huawei eNSP Pro 企业网工程实验与配置归档

> **项目定位**：面向企业园区网高可用、广域网多出口策略选路与现网平滑割接的 Huawei eNSP Pro 工程化实验仓库  
> **核心技术**：`Enterprise Campus HA` · `BGP Multi-Homing` · `EBGP Multi-Branch` · `Live Cutover SOP` · `Python NetOps`

---

## 1. 架构主线与设计思路

本仓库基于 **Huawei eNSP Pro** 平台（针对单机 `~20 GB VM RAM / 10 vCPU` 实测边界进行网元选型与内存瘦身，单拓扑严格控制 `ensp-ar ≤ 4`），围绕企业网络工程全生命周期的三个典型阶段构建 3 套互补的实战实验，并配套轻量级 Python 配置备份与基线比对工具：

1. **新建（Greenfield）— Lab 01**：大型企业高可用园区网设计与部署（二层防环、网关冗余、毫秒级故障收敛、边界安全域隔离与 NAT 发布）。
2. **互联与选路（WAN & BGP）— Lab 02**：多分支广域互联与双 ISP 出口策略选路（4 AR + 1 LSW + 2 PC 轻量拓扑、OSPF/BGP 双点双向重分发防环与优先级防次优、BGP 出/入向流量工程与防 Transit AS）。
3. **改造与割接（Brownfield Cutover）— Lab 03**：现网单核心静态架构向双核心 VRRP + OSPF 高可用架构平滑割接实战（4 LSW + 1 AR + 1 PC + Cloud、独立二层带外管理、割接前后基线自动 Diff 与 5 分钟回退演练）。

---

## 2. 实验总览表

| 编号 | 项目名称与文档入口 | 拓扑规模与机型 | 核心技术栈 | 交付物清单 | 当前状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Lab 01** | [大型企业高可用园区网设计与部署](./lab01-campus-ha/README.md) | 6 台网络设备 + 5 台主机<br/>(`ensp-lsw`, `ensp-usg`, `ensp-ar`, `pc-client`, `pc-server`) | `Eth-Trunk` · `MSTP` · `VRRP` · `DHCP冗余` · `OSPF` · `BFD` · `USG安全策略/NAT` | 完整 HLD/LLD、矢量拓扑图与实机画布截图、[搭建思路笔记](./lab01-campus-ha/BUILD_NOTES.md)、6 份实机脱敏配置、4 项 HA 倒换实测记录 | `已完成 / 已实机验证` |
| **Lab 02** | [企业多分支广域互联与双 ISP 出口选路](./lab02-multi-branch-wan-bgp/README.md) | 5 台网络设备 + 2 台主机<br/>(`ensp-lsw` ×1, `ensp-ar` ×4, `pc-client` ×2) | `双 ISP 全 BGP 互联` · `OSPF/BGP 双点双向防环` · `BGP 选路(LP/AS-Path)` · `IP-Prefix 防 Transit AS` | 完整蓝图（LoopBack 模拟 `HQ-SRV`/`BR1`）、10 口交换机端口矩阵、矢量拓扑图、20 GB 内存优化设计（`configs/` 初始置空） | `蓝图完成 / 待实操落地` |
| **Lab 03** | [企业现网平滑割接与改造实战](./lab03-live-network-cutover/README.md) | 并发最多 5 台网络设备（退网后 4 台）+ 1 台主机 + `ensp-cloud`<br/>(`ensp-lsw` ×4, `ensp-ar` ×1) | `现网割接SOP` · `旁路预搭` · `MSTP/VRRP 网关接管` · `静态优先级切 OSPF` · `独立带外管理` · `可选 BFD` | 改造前后矢量对比拓扑（`LoopBack1` 模拟业务服 + `GW-EXIT` 独立二层管理口）、10 口矩阵、检查单、自动 Diff 流程 | `蓝图完成 / 待实操落地` |
| **Toolkit** | [轻量级配置备份与基线 Diff 工具](./scripts/README.md) | Python 3 + `Netmiko` + `PyYAML` | `SSH自动化采集` · `difflib基线比对` · `Markdown报告生成` | 专为 Lab 03 割接前后状态比对打造，支持 `--dry-run` 离线演示与实机一键采集 | `脚本可用 / 已验证dry-run` |

---

## 3. 核心拓扑架构预览

### Lab 01 · 大型企业高可用园区网
[![Lab 01 高可用园区网拓扑](./lab01-campus-ha/topology/campus-ha-topology.svg)](./lab01-campus-ha/README.md)

### Lab 02 · 多分支广域互联与双 ISP 出口选路
[![Lab 02 多分支广域与 BGP 双出口拓扑](./lab02-multi-branch-wan-bgp/topology/wan-bgp-topology.svg)](./lab02-multi-branch-wan-bgp/README.md)

### Lab 03 · 现网平滑割接目标架构（Post-Cutover）
[![Lab 03 改造后双核心高可用拓扑](./lab03-live-network-cutover/topology/cutover-after.svg)](./lab03-live-network-cutover/README.md)

---

## 4. 全景能力矩阵与关键实测指标看板

> **说明**：下表汇总各实验核心验证场景的工程设计目标与实机验证记录入口。Lab 01 已完成实机采集与指标回填；Lab 02 / Lab 03 将在完成实操后同步回填。

| 实验项目 | 核心验证场景 | 工程设计目标 | 实机实测结果 | 证据归档位置 |
| :--- | :--- | :--- | :--- | :--- |
| **Lab 01** | Core-SW1 上行口故障（VRRP Track + OSPF BFD） | 上行断链后自动让主，业务快速切换 | `Vlanif10/99/100` 优先级 `101 → 99` 自动退位；仿真环境断链倒换丢包 **8 个**（`seq 16~23`），回切丢包 12 个 | [Lab 01 验证清单](./lab01-campus-ha/verification/CHECKLIST.md) |
| **Lab 01** | Core-SW1 整机断电（MSTP + VRRP + DHCP 备份） | 接入侧自动重收敛，备核接管网关与 DHCP | `CORE-SW2` 全部 4 个 VRRP 组升为 `Master`；仿真环境断电倒换丢包 **10 个**（`seq 10~19`） | [Lab 01 验证清单](./lab01-campus-ha/verification/CHECKLIST.md) |
| **Lab 01** | DMZ Web 服务通过 Untrust NAT Server 对外发布 | 外网仅放通指定端口服务，外网直连内网隔离 | `nat server dmz_web`（`202.100.1.6:80 → 172.16.10.2:80`）生效；外网直 ping `10.10.10.1` 返回 `Destination Net Unreachable` | [Lab 01 验证清单](./lab01-campus-ha/verification/CHECKLIST.md) |
| **Lab 02** | 双 ISP 链路主备切换（ISP-A 断链自动切 ISP-B） | BGP 路由撤销与回程选路自动生效，无次优/环路 | `[待实机实测填入]` | [Lab 02 实验蓝图](./lab02-multi-branch-wan-bgp/README.md) |
| **Lab 02** | 双 ISP 全 BGP 互通与防 Transit AS（`BR2-PC` 与 `BR1 LoopBack` 验证） | `ISP-B` 不学习过境路由，`tracert` 往返主走 `ISP-A` | `[待实机实测填入]` | [Lab 02 实验蓝图](./lab02-multi-branch-wan-bgp/README.md) |
| **Lab 03** | 单核心老网平滑割接至双核心 VRRP + OSPF 高可用新网 | 业务总中断窗口 < 10 秒，脚本 Diff 零异常路由丢失 | `[待实机实测填入]` | [Lab 03 割接检查单](./lab03-live-network-cutover/docs/CUTOVER_CHECKLIST.md) |
| **Lab 03** | 模拟割接异常触发 5 分钟内快速回退演练 | 回退后业务 100% 恢复至 Pre-Cutover 基线 | `[待实机实测填入]` | [Lab 03 割接检查单](./lab03-live-network-cutover/docs/CUTOVER_CHECKLIST.md) |

---

## 5. 仓库目录规范

```text
ensp-pro-labs/
├── README.md                          # 项目总览与拓扑画廊门户
├── .gitignore                         # 忽略临时运行产物、本地沙箱 .zip、私有笔记与敏感清单
├── docs/                              # 全局技术规划与平台实操指南
│   ├── ROADMAP.md                     # 分阶段实验里程碑与 18GB 算力预算
│   └── ENSP_PRO_TIPS.md               # eNSP Pro 机型映射、启动顺序与归档规范
├── lab01-campus-ha/                   # Lab 1：高可用企业园区网（已实机交付）
│   ├── README.md                      # HLD/LLD、实机端口/VLAN/IP 规划
│   ├── BUILD_NOTES.md                 # 自底向上搭建思路与关键设计笔记
│   ├── configs/                       # 6 台设备实机脱敏配置 (.cfg)
│   ├── topology/                      # 矢量拓扑图 (SVG)、实机画布截图与本地沙箱包说明
│   └── verification/                  # display 验证命令与故障倒换实测记录 (CHECKLIST.md)
├── lab02-multi-branch-wan-bgp/        # Lab 2：多分支广域互联与双 ISP 选路
│   ├── README.md                      # 完整实验蓝图（AS 规划、防环、选路策略）
│   ├── configs/                       # 配置归档目录（初始置空，待实操后导入）
│   ├── topology/                      # 矢量拓扑图 (SVG) 与拓扑归档
│   └── verification/                  # BGP 路由与选路验证归档目录
├── lab03-live-network-cutover/        # Lab 3：企业现网平滑割接与改造实战
│   ├── README.md                      # 改造前/后架构对比与 5 阶段割接 SOP
│   ├── docs/CUTOVER_CHECKLIST.md      # 可勾选割接实施与回退检查单
│   ├── configs/                       # pre-cutover/ 与 post-cutover/（初始置空，待实操后导入）
│   ├── topology/                      # 改造前后对比矢量拓扑图 (SVG)
│   └── verification/                  # 脚本生成的基线 Diff 报告与 ping 记录
└── scripts/                           # 轻量级 Python NetOps 工具集
    ├── README.md                      # 工具使用说明与 ensp-cloud 桥接指南
    ├── requirements.txt               # netmiko / PyYAML 依赖
    ├── inventory.example.yaml         # 设备清单模板（无硬编码密码）
    ├── backup_and_baseline.py         # 批量配置备份与 display 基线采集
    └── diff_baseline.py               # 割接前后基线比对并生成 Markdown 报告
```

---

## 6. 快速查阅指南

- **实施里程碑与硬件分配**：[实验里程碑与 18 GB 内存容量规划](./docs/ROADMAP.md)
- **eNSP Pro 平台实操指南**：[设备选型、分批开机、接口核对与桥接说明](./docs/ENSP_PRO_TIPS.md)
- **Lab 01 实机文档与搭建脉络**：[Lab 01 架构设计](./lab01-campus-ha/README.md) · [Lab 01 搭建思路笔记](./lab01-campus-ha/BUILD_NOTES.md) · [Lab 01 实测清单](./lab01-campus-ha/verification/CHECKLIST.md)
