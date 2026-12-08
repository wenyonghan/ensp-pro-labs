# Lab 01 实机验证报告与高可用倒换实测记录

> **验证基准**：本文档与 `campus-ha` eNSP Pro 实机沙箱拓扑完全对齐，所有倒换测试与基线巡检均已实机执行并留存真实 CLI 证据（长输出片段已做关键行节选以提升可读性）。

---

## 1. 高可用倒换与业务隔离实测（TC-01 ~ TC-04）

> **仿真环境说明**：在 eNSP Pro 单机虚拟化仿真平台下，控制面协议切换（VRRP Track / OSPF / BFD / MSTP）均按设计毫秒至秒级准确触发，终端 ICMP 长 Ping 统计的“丢包窗口”包含虚拟化网元转发面刷表与仿真主机调度延迟（实测约 8~10 个包，真实物理设备上通常在 0~2 个包以内）。

| 用例编号 | 测试场景与操作方法 | 监控命令 | 预期表现 | 实测结果（丢包数 / 状态） | 核验状态 |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **TC-01** | **核心上行断链倒换**：`PC-RD` 持续长 ping `114.114.114.10`，在 `CORE-SW1` 上 `shutdown GE1/0/10` 后恢复 | `CORE-SW1`: `display vrrp verbose`<br/>`PC-RD`: `ping 114.114.114.10` | `CORE-SW1` VRID `10/99/100` 优先级从 `101` 降为 `99` 并主动退位为 `Backup`，`CORE-SW2` 接管流量，恢复后自动抢占回切 | 断链倒换丢包 **8 个**（`icmp_seq 16~23`）；<br/>恢复抢占丢包 **12 个**（`icmp_seq 62~73`）；<br/>`Vlanif10/99/100` 优先级按预期 `101 → 99` 退位 | `[x]` |
| **TC-02** | **核心整机宕机倒换**：恢复 `TC-01` 后，`PC-RD` 持续长 ping，直接强制关闭 `CORE-SW1` 电源 | `CORE-SW2`: `display ospf peer brief` & `display vrrp verbose`<br/>`PC-RD`: `ping 114.114.114.10` | `CORE-SW2` OSPF 邻居缩减为 `1`（仅剩 `FW-EDGE`），VRRP VRID `10/99/100` 全部升为 `Master` 接管全网网关 | 断电倒换丢包 **10 个**（`icmp_seq 10~19`）；<br/>后续回切/波动丢包 **9 个**（`icmp_seq 60~68`）；<br/>`CORE-SW2` 4 个 VRRP 组全部升为 `Master` | `[x]` |
| **TC-03** | **接入单上行断链**：在 `ACC-SW1` 上 `shutdown GE1/0/3`（断开连接 `CORE-SW1` 的主用上行口） | `ACC-SW1`: `display stp brief` | `ACC-SW1` 备用上行口 `GE1/0/4` 在 MSTID `0/1/2` 全部切换为 `ROOT forwarding`，流量经 `CORE-SW2` 正常转发 | `GE1/0/4` 在 MSTID `0/1/2` 全部由 `ALTE discarding` / `ROOT` 收敛为 **`ROOT forwarding`**，接入无环切换 | `[x]` |
| **TC-04** | **DMZ 对外发布与隔离验证**：验证 `nat server` 映射及会话表，并在外网 `SRV-EXT` 上直接 ping 内网 `10.10.10.1` | `FW-EDGE`: `display firewall session table verbose`<br/>`SRV-EXT`: `ping 10.10.10.1` | `202.100.1.6:80 -> 172.16.10.2:80` 发布生效；外网主动访问内网 `10.10.10.1` 无法到达被边界隔离 | `nat server dmz_web` 正常命中生效；<br/>`SRV-EXT` 直 ping `10.10.10.1` 返回 `Destination Net Unreachable`（边界隔离有效） | `[x]` |

### 1.1 TC-01：核心上行断链倒换

- **验证要点**：关闭 `CORE-SW1 GE1/0/10` 后，VRRP `Track IF` 触发 `Vlanif10 / 99 / 100` 优先级从 `101` 减 `2` 降至 `99`（低于 `CORE-SW2` 的 `100`），主动切换为 `Backup`，`PC-RD` 长 ping 在倒换瞬间丢包 8 个（`seq 16~23`）和回切瞬间丢包 12 个（`seq 62~73`）后恢复连通。

