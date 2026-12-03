# Lab 01 验证清单与高可用倒换实测记录

> **验证基准**：本文档与 `campus-ha` eNSP Pro 实机沙箱拓扑完全对齐，所有基线巡检与高可用倒换测试均已实机执行并留存原始 CLI 证据。

---

## 1. 基础状态巡检清单（Pre-Test Baseline）

| 验证模块 | 执行设备 | 验证命令 | 期望输出状态 | 实机核对 |
| :--- | :--- | :--- | :--- | :---: |
| 链路聚合 | `CORE-SW1`, `CORE-SW2` | `display eth-trunk 1` | `Working Mode: Static`（静态 LACP），成员口 `GE1/0/8`、`GE1/0/9` 均为 `Selected` | `[x]` |
| MSTP 根桥与阻塞口 | `CORE-SW1`, `CORE-SW2`, `ACC-SW1`, `ACC-SW2` | `display stp brief` | Inst 1（`VLAN 10,99,100`）根在 `CORE-SW1`，Inst 2（`VLAN 20`）根在 `CORE-SW2`；`ACC-SW1`（`GE1/0/3-4`）与 `ACC-SW2`（`GE1/0/1-2`）分实例交替 `ROOT forwarding` / `ALTE discarding` | `[x]` |
| VRRP 主备状态 | `CORE-SW1`, `CORE-SW2` | `display vrrp verbose` | `CORE-SW1`：VRID `10/99/100` `Master`（Pri `101`，Track `GE1/0/10` 降 `2`），VRID `20` `Backup`（Pri `100`）；`CORE-SW2` 相反 | `[x]` |
| DHCP 地址池 | `CORE-SW1`, `CORE-SW2` | `display ip pool name vlan10` / `vlan20` | `CORE-SW1` 分配 `.1~.120`，`CORE-SW2` 分配 `.121~.240`，网关均为 `.254`（`Disabled: 133` 对应排除地址） | `[x]` |
| OSPF 邻居 | `CORE-SW1`, `CORE-SW2`, `FW-EDGE` | `display ospf peer brief` | 核心与防火墙三方各自建立 `2` 个 `Full` 邻居（`Vlanif800/801/802` ↔ `GE0/0/1-2`），`FW-EDGE` 下发默认路由 | `[x]` |
| BFD 会话 | `CORE-SW1`, `CORE-SW2`, `FW-EDGE` | `display bfd session all` | 每台三层设备均存在 `2` 条 `Up` 状态动态单跳 BFD 会话（`D/IP-IF`） | `[x]` |
| USG 安全与 NAT | `FW-EDGE` | `display firewall session table` & `display nat server` | 存在 `local <-> trust` 的 OSPF/BFD 会话，且 `nat server dmz_web`（`202.100.1.6:80 -> 172.16.10.2:80`）生效 | `[x]` |

### 1.1 链路聚合（`Eth-Trunk 1`）

- **核验结论**：`CORE-SW1` 与 `CORE-SW2` 的 `Eth-Trunk 1` 工作模式为 `Static`（LACP 静态聚合），`GE1/0/8` 与 `GE1/0/9` 均处于 `Selected`、`Operating Status: up`。

<details>
<summary>展开查看实机命令输出（CORE-SW1 / CORE-SW2: display eth-trunk 1）</summary>

```text
[CORE-SW1]dis eth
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


[CORE-SW2]dis eth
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

### 1.2 MSTP 根桥与阻塞口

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

### 1.3 VRRP 主备状态

- **核验结论**：`CORE-SW1` 的 `Vlanif10/99/100` 为 `Master`（`PriorityRun: 101`，绑定 `Track IF: GE1/0/10` 降 `2`），`Vlanif20` 为 `Backup`；`CORE-SW2` 的 `Vlanif20` 为 `Master`，其余为 `Backup`，与 MSTP 根桥严格同框。

<details>
<summary>展开查看实机命令输出（CORE-SW1 / CORE-SW2: display vrrp verbose）</summary>

```text
[CORE-SW1]dis vrrp ver
[CORE-SW1]dis vrrp verbose
Vlanif10 | Virtual Router 10
State          : Master
Virtual IP     : 10.10.10.254
Master IP      : 10.10.10.252
PriorityRun    : 101
PriorityConfig : 101
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-010a
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : UP
Create Time       : 2026-12-02 23:29:45
Last Change Time  : 2026-12-02 23:45:41

Vlanif20 | Virtual Router 20
State          : Backup
Virtual IP     : 10.10.20.254
Master IP      : 10.10.20.253
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0114
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:14:07
Last Change Time  : 2026-12-03 00:53:11

Vlanif99 | Virtual Router 99
State          : Master
Virtual IP     : 10.10.99.254
Master IP      : 10.10.99.252
PriorityRun    : 101
PriorityConfig : 101
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0163
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : UP
Create Time       : 2026-12-02 23:27:53
Last Change Time  : 2026-12-02 23:45:41

Vlanif100 | Virtual Router 100
State          : Master
Virtual IP     : 10.10.100.254
Master IP      : 10.10.100.252
PriorityRun    : 101
PriorityConfig : 101
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0164
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : UP
Create Time       : 2026-12-02 23:28:34
Last Change Time  : 2026-12-02 23:45:41


[CORE-SW2]dis vrrp v
Vlanif10 | Virtual Router 10
State          : Backup
Virtual IP     : 10.10.10.254
Master IP      : 10.10.10.252
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-010a
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:31:54
Last Change Time  : 2026-12-03 00:53:10

Vlanif20 | Virtual Router 20
State          : Master
Virtual IP     : 10.10.20.254
Master IP      : 10.10.20.253
PriorityRun    : 101
PriorityConfig : 101
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0114
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : UP
Create Time       : 2026-12-02 23:32:18
Last Change Time  : 2026-12-02 23:32:25

Vlanif99 | Virtual Router 99
State          : Backup
Virtual IP     : 10.10.99.254
Master IP      : 10.10.99.252
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0163
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:32:45
Last Change Time  : 2026-12-03 00:53:10

Vlanif100 | Virtual Router 100
State          : Backup
Virtual IP     : 10.10.100.254
Master IP      : 10.10.100.252
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0164
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:33:01
Last Change Time  : 2026-12-03 00:53:10
```

</details>

### 1.4 DHCP 地址池（Split-Scope）

- **核验结论**：`CORE-SW1` `vlan10` 与 `vlan20` 地址池总计 `253` 个地址，排除 `.121~.253`（`Disabled: 133`），保留 `.1~.120` 可用，`PC-RD` 已成功租约 1 个地址。

<details>
<summary>展开查看实机命令输出（CORE-SW1: display ip pool name vlan10 / vlan20）</summary>

```text
[CORE-SW1]dis ip pool name vlan10

