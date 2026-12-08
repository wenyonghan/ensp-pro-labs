# Lab 01：大型企业高可用园区网设计与部署

> **实验定位**：企业园区网新建（Greenfield）标准工程交付模板（已完成 eNSP Pro 实机搭建与验证）  
> **设备规模**：6 台网络设备（`ensp-lsw` ×4、`ensp-usg` ×1、`ensp-ar` ×1）+ 5 台终端/服务器  
> **核心技术**：`Eth-Trunk (LACP)` · `MSTP 多实例` · `VRRP + Uplink Track` · `分段冗余 DHCP` · `OSPF + BFD` · `USG 安全域/安全策略/NAT`

---

## 1. 拓扑架构与实机画布

![Lab 01 大型企业高可用园区网拓扑](./assets/campus-ha-topology.svg)

<details>
<summary>展开对照 eNSP Pro 实机沙箱画布截图（campus-ha）</summary>

![Lab 01 eNSP Pro 实机画布截图](./assets/campus-ha-screenshot.jpg)

</details>

---

## 2. 核心工程设计决策（Why & Trade-offs）

按「底层互联 → 核心聚合 → 二层防环 → 网关与地址冗余 → 边界安全与快速收敛」五阶段自底向上构建，核心架构取舍如下：

1. **核心横联与边界 Underlay 选型**
   - **二层 Trunk 聚合 + `Vlanif800` 横联**：核心间 `Eth-Trunk 1`（`GE1/0/8-9`，静态 LACP）不改纯三层聚合口，而是保持二层 Trunk 放行业务/管理 VLAN 及专用三层互联 `VLAN 800`（不放行边界 `VLAN 801/802`），兼顾核心间 OSPF/BFD 互通与 VRRP 心跳/二层绕行透传。
   - **核心 Access 对接防火墙三层口**：`FW-EDGE` 上下联保持三层路由口；核心侧以点对点 `VLAN 801 / 802` 的 Access 上行口（`GE1/0/10`）剥离 Tag 对接，与 `FW-EDGE` 构成三方各自拥有 2 个 `Full` 邻居的无单点三层核心三角。
2. **二层防环与网关严格同框**
   - **MSTP 根桥与 VRRP Master 严格同框**：`Instance 1`（`VLAN 10, 99, 100`）主根桥与 VRRP Master 均落在 `CORE-SW1`；`Instance 2`（`VLAN 20`）主根桥与 VRRP Master 均落在 `CORE-SW2`，实现双上行负载分担并彻底消除“二层走左核、三层绕右核”的跨核次优路径。
   - **上行链路 Track 防黑洞与接入防护**：所有作为 Master 的 VRRP 组绑定上行口 `GE1/0/10` Track（`reduce 2`，优先级 `101 → 99`），上行断链立即主动退位；接入终端口统一启用边缘端口与全局 BPDU 保护。
3. **分段冗余 DHCP（Split-Scope）**
   - 两台核心同时为 `VLAN 10 / 20` 提供全 `/24` 地址池，通过互补排除区间实现零冲突高可用：`CORE-SW1` 分配 `.1 ~ .120`（排除 `.121 ~ .253`），`CORE-SW2` 分配 `.121 ~ .240`（排除 `.1 ~ .120` 与 `.241 ~ .253`）。即使在双核心不共享租约库、Backup 也会响应 DHCP Discover 的场景下，仍能杜绝冲突并保证单核宕机时新终端正常入网。
4. **毫秒级三层收敛与防火墙安全解耦**
   - **OSPF + BFD 与静默接口**：`CORE-SW1/2` 与 `FW-EDGE` 在 OSPF Area 0 开启全局 BFD，并对下行网关 `Vlanif10/20/99/100` 配置 `silent-interface` 阻断无谓协议泛洪。
   - **USG 控制面放行与 NAT 解耦**：由于 USG 未内置 `bfd` 服务对象，自定义 UDP `3784` 对象与 `ospf` 一并加入 `local <-> trust` 放行策略；内网上网采用接口 `Easy-IP`（`.2`），DMZ Web 发布单独分配公网 VIP `.6` 做 `nat server`，实现出向 NAT 与入向发布地址解耦。
5. **eNSP Pro 平台实机适配备忘**
   - 严格以实机画布和 `display interface brief` 编号为准（`ensp-lsw` 固定 10 口 `GE1/0/1 ~ GE1/0/10`、`ensp-usg` 为 `GE0/0/0 ~ GE0/0/3`）；新版 `ensp-lsw`（VRPv8）所有配置（含 `stp region-configuration` 域激活）需先 `commit` 再 `save`，且聚合口成员不支持连续范围写法。

---

## 3. 高可用倒换与安全隔离实测结论

> 在 eNSP Pro 单机虚拟化仿真环境下，控制面协议切换（VRRP Track / OSPF / BFD / MSTP）均准确触发，终端长 Ping 丢包窗口包含虚拟化转发面刷表与宿主机调度延迟。