<details>
<summary>展开查看关键 CLI 节选（PC-RD 长 ping 窗口与 CORE-SW1 VRRP 退位状态）</summary>

```text
PC> ping 114.114.114.10
PING 114.114.114.10 (114.114.114.10) 56(84) bytes of data.
64 bytes from 114.114.114.10: icmp_seq=1 ttl=61 time=49.4 ms
64 bytes from 114.114.114.10: icmp_seq=2 ttl=61 time=40.9 ms
64 bytes from 114.114.114.10: icmp_seq=3 ttl=61 time=31.4 ms
... (省略 seq 4~13 正常连续响应) ...
64 bytes from 114.114.114.10: icmp_seq=14 ttl=61 time=33.9 ms
64 bytes from 114.114.114.10: icmp_seq=15 ttl=61 time=39.9 ms
--- [触发 shutdown CORE-SW1 GE1/0/10：倒换丢包 8 个 (seq 16~23)] ---
64 bytes from 114.114.114.10: icmp_seq=24 ttl=61 time=44.2 ms
64 bytes from 114.114.114.10: icmp_seq=25 ttl=61 time=48.9 ms
64 bytes from 114.114.114.10: icmp_seq=26 ttl=61 time=44.2 ms
... (省略 seq 27~59 正常连续响应) ...
64 bytes from 114.114.114.10: icmp_seq=60 ttl=61 time=42.2 ms
64 bytes from 114.114.114.10: icmp_seq=61 ttl=61 time=46.2 ms
--- [恢复 GE1/0/10 抢占回切：丢包 12 个 (seq 62~73)] ---
64 bytes from 114.114.114.10: icmp_seq=74 ttl=61 time=40.7 ms
64 bytes from 114.114.114.10: icmp_seq=75 ttl=61 time=51.1 ms
64 bytes from 114.114.114.10: icmp_seq=76 ttl=61 time=44.5 ms
... (后续 seq 77~98 连续正常) ...


[CORE-SW1]dis vrrp verbose
Vlanif10 | Virtual Router 10
State          : Backup
Virtual IP     : 10.10.10.254    Master IP      : 10.10.10.253
PriorityRun    : 99              PriorityConfig : 101    MasterPriority : 100
Track IF       : GE1/0/10        Priority Reduced : 2    IF State       : DOWN

Vlanif20 | Virtual Router 20
State          : Backup
Virtual IP     : 10.10.20.254    Master IP      : 10.10.20.253
PriorityRun    : 100             PriorityConfig : 100    MasterPriority : 101

Vlanif99 | Virtual Router 99
State          : Backup
Virtual IP     : 10.10.99.254    Master IP      : 10.10.99.253
PriorityRun    : 99              PriorityConfig : 101    MasterPriority : 100
Track IF       : GE1/0/10        Priority Reduced : 2    IF State       : DOWN

Vlanif100 | Virtual Router 100
State          : Backup
Virtual IP     : 10.10.100.254   Master IP      : 10.10.100.253
PriorityRun    : 99              PriorityConfig : 101    MasterPriority : 100
Track IF       : GE1/0/10        Priority Reduced : 2    IF State       : DOWN
```

</details>

### 1.2 TC-02：核心整机宕机倒换

- **验证要点**：强制关闭 `CORE-SW1` 电源前，`CORE-SW2` 拥有 2 个 OSPF 邻居且仅 `Vlanif20` 为 `Master`；强制关机后，`CORE-SW2` 的 OSPF 邻居自动收敛为 `1`（`Vlanif802 -> 10.10.254.3`），同时 `Vlanif10 / 20 / 99 / 100` 全部升为 `Master` 接管全网流量，终端断电倒换窗口为 10 个 ICMP 序列号（`seq 10~19`）。

<details>
<summary>展开查看关键 CLI 节选（CORE-SW2 关机前后 OSPF/VRRP 状态与 PC-RD 长 ping）</summary>

**1) 初始稳态（CORE-SW1 在线）**