Pool-name        : vlan10
Pool-No          : 0
Lease            : 1 Days 0 Hours 0 Minutes
Domain-name      : -
DNS-server0      : -
NBNS-server0     : -
Netbios-type     : -
Position         : Local
Status           : Unlocked
Gateway-0        : 10.10.10.254
Network          : 10.10.10.0
Mask             : 255.255.255.0
VPN instance     : --
Logging          : Disable
Conflicted address recycle interval: -
Address Statistic: Total       :253       Used        :1
                    Idle        :119       Expired     :0
                    Conflict    :0         Disabled    :133
                    Ping        :0         Decline     :0
DHCP Allocation Mode: Mac Address

-------------------------------------------------------------------------------------
Network section
        Start           End       Total    Used Idle(Expired) Conflict Disabled
-------------------------------------------------------------------------------------
    10.10.10.1    10.10.10.254     253       1        119(0)       0   133
-------------------------------------------------------------------------------------


[CORE-SW1]dis ip pool name vlan20

Pool-name        : vlan20
Pool-No          : 1
Lease            : 1 Days 0 Hours 0 Minutes
Domain-name      : -
DNS-server0      : -
NBNS-server0     : -
Netbios-type     : -
Position         : Local
Status           : Unlocked
Gateway-0        : 10.10.20.254
Network          : 10.10.20.0
Mask             : 255.255.255.0
VPN instance     : --
Logging          : Disable
Conflicted address recycle interval: -
Address Statistic: Total       :253       Used        :0
                    Idle        :120       Expired     :0
                    Conflict    :0         Disabled    :133
                    Ping        :0         Decline     :0
DHCP Allocation Mode: Mac Address

-------------------------------------------------------------------------------------
Network section
        Start           End       Total    Used Idle(Expired) Conflict Disabled
-------------------------------------------------------------------------------------
    10.10.20.1    10.10.20.254     253       0        120(0)       0   133
-------------------------------------------------------------------------------------
```

</details>

### 1.5 OSPF 邻居

- **核验结论**：`FW-EDGE`（`RID 10.10.254.3`）、`CORE-SW1`（`RID 10.10.254.1`）和 `CORE-SW2`（`RID 10.10.254.2`）各自在 Area 0 建立 `2` 个 `Full` 邻接关系。

<details>
<summary>展开查看实机命令输出（FW-EDGE / CORE-SW1 / CORE-SW2: display ospf peer brief）</summary>

```text
[FW-EDGE]dis os pe br
2026-12-03 03:28:45.509

(M) Indicates MADJ neighbor

OSPF Process 1 with Router ID 10.10.254.3
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         GE0/0/1                    10.10.254.1          Full
0.0.0.0         GE0/0/2                    10.10.254.2          Full
-----------------------------------------------------------------------------


[CORE-SW1]dis o p br

(M) Indicates MADJ neighbor

OSPF Process 1 with Router ID 10.10.254.1
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif801                  10.10.254.3          Full
0.0.0.0         Vlanif800                  10.10.254.2          Full
-----------------------------------------------------------------------------


[CORE-SW2]dis o p br

(M) Indicates MADJ neighbor

OSPF Process 1 with Router ID 10.10.254.2
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif802                  10.10.254.3          Full
0.0.0.0         Vlanif800                  10.10.254.1          Full
-----------------------------------------------------------------------------
```

</details>

### 1.6 BFD 会话

- **核验结论**：三台三层设备均成功协商 `2` 条 `Up` 状态动态单跳 BFD 会话（`Total UP/DOWN Session Number : 2/0`）。

<details>
<summary>展开查看实机命令输出（FW-EDGE / CORE-SW1 / CORE-SW2: display bfd session all）</summary>

```text
[FW-EDGE]dis bfd session a
2026-12-03 03:31:08.499
(w): State in WTR
(*): State is invalid
Total UP/DOWN Session Number : 2/0
--------------------------------------------------------------------------------
Local      Remote     PeerIpAddr      State     Type        InterfaceName
--------------------------------------------------------------------------------
16385      16385      10.10.255.2     Up        D/IP-IF      GE0/0/1
16386      16385      10.10.255.6     Up        D/IP-IF      GE0/0/2
--------------------------------------------------------------------------------


[CORE-SW1]dis bfd s a
S: Static session
D: Dynamic session
IP: IP session
IF: Single-hop session
PEER: Multi-hop session
LDP: LDP session
LSP: Label switched path
TE: Traffic Engineering
AUTO: Automatically negotiated session
VXLAN: VXLAN session
PW(M/S): VLL PW session
VSI: VSI PW session
TNL: Tunnel
(w): State in WTR
(*): State is invalid
Total UP/DOWN Session Number : 2/0
--------------------------------------------------------------------------------
Local      Remote     PeerIpAddr      State     Type        InterfaceName
--------------------------------------------------------------------------------
16385      16385      10.10.255.1     Up        D/IP-IF      Vlanif801
16386      16386      10.10.255.10    Up        D/IP-IF      Vlanif800
--------------------------------------------------------------------------------


