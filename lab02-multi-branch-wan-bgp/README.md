# Lab 02：企业多分支广域互联与双 ISP 出口选路

> **实验定位**：跨区域广域互联、多出口 BGP 策略路由与双点双向防环工程蓝图（HCIP-Datacom 实战级 · 20 GB 内存优化版）  
> **设备规模**：**5 台网络设备**（`ensp-lsw` ×1、`ensp-ar` ×4）+ **2 台主机**（`pc-client` ×2，共 7 节点；20 GB 虚拟机稳态内存约 `65%~70%`）  
> **核心技术**：`双 ISP 全 BGP 互联` · `OSPF/BGP 双点双向重分发防环` · `BGP 出/入向选路 (LP / AS-Path)` · `IP-Prefix 防 Transit AS` · `选做 MED`

---

## 1. 架构设计与业务目标

本实验模拟企业总部通过**双出口路由器**分别接入两家运营商（`ISP-A` 主线、`ISP-B` 备线），并与两个异地分支业务网段实现跨运营商 BGP 互联。针对宿主机 `~20 GB` eNSP Pro 虚拟机的实测内存边界（单台 `ensp-ar` 占用约 `2~3 GB`，全网 `ensp-ar` 控制在 **4 台以内** 可彻底避免 49% 启动卡死），采用 **“核心/分支轻量化模拟（LoopBack + 真实终端混用）”** 架构，**100% 保留全部 HCIP 考点**：

1. **双 ISP 全 BGP 互联与双分支模拟**：`HQ-GW1`、`HQ-GW2`（`AS 65001`）与 `ISP-A`（`AS 65100`）、`ISP-B`（`AS 65200`）建立 BGP 互联；总部服务器网段由 `HQ-CORE LoopBack1`（`10.1.20.1/24`）模拟、分支 1 网段由 `ISP-A LoopBack1`（`10.2.10.1/24`）模拟，分支 2 保留真实主机 `BR2-PC`（`10.3.10.10/24`）用于端到端连续 Ping 与 `tracert` 验证。
2. **OSPF ↔ BGP 双点双向重分发防环与次优路径防护**：总部内部运行 OSPF，双出口（`HQ-GW1`、`HQ-GW2`）执行 OSPF 与 BGP 双向路由引入，通过 `Route-Policy + Tag + IP-Prefix` 阻断路由回灌，并调整华为 BGP 默认优先级（`preference 20 200 200`）解决 `OSPF ASE (150) < BGP (255)` 引起的次优路径问题。
3. **BGP 精细化选路与防 Transit AS**：出向流量（Outbound）通过 `Local_Preference 200` 引导主走 `ISP-A`；入向流量（Inbound）通过 `AS-Path` 追加引导 `ISP-B` 与 `BR2-PC` 回程优先经 `ISP-A` 进入总部；同时在双出口出向配置 `IP-Prefix` 仅发布总部内网前缀，防止总部成为运营商之间的过境自治系统（Transit AS）；`MED` 可作为同运营商双链场景选做扩展。

---

## 2. 拓扑与自治系统规划

![Lab 02 企业多分支广域互联与双 ISP 出口选路拓扑](./topology/wan-bgp-topology.svg)

---

## 3. 设备、端口、IP 与 AS 详细规划表

### 3.1 AS 与 LoopBack 规划