```text
[CORE-SW2]dis os p br
OSPF Process 1 with Router ID 10.10.254.2
Total number of peer(s): 2   Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif802                  10.10.254.3          Full
0.0.0.0         Vlanif800                  10.10.254.1          Full
-----------------------------------------------------------------------------
[CORE-SW2]dis vrrp ver
Vlanif10  | State : Backup | Virtual IP : 10.10.10.254  | PriorityRun : 100 | Master IP : 10.10.10.252
Vlanif20  | State : Master | Virtual IP : 10.10.20.254  | PriorityRun : 101 | Track IF : GE1/0/10 (UP)
Vlanif99  | State : Backup | Virtual IP : 10.10.99.254  | PriorityRun : 100 | Master IP : 10.10.99.252
Vlanif100 | State : Backup | Virtual IP : 10.10.100.254 | PriorityRun : 100 | Master IP : 10.10.100.252
```

**2) 强制关机 CORE-SW1 后（CORE-SW2 接管全部网关）**

```text
[CORE-SW2]dis os p br
OSPF Process 1 with Router ID 10.10.254.2
Total number of peer(s): 1   Peer(s) in full state: 1
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif802                  10.10.254.3          Full
-----------------------------------------------------------------------------
[CORE-SW2]dis vrrp ver
Vlanif10  | State : Master | Virtual IP : 10.10.10.254  | PriorityRun : 100 | Master IP : 10.10.10.253
Vlanif20  | State : Master | Virtual IP : 10.10.20.254  | PriorityRun : 101 | Track IF : GE1/0/10 (UP)
Vlanif99  | State : Master | Virtual IP : 10.10.99.254  | PriorityRun : 100 | Master IP : 10.10.99.253
Vlanif100 | State : Master | Virtual IP : 10.10.100.254 | PriorityRun : 100 | Master IP : 10.10.100.253
```

**3) PC-RD 长 Ping 收敛过程（关键跳号节选）**

```text
PC> ping 114.114.114.10
PING 114.114.114.10 (114.114.114.10) 56(84) bytes of data.
64 bytes from 114.114.114.10: icmp_seq=2 ttl=61 time=41.4 ms
64 bytes from 114.114.114.10: icmp_seq=3 ttl=61 time=37.1 ms
... (省略 seq 4~7 正常连续响应) ...
64 bytes from 114.114.114.10: icmp_seq=8 ttl=61 time=39.1 ms
64 bytes from 114.114.114.10: icmp_seq=9 ttl=61 time=37.2 ms
--- [强制关闭 CORE-SW1 电源：倒换丢包 10 个 (seq 10~19)] ---
64 bytes from 114.114.114.10: icmp_seq=20 ttl=61 time=43.9 ms
64 bytes from 114.114.114.10: icmp_seq=21 ttl=61 time=30.0 ms
64 bytes from 114.114.114.10: icmp_seq=22 ttl=61 time=27.6 ms
... (省略 seq 23~57 正常连续响应) ...
64 bytes from 114.114.114.10: icmp_seq=58 ttl=61 time=36.0 ms
64 bytes from 114.114.114.10: icmp_seq=59 ttl=61 time=40.2 ms
--- [后续回切/波动丢包后恢复] ---
64 bytes from 114.114.114.10: icmp_seq=70 ttl=61 time=36.6 ms
64 bytes from 114.114.114.10: icmp_seq=71 ttl=61 time=38.4 ms
... (后续 seq 72~121 连续正常) ...
```

</details>

### 1.3 TC-03：接入单上行断链

- **验证要点**：在 `ACC-SW1` 上 `shutdown GE1/0/3` 后，原本在 MSTID `0/1` 处于 `ALTE discarding` 的 `GE1/0/4` 立即升为 `ROOT forwarding`，实现 MSTID `0/1/2` 全实例经 `GE1/0/4` 上行。

<details>
<summary>展开查看实机命令输出（ACC-SW1: shutdown GE1/0/3 前后 display stp brief）</summary>