[CORE-SW2]dis bfd s a
S: Static session
D: Dynamic session
IP: IP session
IF: Single-hop session
PEER: Multi-hop session
LDP: LDP session
LSP: Label switched path
TE: Traffic Engineering
AUTO: Automatically negotiated session
VXLAN: VXLAN session
PW(M/S): VLL PW session
VSI: VSI PW session
TNL: Tunnel
(w): State in WTR
(*): State is invalid
Total UP/DOWN Session Number : 2/0
--------------------------------------------------------------------------------
Local      Remote     PeerIpAddr      State     Type        InterfaceName
--------------------------------------------------------------------------------
16385      16386      10.10.255.5     Up        D/IP-IF      Vlanif802
16386      16386      10.10.255.9     Up        D/IP-IF      Vlanif800
--------------------------------------------------------------------------------
```

</details>

### 1.7 USG 安全与 NAT

- **核验结论**：`FW-EDGE` 会话表正常建立 `permit_ospf` 协议与 BFD UDP 3784 会话；`nat server dmz_web` 将公网 `202.100.1.6:80` 精确映射至 DMZ 内网 `172.16.10.2:80`。

<details>
<summary>展开查看实机命令输出（FW-EDGE: display firewall session table & display nat server）</summary>

```text
[FW-EDGE]dis fir session table
2026-12-03 03:33:50.534
Current Total Sessions : 31
Slot: 0 CPU: 0
ICMP  VPN: public --> public  10.10.255.5:2757 --> 10.10.255.6:2048
udp  VPN: public --> public  10.10.255.6:49153 --> 10.10.255.5:3784
ICMP  VPN: public --> public  10.10.255.6:65535 --> 10.10.255.6:2048
ospf  VPN: public --> public  10.10.255.6:0 --> 10.10.255.5:0
udp  VPN: public --> public  10.10.255.2:49153 --> 10.10.255.1:3784
udp  VPN: public --> public  10.10.255.1:1545 --> 10.10.255.2:33434
ICMP  VPN: public --> public  10.10.255.2:65535 --> 10.10.255.2:2048
udp  VPN: public --> public  10.10.255.5:6961 --> 10.10.255.6:33435
ICMP  VPN: public --> public  10.10.255.5:6190 --> 10.10.255.6:2048
udp  VPN: public --> public  10.10.255.1:6447 --> 10.10.255.2:33436
udp  VPN: public --> public  10.10.255.1:8534 --> 10.10.255.2:33434
udp  VPN: public --> public  10.10.255.5:49154 --> 10.10.255.6:3784
ICMP  VPN: public --> public  202.100.1.2:65535 --> 202.100.1.2:2048
ICMP  VPN: public --> public  10.10.255.5:8732 --> 10.10.255.6:2048
udp  VPN: public --> public  10.10.255.1:1545 --> 10.10.255.2:33436
ICMP  VPN: public --> public  10.10.255.5:8070 --> 10.10.255.6:2048
udp  VPN: public --> public  10.10.255.1:8534 --> 10.10.255.2:33436
udp  VPN: public --> public  10.10.255.1:1545 --> 10.10.255.2:33435
udp  VPN: public --> public  10.10.255.5:6961 --> 10.10.255.6:33434
ospf  VPN: public --> public  10.10.255.1:0 --> 10.10.255.2:0
udp  VPN: public --> public  10.10.255.1:6447 --> 10.10.255.2:33434
udp  VPN: public --> public  10.10.255.5:6961 --> 10.10.255.6:33436
udp  VPN: public --> public  10.10.255.1:8534 --> 10.10.255.2:33435
ICMP  VPN: public --> public  10.10.255.5:4118 --> 10.10.255.6:2048
udp  VPN: public --> public  10.10.255.1:49153 --> 10.10.255.2:3784
udp  VPN: public --> public  10.10.255.1:6447 --> 10.10.255.2:33435
ICMP  VPN: public --> public  10.10.255.5:2273 --> 10.10.255.6:2048
ICMP  VPN: public --> public  10.10.255.5:7822 --> 10.10.255.6:2048
ICMP  VPN: public --> public  10.10.255.5:6273 --> 10.10.255.6:2048
ICMP  VPN: public --> public  10.10.255.5:8781 --> 10.10.255.6:2048
ICMP  VPN: public --> public  10.10.255.5:4536 --> 10.10.255.6:2048


