# Lab 01：大型企业高可用园区网设计与部署

> **实验定位**：企业园区网新建（Greenfield）标准工程交付模板（已完成 eNSP Pro 实机搭建与验证）  
> **设备规模**：6 台网络设备（`ensp-lsw` ×4、`ensp-usg` ×1、`ensp-ar` ×1）+ 5 台终端/服务器  
> **核心技术**：`Eth-Trunk (LACP)` · `MSTP 多实例` · `VRRP + Uplink Track` · `分段冗余 DHCP` · `OSPF + BFD` · `USG 安全域/安全策略/NAT`

---

## 1. 高层设计（HLD）与业务需求

本实验模拟某中大型企业新建园区网，需满足以下工程级高可用与安全隔离要求：

1. **业务分流与二层防环**：接入层双上行至双核心交换机，通过 **MSTP 多实例**消除二层环路并实现“研发部/内网服务器/管理网走 Core1、办公部走 Core2”的负载分担；接入端口开启边缘端口与全局 BPDU 保护。
2. **网关冗余与防黑洞**：核心层通过 **VRRP** 提供网关冗余，且 **MSTP 根桥与 VRRP Master 严格同框**（避免次优路径）；配置上行接口 Track，确保核心上行断链时网关平滑倒换。
3. **DHCP 高可用**：两台核心采用 **Split-Scope（地址段拆分）** 方式同时提供 DHCP 服务，避免单点故障导致新入网终端无法获取 IP，同时杜绝地址冲突。
4. **毫秒级三层收敛**：核心间（`Eth-Trunk 1` + `Vlanif800`）及核心至边界防火墙运行 **OSPF Area 0 + 全局 BFD**，核心业务网段配置 `silent-interface` 防止无谓协议报文泛洪。
5. **边界安全域隔离与发布**：边界 **USG 防火墙**划分 `Trust / DMZ / Untrust` 三个安全域，实现内网 Easy-IP 代理上网与 DMZ Web 服务器的公网 NAT Server 安全发布。

---

## 2. 物理与逻辑拓扑图

![Lab 01 大型企业高可用园区网拓扑](./topology/campus-ha-topology.svg)

<details>
<summary>展开对照 eNSP Pro 实机沙箱画布截图（campus-ha）</summary>

![Lab 01 eNSP Pro 实机画布截图](./topology/campus-ha-screenshot.jpg)

</details>

---

## 3. 详细设计规划表（LLD）

### 3.1 设备清单与基础角色