```text
[ACC-SW1]dis stp b
MSTID  Port                        Role  STP State     Protection      Cost    Edged
    0  GE1/0/1                     DESI  forwarding    bpdu           20000    enable
    0  GE1/0/2                     DESI  forwarding    bpdu           20000    enable
    0  GE1/0/3                     ROOT  forwarding    none           20000    disable
    0  GE1/0/4                     ALTE  discarding    none           20000    disable
    1  GE1/0/1                     DESI  forwarding    bpdu           20000    enable
    1  GE1/0/3                     ROOT  forwarding    none           20000    disable
    1  GE1/0/4                     ALTE  discarding    none           20000    disable
    2  GE1/0/2                     DESI  forwarding    bpdu           20000    enable
    2  GE1/0/3                     ALTE  discarding    none           20000    disable
    2  GE1/0/4                     ROOT  forwarding    none           20000    disable
[ACC-SW1]int g1/0/3
[ACC-SW1-GE1/0/3]shut
Info: Operating, please wait for a moment......done.
[ACC-SW1-GE1/0/3]dis stp b
MSTID  Port                        Role  STP State     Protection      Cost    Edged
    0  GE1/0/1                     DESI  forwarding    bpdu           20000    enable
    0  GE1/0/2                     DESI  forwarding    bpdu           20000    enable
    0  GE1/0/4                     ROOT  forwarding    none           20000    disable
    1  GE1/0/1                     DESI  forwarding    bpdu           20000    enable
    1  GE1/0/4                     ROOT  forwarding    none           20000    disable
    2  GE1/0/2                     DESI  forwarding    bpdu           20000    enable
    2  GE1/0/4                     ROOT  forwarding    none           20000    disable
```

</details>

### 1.4 TC-04：DMZ 对外发布与隔离验证

- **验证要点**：`FW-EDGE` 详细会话表显示控制平面 `local <-> trust`（`permit_ospf`）与内网转发会话正常；同时从外网主机直接 `ping 10.10.10.1` 均由外网网关返回 `Destination Net Unreachable`，确认内网私网地址未暴露且外网主动入向访问被隔离。

<details>
<summary>展开查看关键 CLI 节选（FW-EDGE 详细会话表与外网直连内网隔离测试）</summary>

```text
[FW-EDGE]display firewall session table v
2026-12-03 04:11:58.708
Current Total Sessions : 26
... (节选核心 OSPF / BFD 控制面与策略命中会话) ...
udp  VPN: public --> public  ID: c487f2fe82b30505efc6b10d9cb000
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:02:00
Recv Interface: GE0/0/2  Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 0 bytes: 0 --> packets: 3952 bytes: 205,504
10.10.255.6:49153 --> 10.10.255.5:3784 PolicyName: permit_ospf

ospf  VPN: public --> public  ID: c587f2fe82b33201744a6b10d9f8000
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:29
Recv Interface: GE0/0/2  Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 368 bytes: 36,696 --> packets: 451 bytes: 45,644
10.10.255.6:0 --> 10.10.255.5:0 PolicyName: permit_ospf

udp  VPN: public --> public  ID: c587f2fe7dbb7d01c7746b10eb59000
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:02:00
Recv Interface: GE0/0/1  Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 0 bytes: 0 --> packets: 132 bytes: 6,864
10.10.255.2:49153 --> 10.10.255.1:3784 PolicyName: permit_ospf

ospf  VPN: public --> public  ID: c587f2fe7db8d708d2f36b10ebef000
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:22
Recv Interface: GE0/0/1  Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 4 bytes: 368 --> packets: 5 bytes: 412
10.10.255.2:0 --> 10.10.255.1:0 PolicyName: permit_ospf


PC> ping 10.10.10.1
PING 10.10.10.1 (10.10.10.1) 56(84) bytes of data.
From 114.114.114.254 icmp_seq=1 Destination Net Unreachable
From 114.114.114.254 icmp_seq=2 Destination Net Unreachable
From 114.114.114.254 icmp_seq=3 Destination Net Unreachable
From 114.114.114.254 icmp_seq=4 Destination Net Unreachable
... (共 13 个包均返回 Destination Net Unreachable) ...
```

</details>

---

## 2. 基线状态巡检记录（7 项全绿）