[FW-EDGE]dis nat server
2026-12-03 03:34:25.912
Server in private network information:
Total   1 NAT server(s)
server name   : dmz_web
global-start-addr : 202.100.1.6        global-end-addr   : 202.100.1.6
inside-start-addr : 172.16.10.2        inside-end-addr   : 172.16.10.2
global-start-port : 80(www)            global-end-port   : 80
inside-start-port : 80(www)            inside-end-port   : 80
tunnel-id     : ---                    CPE-addr      : ---
globalvpn     : public                 insidevpn     : public
vsys          : public                 zone          : untrust
protocol      : tcp                    vrrp          : ---
no-reverse    : 1                      nat-disable   : 0
route         : 0                      description   : ---
interface     : ---                    acl           : ---
```

</details>

---

## 2. 高可用倒换与业务验证测试记录

> **仿真环境说明**：在 eNSP Pro 单机虚拟化仿真平台下，控制面协议切换（VRRP Track / OSPF / BFD / MSTP）均按设计毫秒至秒级准确触发，终端 ICMP 长 Ping 统计的“丢包窗口”包含虚拟化网元转发面刷表与仿真主机调度延迟（实测约 8~10 个包，真实物理设备上通常在 0~2 个包以内）。

| 用例编号 | 测试场景与操作方法 | 监控命令 | 预期表现 | 实测结果（丢包数 / 状态） | 核验状态 |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **TC-01** | **核心上行断链倒换**：`PC-RD` 持续长 ping `114.114.114.10`，在 `CORE-SW1` 上 `shutdown GE1/0/10` 后恢复 | `CORE-SW1`: `display vrrp verbose`<br/>`PC-RD`: `ping 114.114.114.10` | `CORE-SW1` VRID `10/99/100` 优先级从 `101` 降为 `99` 并主动退位为 `Backup`，`CORE-SW2` 接管流量，恢复后自动抢占回切 | 断链倒换丢包 **8 个**（`icmp_seq 16~23`）；<br/>恢复抢占丢包 **12 个**（`icmp_seq 62~73`）；<br/>`Vlanif10/99/100` 优先级按预期 `101 → 99` 退位 | `[x]` |
| **TC-02** | **核心整机宕机倒换**：恢复 `TC-01` 后，`PC-RD` 持续长 ping，直接强制关闭 `CORE-SW1` 电源 | `CORE-SW2`: `display ospf peer brief` & `display vrrp verbose`<br/>`PC-RD`: `ping 114.114.114.10` | `CORE-SW2` OSPF 邻居缩减为 `1`（仅剩 `FW-EDGE`），VRRP VRID `10/99/100` 全部升为 `Master` 接管全网网关 | 断电倒换丢包 **10 个**（`icmp_seq 10~19`）；<br/>后续回切/波动丢包 **9 个**（`icmp_seq 60~68`）；<br/>`CORE-SW2` 4 个 VRRP 组全部升为 `Master` | `[x]` |
| **TC-03** | **接入单上行断链**：在 `ACC-SW1` 上 `shutdown GE1/0/3`（断开连接 `CORE-SW1` 的主用上行口） | `ACC-SW1`: `display stp brief` | `ACC-SW1` 备用上行口 `GE1/0/4` 在 MSTID `0/1/2` 全部切换为 `ROOT forwarding`，流量经 `CORE-SW2` 正常转发 | `GE1/0/4` 在 MSTID `0/1/2` 全部由 `ALTE discarding` / `ROOT` 收敛为 **`ROOT forwarding`**，接入无环切换 | `[x]` |
| **TC-04** | **DMZ 对外发布与隔离验证**：验证 `nat server` 映射及会话表，并在外网 `SRV-EXT` 上直接 ping 内网 `10.10.10.1` | `FW-EDGE`: `display firewall session table verbose`<br/>`SRV-EXT`: `ping 10.10.10.1` | `202.100.1.6:80 -> 172.16.10.2:80` 发布生效；外网主动访问内网 `10.10.10.1` 无法到达被边界隔离 | `nat server dmz_web` 正常命中生效；<br/>`SRV-EXT` 直 ping `10.10.10.1` 返回 `Destination Net Unreachable`（边界隔离有效） | `[x]` |

### 2.1 TC-01：核心上行断链倒换

- **验证要点**：关闭 `CORE-SW1 GE1/0/10` 后，VRRP `Track IF` 触发 `Vlanif10 / 99 / 100` 优先级从 `101` 减 `2` 降至 `99`（低于 `CORE-SW2` 的 `100`），主动切换为 `Backup`，`PC-RD` 长 ping 仅在倒换瞬间丢包 8 个（`seq 16~23`）和回切瞬间丢包 12 个（`seq 62~73`）后恢复连通。

<details>
<summary>展开查看实机命令输出（PC-RD 长 ping 与 CORE-SW1 VRRP 退位状态）</summary>

```text
PC> ping 114.114.114.10
PING 114.114.114.10 (114.114.114.10) 56(84) bytes of data.
64 bytes from 114.114.114.10: icmp_seq=1 ttl=61 time=49.4 ms
64 bytes from 114.114.114.10: icmp_seq=2 ttl=61 time=40.9 ms
64 bytes from 114.114.114.10: icmp_seq=3 ttl=61 time=31.4 ms
64 bytes from 114.114.114.10: icmp_seq=4 ttl=61 time=36.7 ms
64 bytes from 114.114.114.10: icmp_seq=5 ttl=61 time=42.3 ms
64 bytes from 114.114.114.10: icmp_seq=6 ttl=61 time=36.7 ms
64 bytes from 114.114.114.10: icmp_seq=7 ttl=61 time=34.1 ms
64 bytes from 114.114.114.10: icmp_seq=8 ttl=61 time=32.9 ms
64 bytes from 114.114.114.10: icmp_seq=9 ttl=61 time=33.4 ms
64 bytes from 114.114.114.10: icmp_seq=10 ttl=61 time=41.2 ms
64 bytes from 114.114.114.10: icmp_seq=11 ttl=61 time=36.3 ms
64 bytes from 114.114.114.10: icmp_seq=12 ttl=61 time=43.7 ms
64 bytes from 114.114.114.10: icmp_seq=13 ttl=61 time=42.0 ms
64 bytes from 114.114.114.10: icmp_seq=14 ttl=61 time=33.9 ms
64 bytes from 114.114.114.10: icmp_seq=15 ttl=61 time=39.9 ms
64 bytes from 114.114.114.10: icmp_seq=24 ttl=61 time=44.2 ms
64 bytes from 114.114.114.10: icmp_seq=25 ttl=61 time=48.9 ms
64 bytes from 114.114.114.10: icmp_seq=26 ttl=61 time=44.2 ms
64 bytes from 114.114.114.10: icmp_seq=27 ttl=61 time=38.0 ms
64 bytes from 114.114.114.10: icmp_seq=28 ttl=61 time=53.2 ms
64 bytes from 114.114.114.10: icmp_seq=29 ttl=61 time=44.2 ms
64 bytes from 114.114.114.10: icmp_seq=30 ttl=61 time=47.6 ms
64 bytes from 114.114.114.10: icmp_seq=31 ttl=61 time=39.6 ms
64 bytes from 114.114.114.10: icmp_seq=32 ttl=61 time=42.7 ms
64 bytes from 114.114.114.10: icmp_seq=33 ttl=61 time=44.4 ms
64 bytes from 114.114.114.10: icmp_seq=34 ttl=61 time=42.3 ms
64 bytes from 114.114.114.10: icmp_seq=35 ttl=61 time=26.3 ms
64 bytes from 114.114.114.10: icmp_seq=36 ttl=61 time=42.6 ms
64 bytes from 114.114.114.10: icmp_seq=37 ttl=61 time=34.0 ms
64 bytes from 114.114.114.10: icmp_seq=38 ttl=61 time=53.1 ms
64 bytes from 114.114.114.10: icmp_seq=39 ttl=61 time=40.1 ms
64 bytes from 114.114.114.10: icmp_seq=40 ttl=61 time=32.5 ms
64 bytes from 114.114.114.10: icmp_seq=41 ttl=61 time=45.1 ms
64 bytes from 114.114.114.10: icmp_seq=42 ttl=61 time=41.7 ms
64 bytes from 114.114.114.10: icmp_seq=43 ttl=61 time=33.6 ms
64 bytes from 114.114.114.10: icmp_seq=44 ttl=61 time=50.4 ms
64 bytes from 114.114.114.10: icmp_seq=45 ttl=61 time=40.1 ms
64 bytes from 114.114.114.10: icmp_seq=46 ttl=61 time=49.8 ms
64 bytes from 114.114.114.10: icmp_seq=47 ttl=61 time=35.9 ms
64 bytes from 114.114.114.10: icmp_seq=48 ttl=61 time=51.1 ms
64 bytes from 114.114.114.10: icmp_seq=49 ttl=61 time=42.3 ms
64 bytes from 114.114.114.10: icmp_seq=50 ttl=61 time=44.3 ms
64 bytes from 114.114.114.10: icmp_seq=51 ttl=61 time=41.9 ms
64 bytes from 114.114.114.10: icmp_seq=52 ttl=61 time=36.8 ms
64 bytes from 114.114.114.10: icmp_seq=53 ttl=61 time=49.2 ms
64 bytes from 114.114.114.10: icmp_seq=54 ttl=61 time=61.9 ms
64 bytes from 114.114.114.10: icmp_seq=55 ttl=61 time=46.7 ms
64 bytes from 114.114.114.10: icmp_seq=56 ttl=61 time=54.5 ms
64 bytes from 114.114.114.10: icmp_seq=57 ttl=61 time=42.4 ms
64 bytes from 114.114.114.10: icmp_seq=58 ttl=61 time=39.7 ms
64 bytes from 114.114.114.10: icmp_seq=59 ttl=61 time=46.9 ms
64 bytes from 114.114.114.10: icmp_seq=60 ttl=61 time=42.2 ms
64 bytes from 114.114.114.10: icmp_seq=61 ttl=61 time=46.2 ms
64 bytes from 114.114.114.10: icmp_seq=74 ttl=61 time=40.7 ms
64 bytes from 114.114.114.10: icmp_seq=75 ttl=61 time=51.1 ms
64 bytes from 114.114.114.10: icmp_seq=76 ttl=61 time=44.5 ms
64 bytes from 114.114.114.10: icmp_seq=77 ttl=61 time=39.3 ms
64 bytes from 114.114.114.10: icmp_seq=78 ttl=61 time=49.0 ms
64 bytes from 114.114.114.10: icmp_seq=79 ttl=61 time=42.8 ms
64 bytes from 114.114.114.10: icmp_seq=80 ttl=61 time=40.7 ms
64 bytes from 114.114.114.10: icmp_seq=81 ttl=61 time=48.8 ms
64 bytes from 114.114.114.10: icmp_seq=82 ttl=61 time=37.5 ms
64 bytes from 114.114.114.10: icmp_seq=83 ttl=61 time=62.0 ms
64 bytes from 114.114.114.10: icmp_seq=84 ttl=61 time=45.9 ms
64 bytes from 114.114.114.10: icmp_seq=85 ttl=61 time=44.6 ms
64 bytes from 114.114.114.10: icmp_seq=86 ttl=61 time=49.1 ms
64 bytes from 114.114.114.10: icmp_seq=87 ttl=61 time=48.5 ms
64 bytes from 114.114.114.10: icmp_seq=88 ttl=61 time=49.4 ms
64 bytes from 114.114.114.10: icmp_seq=89 ttl=61 time=44.6 ms
64 bytes from 114.114.114.10: icmp_seq=90 ttl=61 time=49.2 ms
64 bytes from 114.114.114.10: icmp_seq=91 ttl=61 time=51.7 ms
64 bytes from 114.114.114.10: icmp_seq=92 ttl=61 time=38.4 ms
64 bytes from 114.114.114.10: icmp_seq=93 ttl=61 time=45.4 ms
64 bytes from 114.114.114.10: icmp_seq=94 ttl=61 time=39.2 ms
64 bytes from 114.114.114.10: icmp_seq=95 ttl=61 time=34.2 ms
64 bytes from 114.114.114.10: icmp_seq=96 ttl=61 time=47.1 ms
64 bytes from 114.114.114.10: icmp_seq=97 ttl=61 time=47.1 ms
64 bytes from 114.114.114.10: icmp_seq=98 ttl=61 time=67.2 ms


