# Lab 02：企业多分支广域互联与双 ISP 出口选路

> **实验定位**：跨区域广域互联、多出口 BGP 策略路由与加密隧道工程蓝图  
> **设备规模**：7 台网络设备（`ensp-lsw` ×1、`ensp-ar` ×6，其中 `ISP-A/B` 可选 `ensp-ne`）+ 4 台主机  
> **核心技术**：`OSPF/BGP 双点双向重分发防环` · `BGP 出/入向流量工程 (LP / AS-Path / MED)` · `GRE over IPsec VPN` · `Tunnel MTU/TCP-MSS 调优` · `NAT`

---

## 1. 架构设计与业务目标

本实验模拟企业总部通过**双出口路由器**分别接入两家运营商（`ISP-A` 主线、`ISP-B` 备线），并与两个异地分支机构通过互联网建立高可用加密专网。核心工程挑战在于：

1. **OSPF ↔ BGP 双点双向路由重分发防环**：总部内部运行 OSPF，双出口（`HQ-GW1`、`HQ-GW2`）同时与内部及外部 BGP 交互，必须避免路由回灌与次优选路。
2. **BGP 精细化流量工程**：出向流量（Outbound）默认主走 `ISP-A`，同时支持特定业务走 `ISP-B`；入向流量（Inbound）引导公网回程优选 `ISP-A`。
3. **GRE over IPsec VPN 动态加密互联**：总部与两分支之间跑 GRE 承载 OSPF 组播路由，外层叠加 IPsec（IKEv2）加密保护；调优隧道 `mtu` 与 `tcp adjust-mss` 消除分片丢包。

---

## 2. 拓扑与自治系统规划

![Lab 02 企业多分支广域互联与双 ISP 出口选路拓扑](./topology/wan-bgp-topology.svg)

---

## 3. IP、AS 与隧道详细规划表

### 3.1 AS 与 LoopBack 规划

| 设备名称 | 机型 | 所属 AS | LoopBack0 | 角色定位 |
| :--- | :--- | :--- | :--- | :--- |
| `HQ-CORE` | `ensp-lsw` | — (纯 OSPF) | `10.1.254.1/32` | 总部核心交换机 |
| `HQ-GW1` | `ensp-ar` | `AS 65001` | `10.1.254.11/32` | 总部主出口 / VPN Hub-1 |
| `HQ-GW2` | `ensp-ar` | `AS 65001` | `10.1.254.12/32` | 总部备出口 / VPN Hub-2 |
| `ISP-A` | `ensp-ar` / `ensp-ne` | `AS 65100` | `200.1.254.1/32` | 主运营商模拟节点 |
| `ISP-B` | `ensp-ar` / `ensp-ne` | `AS 65200` | `200.2.254.2/32` | 备运营商模拟节点 |
| `BR1-GW` | `ensp-ar` | — | `10.2.254.1/32` | 分支 1 边界网关 |
| `BR2-GW` | `ensp-ar` | — | `10.3.254.1/32` | 分支 2 边界网关 |

### 3.2 业务网段、互联链路与 GRE Tunnel 规划

| 链路 / 网段名称 | 网段 | 本端 IP | 对端 IP | 承载协议与说明 |
| :--- | :--- | :--- | :--- | :--- |
| 总部办公网段 | `10.1.10.0/24` | `HQ-CORE`: `.254` | `HQ-PC`: `.10` | OSPF Area 0 |
| 总部服务器网段 | `10.1.20.0/24` | `HQ-CORE`: `.254` | `HQ-SRV`: `.10` | OSPF Area 0（对外发布前缀示例） |
| 总部核心 ↔ GW1 | `10.1.255.0/30` | `HQ-CORE`: `.1` | `HQ-GW1`: `.2` | OSPF Area 0 |
| 总部核心 ↔ GW2 | `10.1.255.4/30` | `HQ-CORE`: `.5` | `HQ-GW2`: `.6` | OSPF Area 0 |
| GW1 ↔ GW2 横联 | `10.1.255.8/30` | `HQ-GW1`: `.9` | `HQ-GW2`: `.10` | OSPF Area 0 + IBGP 互联 |
| GW1 ↔ ISP-A | `200.1.1.0/30` | `HQ-GW1`: `.2` | `ISP-A`: `.1` | EBGP (`AS 65001 <-> AS 65100`) + IPsec 源目地址 |
| GW2 ↔ ISP-B | `200.2.2.0/30` | `HQ-GW2`: `.2` | `ISP-B`: `.1` | EBGP (`AS 65001 <-> AS 65200`) + IPsec 源目地址 |
| ISP-A ↔ ISP-B | `200.100.0.0/30` | `ISP-A`: `.1` | `ISP-B`: `.2` | 运营商间 EBGP (`AS 65100 <-> AS 65200`) |
| ISP-A ↔ 分支 1 | `200.1.10.0/30` | `ISP-A`: `.1` | `BR1-GW`: `.2` | 分支公网接入（静态默认指向 ISP-A） |
| ISP-B ↔ 分支 2 | `200.2.20.0/30` | `ISP-B`: `.1` | `BR2-GW`: `.2` | 分支公网接入（静态默认指向 ISP-B） |
| `Tunnel0/0/1` (GW1 ↔ BR1) | `172.31.1.0/30` | `HQ-GW1`: `.1` | `BR1-GW`: `.2` | GRE over IPsec，运行 OSPF Area 1 |
| `Tunnel0/0/2` (GW2 ↔ BR2) | `172.31.2.0/30` | `HQ-GW2`: `.1` | `BR2-GW`: `.2` | GRE over IPsec，运行 OSPF Area 2（分支间也可互指备线） |
| 分支 1 内网 | `10.2.10.0/24` | `BR1-GW`: `.254` | `BR1-PC`: `.10` | OSPF Area 1 |
| 分支 2 内网 | `10.3.10.0/24` | `BR2-GW`: `.254` | `BR2-PC`: `.10` | OSPF Area 2 |