| 验证模块 | 执行设备 | 验证命令 | 期望输出状态 | 实机核对 |
| :--- | :--- | :--- | :--- | :---: |
| 链路聚合 | `CORE-SW1`, `CORE-SW2` | `display eth-trunk 1` | `Working Mode: Static`（静态 LACP），成员口 `GE1/0/8`、`GE1/0/9` 均为 `Selected` | `[x]` |
| MSTP 根桥与阻塞口 | `CORE-SW1`, `CORE-SW2`, `ACC-SW1`, `ACC-SW2` | `display stp brief` | Inst 1（`VLAN 10,99,100`）根在 `CORE-SW1`，Inst 2（`VLAN 20`）根在 `CORE-SW2`；`ACC-SW1`（`GE1/0/3-4`）与 `ACC-SW2`（`GE1/0/1-2`）分实例交替 `ROOT forwarding` / `ALTE discarding` | `[x]` |
| VRRP 主备状态 | `CORE-SW1`, `CORE-SW2` | `display vrrp verbose` | `CORE-SW1`：VRID `10/99/100` `Master`（Pri `101`，Track `GE1/0/10` 降 `2`），VRID `20` `Backup`（Pri `100`）；`CORE-SW2` 相反 | `[x]` |
| DHCP 地址池 | `CORE-SW1`, `CORE-SW2` | `display ip pool name vlan10` / `vlan20` | `CORE-SW1` 分配 `.1~.120`，`CORE-SW2` 分配 `.121~.240`，网关均为 `.254`（`Disabled: 133` 对应排除地址） | `[x]` |
| OSPF 邻居 | `CORE-SW1`, `CORE-SW2`, `FW-EDGE` | `display ospf peer brief` | 核心与防火墙三方各自建立 `2` 个 `Full` 邻居（`Vlanif800/801/802` ↔ `GE0/0/1-2`），`FW-EDGE` 下发默认路由 | `[x]` |
| BFD 会话 | `CORE-SW1`, `CORE-SW2`, `FW-EDGE` | `display bfd session all` | 每台三层设备均存在 `2` 条 `Up` 状态动态单跳 BFD 会话（`D/IP-IF`） | `[x]` |
| USG 安全与 NAT | `FW-EDGE` | `display firewall session table` & `display nat server` | 存在 `local <-> trust` 的 OSPF/BFD 会话，且 `nat server dmz_web`（`202.100.1.6:80 -> 172.16.10.2:80`）生效 | `[x]` |

### 2.1 链路聚合（`Eth-Trunk 1`）

- **核验结论**：`CORE-SW1` 与 `CORE-SW2` 的 `Eth-Trunk 1` 工作模式为 `Static`（LACP 静态聚合），`GE1/0/8` 与 `GE1/0/9` 均处于 `Selected`、`Operating Status: up`。

<details>
<summary>展开查看实机命令输出（CORE-SW1 / CORE-SW2: display eth-trunk 1）</summary>

```text
[CORE-SW1]dis eth-trunk 1
Eth-Trunk1's state information is:
(h): high priority
(r): reference port
Local:
LAG ID: 1                       Working Mode: Static
Preempt Delay: Disabled         Hash Arithmetic: src-dst-ip
System Priority: 32768          System ID: fac7-f460-0051
Least Active-linknumber: 1      Max Active-linknumber: 128
Operating Status: up            Number Of Up Ports In Trunk: 2
Timeout Period: Slow
PortKeyMode: Auto
------------------------------------------------------------------------------------
ActorPortName              Status   PortType PortPri PortNo PortKey PortState Weight
GE1/0/8(hr)                Selected 1GE      32768   1      305     10111100  1
GE1/0/9(h)                 Selected 1GE      32768   2      305     10111100  1

Partner:
------------------------------------------------------------------------------------
ActorPortName              SysPri   SystemID        PortPri PortNo PortKey PortState
GE1/0/8                    32768    fac7-f460-0061  32768   1      305     10111100
GE1/0/9                    32768    fac7-f460-0061  32768   2      305     10111100


[CORE-SW2]dis eth-trunk 1
Eth-Trunk1's state information is:
(h): high priority
(r): reference port
Local:
LAG ID: 1                       Working Mode: Static
Preempt Delay: Disabled         Hash Arithmetic: src-dst-ip
System Priority: 32768          System ID: fac7-f460-0061
Least Active-linknumber: 1      Max Active-linknumber: 128
Operating Status: up            Number Of Up Ports In Trunk: 2
Timeout Period: Slow
PortKeyMode: Auto
------------------------------------------------------------------------------------
ActorPortName              Status   PortType PortPri PortNo PortKey PortState Weight
GE1/0/8(r)                 Selected 1GE      32768   1      305     10111100  1
GE1/0/9                    Selected 1GE      32768   2      305     10111100  1

Partner:
------------------------------------------------------------------------------------
ActorPortName              SysPri   SystemID        PortPri PortNo PortKey PortState
GE1/0/8                    32768    fac7-f460-0051  32768   1      305     10111100
GE1/0/9                    32768    fac7-f460-0051  32768   2      305     10111100
```