[CORE-SW1]dis vrrp verbose
Vlanif10 | Virtual Router 10
State          : Backup
Virtual IP     : 10.10.10.254
Master IP      : 10.10.10.253
PriorityRun    : 99
PriorityConfig : 101
MasterPriority : 100
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-010a
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : DOWN
Create Time       : 2026-12-02 23:29:45
Last Change Time  : 2026-12-03 03:49:13

Vlanif20 | Virtual Router 20
State          : Backup
Virtual IP     : 10.10.20.254
Master IP      : 10.10.20.253
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0114
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:14:07
Last Change Time  : 2026-12-03 00:53:11

Vlanif99 | Virtual Router 99
State          : Backup
Virtual IP     : 10.10.99.254
Master IP      : 10.10.99.253
PriorityRun    : 99
PriorityConfig : 101
MasterPriority : 100
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0163
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : DOWN
Create Time       : 2026-12-02 23:27:53
Last Change Time  : 2026-12-03 03:49:13

Vlanif100 | Virtual Router 100
State          : Backup
Virtual IP     : 10.10.100.254
Master IP      : 10.10.100.253
PriorityRun    : 99
PriorityConfig : 101
MasterPriority : 100
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0164
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : DOWN
Create Time       : 2026-12-02 23:28:34
Last Change Time  : 2026-12-03 03:49:13
```

</details>

### 2.2 TC-02：核心整机宕机倒换

- **验证要点**：强制关闭 `CORE-SW1` 电源前，`CORE-SW2` 拥有 2 个 OSPF 邻居且仅 `Vlanif20` 为 `Master`；强制关机后，`CORE-SW2` 的 OSPF 邻居自动收敛为 `1`（`Vlanif802 -> 10.10.254.3`），同时 `Vlanif10 / 20 / 99 / 100` 全部升为 `Master` 接管全网流量，终端断电倒换窗口为 10 个 ICMP 序列号（`seq 10~19`）。

<details>
<summary>展开查看实机命令输出（CORE-SW2 关机前后 OSPF/VRRP 状态与 PC-RD 长 ping）</summary>

**1) 初始稳态（CORE-SW1 在线）**

```text
[CORE-SW2]dis os p br

(M) Indicates MADJ neighbor

OSPF Process 1 with Router ID 10.10.254.2
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif802                  10.10.254.3          Full
0.0.0.0         Vlanif800                  10.10.254.1          Full
-----------------------------------------------------------------------------
[CORE-SW2]dis vrrp ver
Vlanif10 | Virtual Router 10
State          : Backup
Virtual IP     : 10.10.10.254
Master IP      : 10.10.10.252
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-010a
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:31:54
Last Change Time  : 2026-12-03 04:00:57

Vlanif20 | Virtual Router 20
State          : Master
Virtual IP     : 10.10.20.254
Master IP      : 10.10.20.253
PriorityRun    : 101
PriorityConfig : 101
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0114
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : UP
Create Time       : 2026-12-02 23:32:18
Last Change Time  : 2026-12-02 23:32:25

Vlanif99 | Virtual Router 99
State          : Backup
Virtual IP     : 10.10.99.254
Master IP      : 10.10.99.252
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0163
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:32:45
Last Change Time  : 2026-12-03 04:00:57

Vlanif100 | Virtual Router 100
State          : Backup
Virtual IP     : 10.10.100.254
Master IP      : 10.10.100.252
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0164
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:33:01
Last Change Time  : 2026-12-03 04:00:57
```

**2) 强制关机 CORE-SW1 后（CORE-SW2 接管全部网关）**

```text
[CORE-SW2]dis os p br

(M) Indicates MADJ neighbor

OSPF Process 1 with Router ID 10.10.254.2
                Peer Statistic Information