| 设备名称 | 机型 | 所属 AS | LoopBack0 (Router-ID) | LoopBack1 (业务模拟) | 角色定位 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HQ-CORE` | `ensp-lsw` | — (纯 OSPF) | `10.1.254.1/32` | `10.1.20.1/24`（需配 `ospf network-type p2p`） | 总部核心交换机（严格 10 口约束） |
| `HQ-GW1` | `ensp-ar` | `AS 65001` | `10.1.254.11/32` | — | 总部主出口边界路由器 |
| `HQ-GW2` | `ensp-ar` | `AS 65001` | `10.1.254.12/32` | — | 总部备出口边界路由器 |
| `ISP-A` | `ensp-ar` | `AS 65100` | `200.1.254.1/32` | `10.2.10.1/24`（BGP `network` 模拟分支 1） | 主运营商节点 |
| `ISP-B` | `ensp-ar` | `AS 65200` | `200.2.254.2/32` | — | 备运营商节点（直连分支 2 实机终端 `BR2-PC`） |

### 3.2 物理端口互联矩阵（严格遵守 `ensp-lsw` 10 口规范 `GE1/0/1~10`）

> **平台约束**：eNSP Pro 中 `ensp-lsw` 仅有 **10 个业务口（`GE1/0/1 ~ GE1/0/10`）**。本拓扑中 `HQ-CORE` 仅占用 3 口、预留 7 口空闲。

| 本端设备 | 本端接口 | 对端设备 | 对端接口 | 链路类型与承载说明 |
| :--- | :--- | :--- | :--- | :--- |
| `HQ-CORE` | `GE1/0/1` | `HQ-PC` | `GE1/0/0` | Access VLAN `10`（总部办公网段 `10.1.10.0/24`） |
| `HQ-CORE` | `GE1/0/9` | `HQ-GW1` | `GE0/0/0` | Access VLAN `801` ↔ 三层口（OSPF Area 0） |
| `HQ-CORE` | `GE1/0/10` | `HQ-GW2` | `GE0/0/0` | Access VLAN `802` ↔ 三层口（OSPF Area 0） |
| `HQ-GW1` | `GE0/0/1` | `HQ-GW2` | `GE0/0/1` | OSPF Area 0 + IBGP 横联 |
| `HQ-GW1` | `GE0/0/2` | `ISP-A` | `GE0/0/0` | EBGP（`AS 65001 <-> AS 65100`） |
| `HQ-GW2` | `GE0/0/2` | `ISP-B` | `GE0/0/0` | EBGP（`AS 65001 <-> AS 65200`） |
| `ISP-A` | `GE0/0/1` | `ISP-B` | `GE0/0/1` | 运营商间 EBGP（`AS 65100 <-> AS 65200`） |
| `ISP-B` | `GE0/0/2` | `BR2-PC` | `GE1/0/0` | 分支 2 业务网关（`10.3.10.254/24` ↔ `.10/24`） |

### 3.3 业务网段与互联链路规划

| 链路 / 网段名称 | 网段 | 本端 IP | 对端 IP | 承载协议与说明 |
| :--- | :--- | :--- | :--- | :--- |
| 总部办公网段 | `10.1.10.0/24` | `HQ-CORE` (`Vlanif10`): `.254` | `HQ-PC`: `.10` | OSPF Area 0 |
| 总部服务器网段（模拟） | `10.1.20.0/24` | `HQ-CORE` (`LoopBack1`): `.1` | — | OSPF Area 0（**必配 `ospf network-type p2p`**，对外发布 `/24`） |
| 总部核心 ↔ GW1 | `10.1.255.0/30` | `HQ-CORE` (`Vlanif801`): `.1` | `HQ-GW1` (`GE0/0/0`): `.2` | OSPF Area 0 |
| 总部核心 ↔ GW2 | `10.1.255.4/30` | `HQ-CORE` (`Vlanif802`): `.5` | `HQ-GW2` (`GE0/0/0`): `.6` | OSPF Area 0 |
| GW1 ↔ GW2 横联 | `10.1.255.8/30` | `HQ-GW1` (`GE0/0/1`): `.9` | `HQ-GW2` (`GE0/0/1`): `.10` | OSPF Area 0 + IBGP 互联 |
| GW1 ↔ ISP-A | `200.1.1.0/30` | `HQ-GW1` (`GE0/0/2`): `.2` | `ISP-A` (`GE0/0/0`): `.1` | EBGP（`AS 65001 <-> AS 65100`） |
| GW2 ↔ ISP-B | `200.2.2.0/30` | `HQ-GW2` (`GE0/0/2`): `.2` | `ISP-B` (`GE0/0/0`): `.1` | EBGP（`AS 65001 <-> AS 65200`） |
| ISP-A ↔ ISP-B | `200.100.0.0/30` | `ISP-A` (`GE0/0/1`): `.1` | `ISP-B` (`GE0/0/1`): `.2` | 运营商间 EBGP（`AS 65100 <-> AS 65200`） |
| 分支 1 网段（模拟） | `10.2.10.0/24` | `ISP-A` (`LoopBack1`): `.1` | — | `ISP-A` 通过 BGP `network 10.2.10.0 24` 宣告 |
| 分支 2 网段（实机终端） | `10.3.10.0/24` | `ISP-B` (`GE0/0/2`): `.254` | `BR2-PC`: `.10` | `ISP-B` 通过 BGP `network 10.3.10.0 24` 宣告 |

---

## 4. 核心工程设计细节

### 4.1 OSPF / BGP 双点双向重分发防环与次优路径防护

在 `HQ-GW1` 与 `HQ-GW2` 上执行 OSPF 与 BGP 双向路由引入时，由于 BGP 协议报文自身不携带 OSPF Tag，必须通过 **双向 Tag 隔离 + `IP-Prefix` 前缀过滤 + 优先级重排序** 杜绝路由回灌与次优选路：

1. **LoopBack 掩码宣告注意点**：
   - 在 `HQ-CORE` 的 `LoopBack1`（`10.1.20.1/24`）下必须配置 **`ospf network-type p2p`**，否则 OSPF 默认将其作为 `/32` 主机路由通告，无法精确匹配 `10.1.20.0/24` 前缀。
2. **IBGP 邻居与下一跳可达**：
   - `HQ-GW1` 与 `HQ-GW2` 使用 `LoopBack0` 建立 IBGP 邻居，并配置 `peer <对端LoopBack0> next-hop-local`，确保对端学到经自身转出的外部路由时下一跳可达。
3. **双向引入防环策略**：
   - **OSPF → BGP**（`route-policy OSPF2BGP`）：节点 10 `deny` 匹配 `tag 65100` 的外部路由（阻断另一台 GW 从 BGP 引入进 OSPF 的路由再次灌回 BGP）；节点 20 仅匹配 `ip-prefix HQ-LAN`（`10.1.10.0/24`、`10.1.20.0/24`）放行引入 BGP。
   - **BGP → OSPF**（`route-policy BGP2OSPF`）：节点 10 `deny` 总部内网前缀 `10.1.0.0/16`（防止回灌）；节点 20 匹配远端分支前缀 `ip-prefix BR-LAN`（`10.2.10.0/24`、`10.3.10.0/24`），放行引入 OSPF 并执行 `apply tag 65100`（华为 VRP 中 `import-route bgp` 默认仅引入 EBGP 路由，不会误引 IBGP）。
4. **华为 VRP 次优路径防护（重点考点）**：
   - 华为设备默认路由优先级中 **OSPF ASE 为 `150`、EBGP 为 `255`（IBGP 同为 `255`）**。若不调整，当 `HQ-GW1` 从 `ISP-A` 学到 `10.2.10.0/24` 并引入 OSPF 后，`HQ-GW2` 会比较 `OSPF ASE(150) < EBGP(255)`，导致原本应走直连 EBGP 的流量绕行横联链路形成次优路径。
   - **解决方案**：在 `HQ-GW1` 与 `HQ-GW2` 的 `bgp 65001` 视图下配置 `preference 20 200 200`，使路由优先级满足 **`OSPF Internal (10) < EBGP (20) < OSPF ASE (150) < IBGP (200)`**，彻底消除次优路径。

### 4.2 BGP 出向/入向选路与防 Transit AS

- **Outbound（出向选路 — `Local_Preference`）**：
  - `HQ-GW1` 在与 `ISP-A` 的 **入方向（`import`）** 策略中，将学到的远端分支路由 `Local_Preference` 设为 `200`（默认 `100`）；
  - `HQ-GW2` 保持 `100`。由于 `Local_Preference` 优先级高于 `AS_Path` 长度，总部访问 `10.2.10.0/24` 与 `10.3.10.0/24`（即使经 `ISP-A -> ISP-B` 多一跳 AS）的出向流量均统一优选 **`HQ-GW1 -> ISP-A`**；当 `ISP-A` 断链时自动秒切 `HQ-GW2 -> ISP-B`。
- **Inbound（入向选路 — `AS-Path` 追加）**：
  - `HQ-GW2` 在向 `ISP-B` 发布总部网段的 **出方向（`export`）** 策略中，配置 `apply as-path 65001 65001 additive` 追加 AS 路径长度；
  - 结果：`ISP-B` 收到两条去往总部 `10.1.10.0/24` 的路径时，经 `ISP-A -> HQ-GW1` 的 `AS_Path`（`65100 65001`，长度 2）短于直连经 `HQ-GW2` 的路径（`65001 65001 65001`，长度 3），从而实现**即使分支 2 接在 `ISP-B`，回程依然主选 `ISP-A` 入口进入总部**。
- **防 Transit AS（防止企业成为运营商过境中转）**：
  - 在 `HQ-GW1 -> ISP-A` 与 `HQ-GW2 -> ISP-B` 的 **出方向（`export`）** 同时绑定 `ip-prefix HQ-LAN` 过滤列表，严格限制仅对外发布总部自有前缀（`10.1.10.0/24`、`10.1.20.0/24`），杜绝将从 `ISP-A` 学到的 `10.2.10.0/24` 转播给 `ISP-B`（反之亦然）。
- **选做扩展（HCIP 进阶）**：
  - **业务分流（Per-Prefix LP）**：仅对 `10.2.10.0/24` 在 `HQ-GW1` 设 `LocPrf 200`，对 `10.3.10.0/24` 在 `HQ-GW2` 设 `LocPrf 200`，实现“分支 1 走 ISP-A、分支 2 走 ISP-B”的负载均衡。
  - **MED 选路实验**：若将两个出口改为接入同一运营商（如同接 `AS 65100`），可改用 `apply cost (MED)` 控制对端入向流量。

### 4.3 轻量模拟设计与 20 GB 内存分批开机顺序

- **为什么压缩到 4 台 `ensp-ar`**：实测单台 `ensp-ar` 在启动及运行阶段需要约 `2~3 GB` 内存配额；在 `19.59 GB`（~20 GB）上限的 eNSP Pro 虚拟机中，6 台 AR 叠加终端会触发 88%~90% 准入保护导致最后一台 AR 卡在 49%。将分支网关和总部服务器改为 `LoopBack1` 轻量模拟后，全拓扑降至 **4 台 AR + 1 台 LSW + 2 台 PC**，稳态内存仅约 **65%~70%**。
- **推荐开机顺序**：
  1. 先启动 4 台 `ensp-ar`（建议分两批：`HQ-GW1`、`HQ-GW2` 变绿后再启动 `ISP-A`、`ISP-B`）；
  2. 再启动 `HQ-CORE`（`ensp-lsw`）；
  3. 最后启动 `HQ-PC` 与 `BR2-PC`。

---

## 5. 实操验证与故障注入清单（待实机完成）

1. **BGP 邻居与选路验证**：
   - 在 `HQ-GW1` / `HQ-GW2` 执行 `display bgp routing-table`，确认 `10.2.10.0/24` 与 `10.3.10.0/24` 首选路径均携带 `LocPrf 200` 并指向 `ISP-A`；
   - 在 `ISP-B` 执行 `display bgp routing-table 10.1.10.0`，确认优选经 `ISP-A`（`AS_Path: 65100 65001`），备选经 `HQ-GW2` 携带 `65001 65001 65001`。
2. **防 Transit AS 与端到端路径核验**：
   - 在 `ISP-B` 执行 `display bgp routing-table 10.2.10.0`，确认仅收到直连 `ISP-A` 一条路径，**不出现下一跳指向 `HQ-GW2` 的过境路由**；
   - 在 `HQ-PC` 执行 `tracert 10.3.10.10` 与在 `BR2-PC` 执行 `tracert 10.1.10.10`，验证往返路径均主走 `ISP-A` 链路；同时验证 `HQ-PC` 与 `10.1.20.1`、`10.2.10.1` 互通。
3. **双出口断链倒换**：
   - 在 `HQ-PC` 持续 `ping 10.3.10.10 -t`，将 `HQ-GW1` 上行口 `GE0/0/2` 执行 `shutdown`，记录 BGP 收敛时间与丢包数，核验流量自动切换至 `HQ-GW2 -> ISP-B`。
4. **防环与次优路径验证**：
   - 对比调整 `preference 20 200 200` 前后的 `display ip routing-table 10.2.10.0`（观察华为默认优先级 `150 vs 255` 现象）；刻意取消 `Tag 65100` 过滤观察路由回灌风险后恢复，并归档配置与输出至 `configs/` 与 `verification/`。