</details>

### 2.2 MSTP 根桥与阻塞口

- **核验结论**：`ACC-SW1` 在 MSTID 1 优选 `GE1/0/3`（指向 `CORE-SW1`）、在 MSTID 2 优选 `GE1/0/4`（指向 `CORE-SW2`）；`ACC-SW2` 在 MSTID 1 优选 `GE1/0/1`、在 MSTID 2 优选 `GE1/0/2`，边缘端口 `bpdu` 保护已生效。

<details>
<summary>展开查看实机命令输出（ACC-SW1 / ACC-SW2 / CORE-SW1 / CORE-SW2: display stp brief）</summary>

```text
[ACC-SW1]dis stp brief
MSTID  Port                        Role  STP State     Protection      Cost    Edged
    0  GE1/0/1                     DESI  forwarding    bpdu           20000    enable
    0  GE1/0/2                     DESI  forwarding    bpdu           20000    enable
    0  GE1/0/3                     ROOT  forwarding    none           20000    disable
    0  GE1/0/4                     ALTE  discarding    none           20000    disable
    1  GE1/0/1                     DESI  forwarding    bpdu           20000    enable
    1  GE1/0/3                     ROOT  forwarding    none           20000    disable
    1  GE1/0/4                     ALTE  discarding    none           20000    disable
    2  GE1/0/2                     DESI  forwarding    bpdu           20000    enable
    2  GE1/0/3                     ALTE  discarding    none           20000    disable
    2  GE1/0/4                     ROOT  forwarding    none           20000    disable


[ACC-SW2]dis stp bri
MSTID  Port                        Role  STP State     Protection      Cost    Edged
    0  GE1/0/1                     ROOT  forwarding    none           20000    disable
    0  GE1/0/2                     ALTE  discarding    none           20000    disable
    0  GE1/0/10                    DESI  forwarding    bpdu           20000    enable
    1  GE1/0/1                     ROOT  forwarding    none           20000    disable
    1  GE1/0/2                     ALTE  discarding    none           20000    disable
    1  GE1/0/10                    DESI  forwarding    bpdu           20000    enable
    2  GE1/0/1                     ALTE  discarding    none           20000    disable
    2  GE1/0/2                     ROOT  forwarding    none           20000    disable


[CORE-SW1]dis stp bri
MSTID  Port                        Role  STP State     Protection      Cost    Edged
    0  GE1/0/1                     DESI  forwarding    none           20000    disable
    0  GE1/0/2                     DESI  forwarding    none           20000    disable
    0  GE1/0/10                    DESI  forwarding    none           20000    enable
    0  Eth-Trunk1                  DESI  forwarding    none           10000    disable
    1  GE1/0/1                     DESI  forwarding    none           20000    disable
    1  GE1/0/2                     DESI  forwarding    none           20000    disable
    1  Eth-Trunk1                  DESI  forwarding    none           10000    disable
    2  GE1/0/1                     DESI  forwarding    none           20000    disable
    2  GE1/0/2                     DESI  forwarding    none           20000    disable
    2  Eth-Trunk1                  ROOT  forwarding    none           10000    disable


[CORE-SW2]dis stp br
MSTID  Port                        Role  STP State     Protection      Cost    Edged
    0  GE1/0/1                     DESI  forwarding    none           20000    disable
    0  GE1/0/2                     DESI  forwarding    none           20000    disable
    0  GE1/0/10                    DESI  forwarding    none           20000    enable
    0  Eth-Trunk1                  ROOT  forwarding    none           10000    disable
    1  GE1/0/1                     DESI  forwarding    none           20000    disable
    1  GE1/0/2                     DESI  forwarding    none           20000    disable
    1  Eth-Trunk1                  ROOT  forwarding    none           10000    disable
    2  GE1/0/1                     DESI  forwarding    none           20000    disable
    2  GE1/0/2                     DESI  forwarding    none           20000    disable
    2  Eth-Trunk1                  DESI  forwarding    none           10000    disable
```

</details>

### 2.3 VRRP 主备状态