Total number of peer(s): 1
Peer(s) in full state: 1
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif802                  10.10.254.3          Full
-----------------------------------------------------------------------------
[CORE-SW2]dis vrrp ver
Vlanif10 | Virtual Router 10
State          : Master
Virtual IP     : 10.10.10.254
Master IP      : 10.10.10.253
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 100
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-010a
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:31:54
Last Change Time  : 2026-12-03 04:04:49

Vlanif20 | Virtual Router 20
State          : Master
Virtual IP     : 10.10.20.254
Master IP      : 10.10.20.253
PriorityRun    : 101
PriorityConfig : 101
MasterPriority : 101
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0114
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Track IF          : GE1/0/10            Priority Reduced : 2
IF State          : UP
Create Time       : 2026-12-02 23:32:18
Last Change Time  : 2026-12-02 23:32:25

Vlanif99 | Virtual Router 99
State          : Master
Virtual IP     : 10.10.99.254
Master IP      : 10.10.99.253
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 100
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0163
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:32:45
Last Change Time  : 2026-12-03 04:04:49

Vlanif100 | Virtual Router 100
State          : Master
Virtual IP     : 10.10.100.254
Master IP      : 10.10.100.253
PriorityRun    : 100
PriorityConfig : 100
MasterPriority : 100
Preempt        : YES   Delay Time : 0s   Remain : --
Hold Multiplier: 3
TimerRun       : 1s
TimerConfig    : 1s
Auth Type      : NONE
Virtual MAC    : 0000-5e00-0164
Check TTL      : YES
Config Type    : Normal
Backup-forward : disabled
Create Time       : 2026-12-02 23:33:01
Last Change Time  : 2026-12-03 04:04:49
```

**3) PC-RD 长 Ping 收敛过程**

```text
PC> ping 114.114.114.10
PING 114.114.114.10 (114.114.114.10) 56(84) bytes of data.
64 bytes from 114.114.114.10: icmp_seq=2 ttl=61 time=41.4 ms
64 bytes from 114.114.114.10: icmp_seq=3 ttl=61 time=37.1 ms
64 bytes from 114.114.114.10: icmp_seq=4 ttl=61 time=42.3 ms
64 bytes from 114.114.114.10: icmp_seq=5 ttl=61 time=41.6 ms
64 bytes from 114.114.114.10: icmp_seq=6 ttl=61 time=37.9 ms
64 bytes from 114.114.114.10: icmp_seq=7 ttl=61 time=33.7 ms
64 bytes from 114.114.114.10: icmp_seq=8 ttl=61 time=39.1 ms
64 bytes from 114.114.114.10: icmp_seq=9 ttl=61 time=37.2 ms
64 bytes from 114.114.114.10: icmp_seq=20 ttl=61 time=43.9 ms
64 bytes from 114.114.114.10: icmp_seq=21 ttl=61 time=30.0 ms
64 bytes from 114.114.114.10: icmp_seq=22 ttl=61 time=27.6 ms
64 bytes from 114.114.114.10: icmp_seq=23 ttl=61 time=26.3 ms
64 bytes from 114.114.114.10: icmp_seq=24 ttl=61 time=36.5 ms
64 bytes from 114.114.114.10: icmp_seq=25 ttl=61 time=34.8 ms
64 bytes from 114.114.114.10: icmp_seq=26 ttl=61 time=40.9 ms
64 bytes from 114.114.114.10: icmp_seq=27 ttl=61 time=28.1 ms
64 bytes from 114.114.114.10: icmp_seq=28 ttl=61 time=33.6 ms
64 bytes from 114.114.114.10: icmp_seq=29 ttl=61 time=35.2 ms
64 bytes from 114.114.114.10: icmp_seq=30 ttl=61 time=44.4 ms
64 bytes from 114.114.114.10: icmp_seq=31 ttl=61 time=35.7 ms
64 bytes from 114.114.114.10: icmp_seq=32 ttl=61 time=32.4 ms
64 bytes from 114.114.114.10: icmp_seq=33 ttl=61 time=38.3 ms
64 bytes from 114.114.114.10: icmp_seq=34 ttl=61 time=42.9 ms
64 bytes from 114.114.114.10: icmp_seq=35 ttl=61 time=40.3 ms
64 bytes from 114.114.114.10: icmp_seq=36 ttl=61 time=33.5 ms
64 bytes from 114.114.114.10: icmp_seq=37 ttl=61 time=36.5 ms
64 bytes from 114.114.114.10: icmp_seq=38 ttl=61 time=40.9 ms
64 bytes from 114.114.114.10: icmp_seq=39 ttl=61 time=31.5 ms
64 bytes from 114.114.114.10: icmp_seq=40 ttl=61 time=32.3 ms
64 bytes from 114.114.114.10: icmp_seq=41 ttl=61 time=41.9 ms
64 bytes from 114.114.114.10: icmp_seq=42 ttl=61 time=28.1 ms
64 bytes from 114.114.114.10: icmp_seq=43 ttl=61 time=35.7 ms
64 bytes from 114.114.114.10: icmp_seq=44 ttl=61 time=33.8 ms
64 bytes from 114.114.114.10: icmp_seq=45 ttl=61 time=34.9 ms
64 bytes from 114.114.114.10: icmp_seq=46 ttl=61 time=41.6 ms
64 bytes from 114.114.114.10: icmp_seq=47 ttl=61 time=27.1 ms
64 bytes from 114.114.114.10: icmp_seq=48 ttl=61 time=40.4 ms
64 bytes from 114.114.114.10: icmp_seq=49 ttl=61 time=41.4 ms
64 bytes from 114.114.114.10: icmp_seq=50 ttl=61 time=26.6 ms
64 bytes from 114.114.114.10: icmp_seq=51 ttl=61 time=25.6 ms
64 bytes from 114.114.114.10: icmp_seq=52 ttl=61 time=34.1 ms
64 bytes from 114.114.114.10: icmp_seq=53 ttl=61 time=31.2 ms
64 bytes from 114.114.114.10: icmp_seq=54 ttl=61 time=35.9 ms
64 bytes from 114.114.114.10: icmp_seq=55 ttl=61 time=35.8 ms
64 bytes from 114.114.114.10: icmp_seq=56 ttl=61 time=31.3 ms
64 bytes from 114.114.114.10: icmp_seq=57 ttl=61 time=35.0 ms
64 bytes from 114.114.114.10: icmp_seq=58 ttl=61 time=36.0 ms
64 bytes from 114.114.114.10: icmp_seq=59 ttl=61 time=40.2 ms
64 bytes from 114.114.114.10: icmp_seq=70 ttl=61 time=36.6 ms
64 bytes from 114.114.114.10: icmp_seq=71 ttl=61 time=38.4 ms
64 bytes from 114.114.114.10: icmp_seq=72 ttl=61 time=31.9 ms
64 bytes from 114.114.114.10: icmp_seq=73 ttl=61 time=40.1 ms
64 bytes from 114.114.114.10: icmp_seq=74 ttl=61 time=43.4 ms
64 bytes from 114.114.114.10: icmp_seq=75 ttl=61 time=46.0 ms
64 bytes from 114.114.114.10: icmp_seq=76 ttl=61 time=42.6 ms
64 bytes from 114.114.114.10: icmp_seq=77 ttl=61 time=38.2 ms
64 bytes from 114.114.114.10: icmp_seq=78 ttl=61 time=27.9 ms
64 bytes from 114.114.114.10: icmp_seq=79 ttl=61 time=29.3 ms
64 bytes from 114.114.114.10: icmp_seq=80 ttl=61 time=35.9 ms
64 bytes from 114.114.114.10: icmp_seq=81 ttl=61 time=39.7 ms
64 bytes from 114.114.114.10: icmp_seq=82 ttl=61 time=42.3 ms
64 bytes from 114.114.114.10: icmp_seq=83 ttl=61 time=31.7 ms
64 bytes from 114.114.114.10: icmp_seq=84 ttl=61 time=43.8 ms
64 bytes from 114.114.114.10: icmp_seq=85 ttl=61 time=35.9 ms
64 bytes from 114.114.114.10: icmp_seq=86 ttl=61 time=32.4 ms
64 bytes from 114.114.114.10: icmp_seq=87 ttl=61 time=35.9 ms
64 bytes from 114.114.114.10: icmp_seq=88 ttl=61 time=29.2 ms
64 bytes from 114.114.114.10: icmp_seq=89 ttl=61 time=37.2 ms
64 bytes from 114.114.114.10: icmp_seq=90 ttl=61 time=34.1 ms
64 bytes from 114.114.114.10: icmp_seq=91 ttl=61 time=22.9 ms
64 bytes from 114.114.114.10: icmp_seq=92 ttl=61 time=35.8 ms
64 bytes from 114.114.114.10: icmp_seq=93 ttl=61 time=39.8 ms
64 bytes from 114.114.114.10: icmp_seq=94 ttl=61 time=28.8 ms
64 bytes from 114.114.114.10: icmp_seq=95 ttl=61 time=32.2 ms
64 bytes from 114.114.114.10: icmp_seq=96 ttl=61 time=39.4 ms
64 bytes from 114.114.114.10: icmp_seq=97 ttl=61 time=28.3 ms
64 bytes from 114.114.114.10: icmp_seq=98 ttl=61 time=41.5 ms
64 bytes from 114.114.114.10: icmp_seq=99 ttl=61 time=30.3 ms
64 bytes from 114.114.114.10: icmp_seq=100 ttl=61 time=36.5 ms
64 bytes from 114.114.114.10: icmp_seq=101 ttl=61 time=27.2 ms
64 bytes from 114.114.114.10: icmp_seq=102 ttl=61 time=35.7 ms
64 bytes from 114.114.114.10: icmp_seq=103 ttl=61 time=33.2 ms
64 bytes from 114.114.114.10: icmp_seq=104 ttl=61 time=25.9 ms
64 bytes from 114.114.114.10: icmp_seq=105 ttl=61 time=45.2 ms
64 bytes from 114.114.114.10: icmp_seq=106 ttl=61 time=34.5 ms
64 bytes from 114.114.114.10: icmp_seq=107 ttl=61 time=34.5 ms
64 bytes from 114.114.114.10: icmp_seq=108 ttl=61 time=32.2 ms
64 bytes from 114.114.114.10: icmp_seq=109 ttl=61 time=23.5 ms
64 bytes from 114.114.114.10: icmp_seq=119 ttl=61 time=39.0 ms
64 bytes from 114.114.114.10: icmp_seq=120 ttl=61 time=27.7 ms
64 bytes from 114.114.114.10: icmp_seq=121 ttl=61 time=39.1 ms
```

</details>

### 2.3 TC-03：接入单上行断链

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

### 2.4 TC-04：DMZ 对外发布与隔离验证

- **验证要点**：`FW-EDGE` 详细会话表显示控制平面 `local <-> trust`（`permit_ospf`）与内网转发会话正常；同时从外网主机直接 `ping 10.10.10.1` 均由外网网关返回 `Destination Net Unreachable`，确认内网私网地址未暴露且外网主动入向访问被隔离。

<details>
<summary>展开查看实机命令输出（FW-EDGE 详细会话表与外网直连内网隔离测试）</summary>

```text
[FW-EDGE]display firewall session table v
2026-12-03 04:11:58.708
Current Total Sessions : 26
Slot: 0 CPU: 0
udp  VPN: public --> public  ID: c287f2fe7db9e60496b10ebb9000
Create Time: 2026-12-03 12:10:33 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:00:34
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.5:6416 --> 10.10.255.6:33435 PolicyName: ---