> **高可用扩展建议**：在 `BR1-GW` 上可额外建立一条指向 `HQ-GW2` 的备用 `Tunnel0/0/2`（Cost 调大），实现分支 1 在 `HQ-GW1` 或 `ISP-A` 宕机时自动绕行 `HQ-GW2`。

---

## 4. 核心工程设计细节

### 4.1 OSPF / BGP 双点双向重分发防环方案
在 `HQ-GW1` 与 `HQ-GW2` 上执行双向路由引入时，必须通过 **Route-Policy + Tag + 优先级** 阻断路由回灌：
- **OSPF → BGP**：仅匹配总部内网前缀（`10.1.0.0/16`），打上 `Tag 65001`；
- **BGP → OSPF**：配置 `Route-Policy` 明确 `deny` 带有 `Tag 65001` 的路由，仅允许引入公网/远端路由并打上 `Tag 65100`（防止再次从另一台 GW 灌回 BGP）；
- **次优路径预防**：在 `HQ-GW1/GW2` 的 OSPF 进程中保持默认内部优先级（10）与外部 ASE（150），对 IBGP 引入到 OSPF 的路由控制 Cost 与类型（Type 1/Type 2）保持主备清晰，避免内网先学到外部 ASE 后出现次优转发。

### 4.2 BGP 出向与入向流量工程
- **Outbound（出向选路）**：
  - `HQ-GW1` 入向接收 `ISP-A` 路由时，通过 `Route-Policy` 将 `Local_Preference` 设为 `200`（默认 `100`）；
  - `HQ-GW2` 入向接收 `ISP-B` 路由维持 `100`，使总部内网所有出站流量优先经 `HQ-GW1 -> ISP-A` 转发，仅在 `ISP-A` 断链时秒切 `HQ-GW2 -> ISP-B`。
- **Inbound（入向选路）**：
  - `HQ-GW2` 向 `ISP-B` 发布总部公网前缀（示例模拟公网段或汇总网段）时，通过 `apply as-path 65001 65001 additive` 追加 AS 路径长度，使全网运营商视图优选经 `ISP-A` 进入总部；
  - （可选拓展）同运营商双链测试场景中可改用 `apply cost (MED)` 控制对端入口。

### 4.3 GRE over IPsec VPN 与分片调优
- **封装顺序**：内网数据包 → **GRE 封装**（携带 OSPF 组播 Hello/LSA）→ **IPsec ESP 隧道/传输模式加密**。
- **IKMP/IKEv2 + IPsec Profile**：定义对端公网 IP 的 ACL 兴趣流（仅匹配 `protocol gre`），把 `ipsec profile` 直接绑定到 `Tunnel` 接口。
- **关键调优参数**：
  - 在 `Tunnel0/0/1`、`Tunnel0/0/2` 下设置 `mtu 1400`；
  - 在连接内网和隧道的接口下设置 `tcp adjust-mss 1360`（避免大尺寸 TCP 报文叠加 GRE+IPsec 头部超过 1500B 引发公网丢包）。

---

## 5. 实操验证与故障注入清单（待实机完成）

1. **BGP 选路验证**：在 `HQ-GW1` 执行 `display bgp routing-table`，确认首选路径 `LocPrf 200` 指向 `ISP-A`；在 `ISP-B` 上查看去往总部公网前缀的路由，确认优选经 `ISP-A`（`AS_Path` 更短）。
2. **双出口断链切换**：在 `HQ-PC` 持续 `ping` 运营商回环测试地址，将 `HQ-GW1` 上行口 `shutdown`，记录收敛时间与丢包数。
3. **GRE over IPsec 抓包验证**：在 `HQ-GW1 <-> ISP-A` 链路上开启 Wireshark 抓包，保存一张 **只看到 ESP 加密报文、看不到内层 OSPF/ICMP 明文** 的截图至 `verification/`。
4. **防环验证**：刻意删掉 `Route-Policy` Tag 过滤观察路由表次优/震荡现象，再恢复配置并记录验证结果至 `verification/`。