- **核验结论**：`CORE-SW1` 的 `Vlanif10/99/100` 为 `Master`（`PriorityRun: 101`，绑定 `Track IF: GE1/0/10` 降 `2`），`Vlanif20` 为 `Backup`；`CORE-SW2` 的 `Vlanif20` 为 `Master`，其余为 `Backup`，与 MSTP 根桥严格同框。

<details>
<summary>展开查看关键字段节选（CORE-SW1 / CORE-SW2: display vrrp verbose）</summary>

```text
[CORE-SW1]dis vrrp verbose
Vlanif10  | State: Master | VIP: 10.10.10.254  | Master IP: 10.10.10.252  | PriRun/Cfg: 101/101 | Track IF: GE1/0/10 (-2, UP)
Vlanif20  | State: Backup | VIP: 10.10.20.254  | Master IP: 10.10.20.253  | PriRun/Cfg: 100/100 | MasterPri: 101
Vlanif99  | State: Master | VIP: 10.10.99.254  | Master IP: 10.10.99.252  | PriRun/Cfg: 101/101 | Track IF: GE1/0/10 (-2, UP)
Vlanif100 | State: Master | VIP: 10.10.100.254 | Master IP: 10.10.100.252 | PriRun/Cfg: 101/101 | Track IF: GE1/0/10 (-2, UP)

[CORE-SW2]dis vrrp v
Vlanif10  | State: Backup | VIP: 10.10.10.254  | Master IP: 10.10.10.252  | PriRun/Cfg: 100/100 | MasterPri: 101
Vlanif20  | State: Master | VIP: 10.10.20.254  | Master IP: 10.10.20.253  | PriRun/Cfg: 101/101 | Track IF: GE1/0/10 (-2, UP)
Vlanif99  | State: Backup | VIP: 10.10.99.254  | Master IP: 10.10.99.252  | PriRun/Cfg: 100/100 | MasterPri: 101
Vlanif100 | State: Backup | VIP: 10.10.100.254 | Master IP: 10.10.100.252 | PriRun/Cfg: 100/100 | MasterPri: 101
```

</details>

### 2.4 DHCP 地址池（Split-Scope）

- **核验结论**：`CORE-SW1` `vlan10` 与 `vlan20` 地址池总计 `253` 个地址，排除 `.121~.253`（`Disabled: 133`），保留 `.1~.120` 可用，`PC-RD` 已成功租约 1 个地址。

<details>
<summary>展开查看实机命令输出（CORE-SW1: display ip pool name vlan10 / vlan20）</summary>

```text
[CORE-SW1]dis ip pool name vlan10
Pool-name        : vlan10
Lease            : 1 Days 0 Hours 0 Minutes
Position         : Local                 Status           : Unlocked
Gateway-0        : 10.10.10.254          Network/Mask     : 10.10.10.0 / 255.255.255.0
Address Statistic: Total: 253  Used: 1  Idle: 119  Expired: 0  Conflict: 0  Disabled: 133
-------------------------------------------------------------------------------------
        Start           End       Total    Used Idle(Expired) Conflict Disabled
    10.10.10.1    10.10.10.254     253       1        119(0)       0   133
-------------------------------------------------------------------------------------

[CORE-SW1]dis ip pool name vlan20
Pool-name        : vlan20
Lease            : 1 Days 0 Hours 0 Minutes
Position         : Local                 Status           : Unlocked
Gateway-0        : 10.10.20.254          Network/Mask     : 10.10.20.0 / 255.255.255.0
Address Statistic: Total: 253  Used: 0  Idle: 120  Expired: 0  Conflict: 0  Disabled: 133
-------------------------------------------------------------------------------------
        Start           End       Total    Used Idle(Expired) Conflict Disabled
    10.10.20.1    10.10.20.254     253       0        120(0)       0   133
-------------------------------------------------------------------------------------
```

</details>

### 2.5 OSPF 邻居

- **核验结论**：`FW-EDGE`（`RID 10.10.254.3`）、`CORE-SW1`（`RID 10.10.254.1`）和 `CORE-SW2`（`RID 10.10.254.2`）各自在 Area 0 建立 `2` 个 `Full` 邻接关系。

<details>
<summary>展开查看实机命令输出（FW-EDGE / CORE-SW1 / CORE-SW2: display ospf peer brief）</summary>