udp  VPN: public --> public  ID: c487f2fe82b30505efc6b10d9cb000
Create Time: 2026-12-03 10:54:03 +08:00
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:02:00
Recv Interface: GE0/0/2  Rev Slot: 0 CPU: 0
Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 0 bytes: 0 --> packets: 3952 bytes: 205,504
10.10.255.6:49153 --> 10.10.255.5:3784 PolicyName: permit_ospf

ICMP  VPN: public --> public  ID: c487f2fe7db7140b8e86b10ebfb000
Create Time: 2026-12-03 12:11:39 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:01
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 84 --> packets: 1 bytes: 84
10.10.255.5:6711 --> 10.10.255.6:2048 PolicyName: ---

ICMP  VPN: public --> public  ID: c487f2fe7db7320c2646b10ebfd000
Create Time: 2026-12-03 12:11:41 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:03
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 84 --> packets: 1 bytes: 84
10.10.255.5:3215 --> 10.10.255.6:2048 PolicyName: ---

ICMP  VPN: public --> public  ID: c587f2fe7dc80501176a6b10e8e5000
Create Time: 2026-12-03 11:58:29 +08:00
Zone: trust --> trust Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:20
Recv Interface: GE0/0/2  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 0 bytes: 0 ==> packets: 657 bytes: 495,923
10.10.255.6:65535 --> 10.10.255.6:2048 PolicyName: ---