| 设备名称 | eNSP Pro 镜像 | 逻辑角色 | LoopBack0 / Router-ID | 管理 IP (VLAN 99) | 实机脱敏配置 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CORE-SW1` | `ensp-lsw` | 核心交换机 1（VLAN 10/99/100 主网关） | `10.10.254.1/32` | `10.10.99.252/24` | [CORE-SW1.cfg](./configs/CORE-SW1.cfg) |
| `CORE-SW2` | `ensp-lsw` | 核心交换机 2（VLAN 20 主网关） | `10.10.254.2/32` | `10.10.99.253/24` | [CORE-SW2.cfg](./configs/CORE-SW2.cfg) |
| `ACC-SW1` | `ensp-lsw` | 接入交换机 1（接研发/办公终端） | — | `10.10.99.11/24` | [ACC-SW1.cfg](./configs/ACC-SW1.cfg) |
| `ACC-SW2` | `ensp-lsw` | 接入交换机 2（接内网服务器） | — | `10.10.99.12/24` | [ACC-SW2.cfg](./configs/ACC-SW2.cfg) |
| `FW-EDGE` | `ensp-usg` | 园区边界防火墙（OSPF + BFD + NAT + 策略） | `10.10.254.3/24` | — | [FW-EDGE.cfg](./configs/FW-EDGE.cfg) |
| `AR-ISP` | `ensp-ar` | 运营商互联网边界模拟路由器 | — | — | [AR-ISP.cfg](./configs/AR-ISP.cfg) |

### 3.2 物理端口互联矩阵（以实机沙箱为准）

> **说明**：以下接口编号与 `campus-ha` eNSP Pro 沙箱完全一致。

| 本端设备 | 本端接口 | 对端设备 | 对端接口 | 链路类型与承载范围 |
| :--- | :--- | :--- | :--- | :--- |
| `CORE-SW1` | `GE1/0/8`, `GE1/0/9` | `CORE-SW2` | `GE1/0/8`, `GE1/0/9` | `Eth-Trunk 1` (`mode lacp-static`)，Trunk 允许 VLAN `10, 20, 99, 100, 800` |
| `ACC-SW1` | `GE1/0/3` | `CORE-SW1` | `GE1/0/1` | Trunk，允许 VLAN `10, 20, 99, 100` |
| `ACC-SW1` | `GE1/0/4` | `CORE-SW2` | `GE1/0/1` | Trunk，允许 VLAN `10, 20, 99, 100` |
| `ACC-SW2` | `GE1/0/1` | `CORE-SW1` | `GE1/0/2` | Trunk，允许 VLAN `10, 20, 99, 100` |
| `ACC-SW2` | `GE1/0/2` | `CORE-SW2` | `GE1/0/2` | Trunk，允许 VLAN `10, 20, 99, 100` |
| `ACC-SW1` | `GE1/0/1` | `PC-RD` | `GE1/0/0` | Access VLAN `10`（`stp edged-port enable`） |
| `ACC-SW1` | `GE1/0/2` | `PC-OA` | `GE1/0/0` | Access VLAN `20`（`stp edged-port enable`） |
| `ACC-SW2` | `GE1/0/10` | `SRV-INT` | `GE1/0/0` | Access VLAN `100`（`stp edged-port enable`） |
| `CORE-SW1` | `GE1/0/10` | `FW-EDGE` | `GE0/0/1` | Access VLAN `801` ↔ USG `Trust` 域三层口 |
| `CORE-SW2` | `GE1/0/10` | `FW-EDGE` | `GE0/0/2` | Access VLAN `802` ↔ USG `Trust` 域三层口 |
| `FW-EDGE` | `GE0/0/3` | `SRV-DMZ` | `GE1/0/0` | USG `DMZ` 域 |
| `FW-EDGE` | `GE0/0/0` | `AR-ISP` | `GE0/0/0` | USG `Untrust` 域 ↔ 公网互联 |
| `AR-ISP` | `GE0/0/1` | `SRV-EXT` | `GE1/0/0` | 外网测试服务器网段 |

### 3.3 VLAN、IP 与网关冗余规划表

| VLAN / 区域 | 用途描述 | 网段 | 核心1 / 本端 IP | 核心2 / 对端 IP | VRRP VRID / VIP | MSTP 实例与根桥 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `VLAN 10` | 研发部（RD） | `10.10.10.0/24` | `CORE-SW1`: `.252` (Pri `101`, Track `GE1/0/10` `-2`) | `CORE-SW2`: `.253` (Pri `100`) | VRID `10` / `.254` | Inst `1` (Root: `CORE-SW1`) |
| `VLAN 20` | 办公部（OA） | `10.10.20.0/24` | `CORE-SW1`: `.252` (Pri `100`) | `CORE-SW2`: `.253` (Pri `101`, Track `GE1/0/10` `-2`) | VRID `20` / `.254` | Inst `2` (Root: `CORE-SW2`) |
| `VLAN 99` | 设备管理网段 | `10.10.99.0/24` | `CORE-SW1`: `.252` (Pri `101`) / `ACC1`: `.11` | `CORE-SW2`: `.253` (Pri `100`) / `ACC2`: `.12` | VRID `99` / `.254` | Inst `1` (Root: `CORE-SW1`) |
| `VLAN 100` | 内网服务器区 | `10.10.100.0/24` | `CORE-SW1`: `.252` (Pri `101`, Track `GE1/0/10` `-2`) | `CORE-SW2`: `.253` (Pri `100`) | VRID `100` / `.254` | Inst `1` (Root: `CORE-SW1`) |
| `VLAN 800` | 核心间三层互联 | `10.10.255.8/30` | `CORE-SW1`: `.9` | `CORE-SW2`: `.10` | — | — |
| `VLAN 801` | Core1 ↔ FW 互联 | `10.10.255.0/30` | `FW-EDGE GE0/0/1`: `.1` | `CORE-SW1 Vlanif801`: `.2` | — | — |
| `VLAN 802` | Core2 ↔ FW 互联 | `10.10.255.4/30` | `FW-EDGE GE0/0/2`: `.5` | `CORE-SW2 Vlanif802`: `.6` | — | — |
| `DMZ` | DMZ 服务器区 | `172.16.10.0/24` | `FW-EDGE GE0/0/3`: `.254` | `SRV-DMZ`: `.2` (GW `.254`) | — | — |
| `Untrust` | 外网互联及 VIP | `202.100.1.0/29` | `FW-EDGE GE0/0/0`: `.2` | `AR-ISP GE0/0/0`: `.1` | NAT Server VIP: `.6` | — |
| `External` | 外网测试服务器 | `114.114.114.0/24` | `AR-ISP GE0/0/1`: `.254` | `SRV-EXT`: `.10` (GW `.254`) | — | — |

### 3.4 DHCP 分段冗余规划（Split-Scope）

- **VLAN 10（研发部）**：网关 `10.10.10.254`
  - `CORE-SW1` 负责分配 `10.10.10.1 ~ 10.10.10.120`（`excluded-ip-address 10.10.10.121 10.10.10.253`）
  - `CORE-SW2` 负责分配 `10.10.10.121 ~ 10.10.10.240`（`excluded-ip-address 10.10.10.1 10.10.10.120` 与 `.241~.253`）
- **VLAN 20（办公部）**：网关 `10.10.20.254`
  - `CORE-SW1` 负责分配 `10.10.20.1 ~ 10.10.20.120`（保留逻辑同上）
  - `CORE-SW2` 负责分配 `10.10.20.121 ~ 10.10.20.240`（保留逻辑同上）
- **服务器区（`SRV-INT` / `SRV-DMZ` / `SRV-EXT`）**：采用静态 IP，保证服务地址固定。

### 3.5 OSPF、BFD 与防火墙策略规划

- **OSPF 进程 `1`（Area 0）**：
  - 参与设备：`CORE-SW1`、`CORE-SW2`、`FW-EDGE`
  - 开启全局 `bfd` 并在 `ospf 1` 中配置 `bfd all-interfaces enable`
  - 核心交换机对 `Vlanif10`、`Vlanif20`、`Vlanif99`、`Vlanif100` 配置 `silent-interface`
  - `FW-EDGE` 宣告 `LoopBack0` 与互联接口网段，并下发默认路由 `default-route-advertise`（配合自身去往 `202.100.1.1` 的静态默认路由）
- **USG 安全策略与 NAT（`FW-EDGE`）**：
  1. `permit_ospf`：允许 `local <-> trust` 的 `ospf` 与自定义 `bfd` 对象（`udp destination-port 3784`）
  2. `trust2untrust`：允许 `trust -> untrust` 访问外网，配合 `nat-policy` `easyip` 做源地址转换
  3. `trust2dmz`：允许 `trust -> dmz` 互访
  4. `untrust2dmz`：允许 `untrust` 访问 `172.16.10.0/24` 的 `http` 服务，配合 `nat server dmz_web` 将 `202.100.1.6:80` 映射至 `172.16.10.2:80`

---

## 4. 搭建思路与实机验证入口

- **实机搭建思路**：按「底层互联 → 核心聚合 → 二层 MSTP → 网关/DHCP/OSPF → 边界安全/NAT/BFD」五阶段自底向上构建，详见 [Lab 01 实机搭建思路与关键设计笔记](./BUILD_NOTES.md)。
- **实机验证记录**：全部 7 项基线巡检与 4 项高可用倒换测试均已完成并留存完整 CLI 输出，详见 [Lab 01 验证清单与实测记录](./verification/CHECKLIST.md)。