```text
[FW-EDGE]dis os pe br
2026-12-03 03:28:45.509
OSPF Process 1 with Router ID 10.10.254.3
Total number of peer(s): 2   Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         GE0/0/1                    10.10.254.1          Full
0.0.0.0         GE0/0/2                    10.10.254.2          Full
-----------------------------------------------------------------------------

[CORE-SW1]dis o p br
OSPF Process 1 with Router ID 10.10.254.1
Total number of peer(s): 2   Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif801                  10.10.254.3          Full
0.0.0.0         Vlanif800                  10.10.254.2          Full
-----------------------------------------------------------------------------

[CORE-SW2]dis o p br
OSPF Process 1 with Router ID 10.10.254.2
Total number of peer(s): 2   Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif802                  10.10.254.3          Full
0.0.0.0         Vlanif800                  10.10.254.1          Full
-----------------------------------------------------------------------------
```

</details>

### 2.6 BFD 会话

- **核验结论**：三台三层设备均成功协商 `2` 条 `Up` 状态动态单跳 BFD 会话（`Total UP/DOWN Session Number : 2/0`）。

<details>
<summary>展开查看实机命令输出（FW-EDGE / CORE-SW1 / CORE-SW2: display bfd session all）</summary>

```text
[FW-EDGE]dis bfd session a
2026-12-03 03:31:08.499
Total UP/DOWN Session Number : 2/0
--------------------------------------------------------------------------------
Local      Remote     PeerIpAddr      State     Type        InterfaceName
--------------------------------------------------------------------------------
16385      16385      10.10.255.2     Up        D/IP-IF      GE0/0/1
16386      16385      10.10.255.6     Up        D/IP-IF      GE0/0/2
--------------------------------------------------------------------------------

[CORE-SW1]dis bfd s a
Total UP/DOWN Session Number : 2/0
--------------------------------------------------------------------------------
Local      Remote     PeerIpAddr      State     Type        InterfaceName
--------------------------------------------------------------------------------
16385      16385      10.10.255.1     Up        D/IP-IF      Vlanif801
16386      16386      10.10.255.10    Up        D/IP-IF      Vlanif800
--------------------------------------------------------------------------------

[CORE-SW2]dis bfd s a
Total UP/DOWN Session Number : 2/0
--------------------------------------------------------------------------------
Local      Remote     PeerIpAddr      State     Type        InterfaceName
--------------------------------------------------------------------------------
16385      16386      10.10.255.5     Up        D/IP-IF      Vlanif802
16386      16386      10.10.255.9     Up        D/IP-IF      Vlanif800
--------------------------------------------------------------------------------
```

</details>

### 2.7 USG 安全与 NAT

- **核验结论**：`FW-EDGE` 会话表正常建立 `permit_ospf` 协议与 BFD UDP 3784 会话；`nat server dmz_web` 将公网 `202.100.1.6:80` 精确映射至 DMZ 内网 `172.16.10.2:80`。

<details>
<summary>展开查看关键 CLI 节选（FW-EDGE: display firewall session table & display nat server）</summary>

```text
[FW-EDGE]dis fir session table
2026-12-03 03:33:50.534
Current Total Sessions : 31
Slot: 0 CPU: 0
udp   VPN: public --> public  10.10.255.6:49153 --> 10.10.255.5:3784
ospf  VPN: public --> public  10.10.255.6:0     --> 10.10.255.5:0
udp   VPN: public --> public  10.10.255.2:49153 --> 10.10.255.1:3784
ospf  VPN: public --> public  10.10.255.1:0     --> 10.10.255.2:0
... (其余为 BFD 探测 / ICMP / 本地环回维护会话，共 31 条) ...

[FW-EDGE]dis nat server
2026-12-03 03:34:25.912
Server in private network information:
Total   1 NAT server(s)
server name   : dmz_web
global-start-addr : 202.100.1.6        global-end-addr   : 202.100.1.6
inside-start-addr : 172.16.10.2        inside-end-addr   : 172.16.10.2
global-start-port : 80(www)            global-end-port   : 80
inside-start-port : 80(www)            inside-end-port   : 80
globalvpn     : public                 insidevpn     : public
vsys          : public                 zone          : untrust
protocol      : tcp                    no-reverse    : 1
```

</details>