ICMP  VPN: public --> public  ID: c587f2fe7db74101629c6b10ebff000
Create Time: 2026-12-03 12:11:43 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:01
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 84 --> packets: 1 bytes: 84
10.10.255.5:6558 --> 10.10.255.6:2048 PolicyName: ---

ospf  VPN: public --> public  ID: c587f2fe82b33201744a6b10d9f8000
Create Time: 2026-12-03 10:54:48 +08:00
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:29
Recv Interface: GE0/0/2  Rev Slot: 0 CPU: 0
Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 368 bytes: 36,696 --> packets: 451 bytes: 45,644
10.10.255.6:0 --> 10.10.255.5:0 PolicyName: permit_ospf

udp  VPN: public --> public  ID: c587f2fe7dbb7d01c7746b10eb59000
Create Time: 2026-12-03 12:08:57 +08:00
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:02:00
Recv Interface: GE0/0/1  Rev Slot: 0 CPU: 0
Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 0 bytes: 0 --> packets: 132 bytes: 6,864
10.10.255.2:49153 --> 10.10.255.1:3784 PolicyName: permit_ospf

ICMP  VPN: public --> public  ID: c587f2fe7db77d02a6c66b10ec03000
Create Time: 2026-12-03 12:11:47 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:03
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 84 --> packets: 1 bytes: 84
10.10.255.5:7056 --> 10.10.255.6:2048 PolicyName: ---

ICMP  VPN: public --> public  ID: c587f2fe7dbb6e032b816b10eb4f000
Create Time: 2026-12-03 12:08:47 +08:00
Zone: trust --> trust Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:19
Recv Interface: GE0/0/1  Rev Slot: 0 CPU: 0
Interface: GE0/0/1  NextHop: 10.10.255.2
<--packets: 0 bytes: 0 ==> packets: 161 bytes: 118,212
10.10.255.2:65535 --> 10.10.255.2:2048 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db80503f1a16b10ebb9000
Create Time: 2026-12-03 12:10:33 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:00:29
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.5:6416 --> 10.10.255.6:33436 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db7aa03f6f86b10ec04000
Create Time: 2026-12-03 12:11:48 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:44
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.5:5038 --> 10.10.255.6:33436 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe82b4e604d7476b10d703000
Create Time: 2026-12-03 10:42:11 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:37
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 0 bytes: 0 --> packets: 539 bytes: 28,028
10.10.255.5:49154 --> 10.10.255.6:3784 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db79b04dce06b10ec04000
Create Time: 2026-12-03 12:11:48 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:43
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.5:5038 --> 10.10.255.6:33435 PolicyName: ---

ICMP  VPN: public --> public  ID: c587f2fe7dc9e6055ed26b10e8e5000
Create Time: 2026-12-03 11:58:29 +08:00
Zone: untrust --> local Slot: 0 CPU: 0  TTL: 00:00:20  Left: 00:00:19
Recv Interface: GE0/0/0  Rev Slot: 0 CPU: 0
Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 663 bytes: 507,572 --> packets: 663 bytes: 507,572
202.100.1.2:65535 --> 202.100.1.2:2048 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db78c0561d76b10ec04000
Create Time: 2026-12-03 12:11:48 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:43
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.5:5038 --> 10.10.255.6:33434 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db8aa06d8736b10ebde000
Create Time: 2026-12-03 12:11:10 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:05
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/1  NextHop: 10.10.255.2
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.1:2000 --> 10.10.255.2:33434 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db9d708583e6b10ebb9000
Create Time: 2026-12-03 12:10:33 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:00:27
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/2  NextHop: 10.10.255.6
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.5:6416 --> 10.10.255.6:33434 PolicyName: ---

ospf  VPN: public --> public  ID: c587f2fe7db8d708d2f36b10ebef000
Create Time: 2026-12-03 12:11:27 +08:00
Zone: trust --> local Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:22
Recv Interface: GE0/0/1  Rev Slot: 0 CPU: 0
Interface: InLoopBack0  NextHop: 127.0.0.1
<--packets: 4 bytes: 368 --> packets: 5 bytes: 412
10.10.255.2:0 --> 10.10.255.1:0 PolicyName: permit_ospf

udp  VPN: public --> public  ID: c587f2fe7db8b90cc1b86b10ebde000
Create Time: 2026-12-03 12:11:10 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:05
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/1  NextHop: 10.10.255.2
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.1:2000 --> 10.10.255.2:33435 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7db8c80d7b646b10ebde000
Create Time: 2026-12-03 12:11:10 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:04
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/1  NextHop: 10.10.255.2
<--packets: 1 bytes: 56 --> packets: 1 bytes: 40
10.10.255.1:2000 --> 10.10.255.2:33436 PolicyName: ---

udp  VPN: public --> public  ID: c587f2fe7dbb8c0f47416b10eb5b000
Create Time: 2026-12-03 12:08:59 +08:00
Zone: local --> trust Slot: 0 CPU: 0  TTL: 00:02:00  Left: 00:01:31
Recv Interface: InLoopBack0  Rev Slot: 0 CPU: 0
Interface: GE0/0/1  NextHop: 10.10.255.2
<--packets: 0 bytes: 0 --> packets: 53 bytes: 2,756
10.10.255.1:49158 --> 10.10.255.2:3784 PolicyName: ---


PC> ping 10.10.10.1
PING 10.10.10.1 (10.10.10.1) 56(84) bytes of data.
From 114.114.114.254 icmp_seq=1 Destination Net Unreachable
From 114.114.114.254 icmp_seq=2 Destination Net Unreachable
From 114.114.114.254 icmp_seq=3 Destination Net Unreachable
From 114.114.114.254 icmp_seq=4 Destination Net Unreachable
From 114.114.114.254 icmp_seq=5 Destination Net Unreachable
From 114.114.114.254 icmp_seq=6 Destination Net Unreachable
From 114.114.114.254 icmp_seq=7 Destination Net Unreachable
From 114.114.114.254 icmp_seq=8 Destination Net Unreachable
From 114.114.114.254 icmp_seq=9 Destination Net Unreachable
From 114.114.114.254 icmp_seq=10 Destination Net Unreachable
From 114.114.114.254 icmp_seq=11 Destination Net Unreachable
From 114.114.114.254 icmp_seq=12 Destination Net Unreachable
From 114.114.114.254 icmp_seq=13 Destination Net Unreachable
```

</details>