| 测试场景 | 故障注入动作 | 实测结果与收敛表现 | 状态 |
| :--- | :--- | :--- | :---: |
| **TC-01 核心上行断链** | `CORE-SW1` `shutdown GE1/0/10` 后恢复 | `Vlanif10/99/100` 优先级 `101 → 99` 自动退位；断链丢包 **8 个**（`seq 16~23`），回切丢包 **12 个**（`seq 62~73`） | `[x]` |
| **TC-02 核心整机宕机** | 强制关闭 `CORE-SW1` 电源 | `CORE-SW2` OSPF 邻居收敛为 `1`，全部 4 个 VRRP 组升为 `Master`；断电丢包 **10 个**（`seq 10~19`） | `[x]` |
| **TC-03 接入单上行断链** | `ACC-SW1` `shutdown GE1/0/3` | 备用上行口 `GE1/0/4` 在 MSTID `0/1/2` 全部收敛为 `ROOT forwarding`，接入无环切换 | `[x]` |
| **TC-04 DMZ 发布与隔离** | 外网验证 `nat server` 并直 ping `10.10.10.1` | `202.100.1.6:80 → 172.16.10.2:80` 生效；外网直 ping 内网返回 `Destination Net Unreachable` | `[x]` |

👉 **[查看完整实机验证报告与 CLI 证据 → VERIFICATION.md](./VERIFICATION.md)**

---

## 4. 详细工程规划表（LLD，按需展开）

<details>
<summary>展开查看：设备清单与逻辑角色（6 台网络设备）</summary>

| 设备名称 | eNSP Pro 镜像 | 逻辑角色 | LoopBack0 / Router-ID | 管理 IP (VLAN 99) |
| :--- | :--- | :--- | :--- | :--- |
| `CORE-SW1` | `ensp-lsw` | 核心交换机 1（VLAN 10/99/100 主网关） | `10.10.254.1/32` | `10.10.99.252/24` |
| `CORE-SW2` | `ensp-lsw` | 核心交换机 2（VLAN 20 主网关） | `10.10.254.2/32` | `10.10.99.253/24` |
| `ACC-SW1` | `ensp-lsw` | 接入交换机 1（接研发/办公终端） | — | `10.10.99.11/24` |
| `ACC-SW2` | `ensp-lsw` | 接入交换机 2（接内网服务器） | — | `10.10.99.12/24` |
| `FW-EDGE` | `ensp-usg` | 园区边界防火墙（OSPF + BFD + NAT + 策略） | `10.10.254.3/24` | — |
| `AR-ISP` | `ensp-ar` | 运营商互联网边界模拟路由器 | — | — |

</details>

<details>
<summary>展开查看：物理端口互联矩阵（以 eNSP Pro 实机沙箱为准）</summary>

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

</details>

<details>
<summary>展开查看：VLAN、IP、VRRP、MSTP、DHCP 与防火墙策略规划明细</summary>

#### 1. VLAN、IP 与网关冗余规划表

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

#### 2. DHCP Split-Scope 规划

- **VLAN 10（研发部）**：网关 `10.10.10.254`，`CORE-SW1` 分配 `.1 ~ .120`，`CORE-SW2` 分配 `.121 ~ .240`。
- **VLAN 20（办公部）**：网关 `10.10.20.254`，`CORE-SW1` 分配 `.1 ~ .120`，`CORE-SW2` 分配 `.121 ~ .240`。
- **服务器区（`SRV-INT` / `SRV-DMZ` / `SRV-EXT`）**：采用静态 IP。

#### 3. OSPF、BFD 与防火墙策略规划

- **OSPF 进程 `1`（Area 0）**：`CORE-SW1/2`、`FW-EDGE` 开启全局 `bfd` 与 `bfd all-interfaces enable`；核心对下行 `Vlanif10/20/99/100` 开启 `silent-interface`；`FW-EDGE` 配默认路由指向 `202.100.1.1` 并通过 `default-route-advertise` 下发内网。
- **USG 安全策略与 NAT（`FW-EDGE`）**：
  1. `permit_ospf`：`local <-> trust` 放行 `ospf` 与自定义 `bfd`（UDP 目的端口 `3784`）
  2. `trust2untrust`：`trust -> untrust` 放行，配合 `nat-policy` `easyip`
  3. `trust2dmz`：`trust -> dmz` 放行
  4. `untrust2dmz`：`untrust -> 172.16.10.0/24` 放行 `http`，配合 `nat server dmz_web`（`202.100.1.6:80 → 172.16.10.2:80`）

</details>

---

## 5. 归档与本地沙箱说明

> **配置归档约定**：为避免仓库内堆积分散 `.cfg` 文件及繁琐脱敏流程，本实验导出的完整 eNSP Pro 沙箱压缩包 `campus-ha.zip`（内含全部设备原始配置与拓扑定义）直接保存在本地 `lab01-campus-ha/` 目录并由 `.gitignore` 忽略不推送至 GitHub；在线仓库专注呈现架构拓扑、核心设计取舍与实机验证证据。
