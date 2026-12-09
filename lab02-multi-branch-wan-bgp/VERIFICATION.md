# Lab 02 实机验证报告与 BGP 选路实测记录

> **实验状态**：`已完成 / 已实机验证`  
> **验证基准**：本文档对齐 [Lab 02 架构设计](./README.md)（`4 AR + 1 LSW + 4 主机` 实机全终端 9 节点拓扑，20 GB 虚拟机实测稳态内存 `79%`），所有基线巡检、选路/防环验证及排障复盘均基于 eNSP Pro 实机输出留存（长输出已折叠并补充关键排障解析）。

---

## 1. 核心选路、防环与倒换实测（TC-01 ~ TC-04）

| 用例编号 | 测试场景与操作方法 | 监控命令 | 预期表现 | 实测结果（路径 / 状态） | 核验状态 |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **TC-01** | **BGP 选路属性生效**：查看双出口 `Local_Preference` 与 `ISP-B` 回程 `AS_Path` | `HQ-GW1/2`: `display bgp routing-table`<br/>`ISP-B`: `display bgp routing-table 10.1.10.0` | `10.2.10.0/24` 与 `10.3.10.0/24` 均优选 `LocPrf 200` 指向 `ISP-A`；`ISP-B` 优选经 `ISP-A`（`65100 65001`）优于直连（`65001 65001 65001`） | `HQ-GW1/2` 两分支前缀均优选 `LocPrf 200` 经 `ISP-A`；`ISP-B` 优选 `65100 65001`，直连 `65001 65001 65001` 标记 `not preferred for AS-Path` | `[x]` |
| **TC-02** | **防 Transit AS 与端到端往返路径**：核验 `ISP-B` 路由表与 `HQ-PC` ↔ `BR2-PC` 双向追踪 | `ISP-B`: `display bgp routing-table 10.2.10.0`<br/>`HQ-PC` ↔ `BR2-PC`: `mtr` | `ISP-B` 仅学到直连 `ISP-A` 路径（无经 `HQ-GW2` 过境路由）；往返均主走 `ISP-A` | `ISP-B` `10.2.10.0/24` 仅 `1 available`（`AS-path 65100`）；双向 `mtr` 均 5 跳经 `HQ-GW1 ↔ ISP-A ↔ ISP-B`，丢包率 `0.0%` | `[x]` |
| **TC-03** | **双出口断链倒换**：在 `HQ-GW1` 上 `shutdown GE0/0/2`，核验控制面切换与备路径转发 | `HQ-GW1`: `display bgp routing-table 10.3.10.0`<br/>`HQ-PC`: `ping 10.3.10.10` | `HQ-GW1` 撤销直连 EBGP 后切至 IBGP `HQ-GW2 -> ISP-B`，业务由备出口稳定转发 | 控制面 `5s` 内切至 `10.1.254.12`（`Relay 10.1.255.10 GE0/0/1`）；备路径稳态 `53/53` 零丢包且 `ttl=61`（较主路径 `ttl=60` 少 1 跳），注：本次长 Ping 录于断链后稳态，未抓瞬态切换窗口 | `[x]` |
| **TC-04** | **防环与次优路径对比**：验证 `preference 20 200 200` 选路优先级与 `Tag 65100` 双向防回灌 | `HQ-GW2`: `display bgp routing-table 10.2.10.0` & `display ospf routing`<br/>`HQ-GW1`: `display ospf routing` | `EBGP (20) < OSPF ASE (150) < IBGP (200)` 生效消除次优；双点双向引入无路由回灌 | `HQ-GW1` 优选 `EBGP 20`，`HQ-GW2` 优选 `O_ASE 150` 经横联走 `HQ-GW1`；`HQ-GW2` ASE 携带 `Tag 65100`，`HQ-GW1` `ASE: 0` 无回灌 | `[x]` |

### 1.1 TC-01：BGP 出/入向选路属性生效

- **验证要点**：出向通过 `HQ-GW1` 收 `ISP-A` 路由打 `Local_Preference 200` 引导总部主走 `ISP-A`；入向通过 `HQ-GW2` 向 `ISP-B` 发布总部前缀时追加 `65001 65001`，使 `ISP-B` 回程优先选择 `ISP-A`（2 跳 `65100 65001`）而非直连（3 跳 `65001 65001 65001`）。

<details>
<summary>展开查看关键 CLI 节选（HQ-GW1/2 &amp; ISP-B: display bgp routing-table）</summary>

```text
[HQ-GW1]dis bgp routing-table
BGP Local router ID is 10.1.254.11
Status codes: * - valid, > - best, d - damped, a - add path,
              h - history,  i - internal, s - suppressed, S - Stale
Origin      : i - IGP, e - EGP, ? - incomplete

Total Number of Routes: 6
        Network            NextHop                       MED        LocPrf    PrefVal Path/Ogn
*>     10.1.10.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.12                    2          100        0       ?
*>     10.1.20.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.12                    2          100        0       ?
*>     10.2.10.0/24       200.1.1.2                      0          200        0      65100i
*>     10.3.10.0/24       200.1.1.2                                 200        0      65100 65200i


[HQ-GW2]dis bgp routing-table
BGP Local router ID is 10.1.254.12
Status codes: * - valid, > - best, d - damped, a - add path,
              h - history,  i - internal, s - suppressed, S - Stale
Origin      : i - IGP, e - EGP, ? - incomplete

Total Number of Routes: 8
        Network            NextHop                       MED        LocPrf    PrefVal Path/Ogn
*>     10.1.10.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.11                    2          100        0       ?
*>     10.1.20.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.11                    2          100        0       ?
*>i    10.2.10.0/24       10.1.254.11                    0          200        0      65100i
*                         200.2.2.2                                            0      65200 65100i
*>i    10.3.10.0/24       10.1.254.11                               200        0      65100 65200i
*                         200.2.2.2                      0                     0      65200i


[ISP-B-bgp]dis bgp rou 10.1.10.0
BGP local router ID : 200.2.254.2
Local AS number : 65200
Paths:   2 available, 1 best, 1 select, 0 best-external, 0 add-path
BGP routing table entry information of 10.1.10.0/24:
From: 200.100.0.1 (200.1.254.1)
Route Duration: 0d01h40m32s
Direct Out-interface: GE0/0/1
Original nexthop: 200.100.0.1
Qos information : 0x0
AS-path 65100 65001, origin incomplete, pref-val 0, valid, external, best, select, pre 255
Advertised to such 2 peers:
    200.2.2.1
    200.100.0.1

BGP routing table entry information of 10.1.10.0/24:
From: 200.2.2.1 (10.1.254.12)
Route Duration: 0d00h24m55s
Direct Out-interface: GE0/0/0
Original nexthop: 200.2.2.1
Qos information : 0x0
AS-path 65001 65001 65001, origin incomplete, MED 2, pref-val 0, valid, external, pre 255, not preferred for AS-Path
Not advertised to any peer yet
```

</details>

### 1.2 TC-02：防 Transit AS 与端到端往返路径

- **验证要点**：策略生效前 `ISP-B` 曾学到经 `HQ-GW2` 过境访问 `10.2.10.0/24` 的备选路径（`AS-path 65001 65100i`）；施加出向白名单 `ip-prefix hq-pc&server` 后，`ISP-B` 仅保留直连 `ISP-A` 的唯一路径（`Paths: 1 available`），且 `HQ-PC` 与 `BR2-PC` 双向路径均对称经过 `HQ-GW1 ↔ ISP-A ↔ ISP-B`。

<details>
<summary>展开查看关键 CLI 节选（ISP-B 路由表与 HQ-PC / BR2-PC 双向 mtr 追踪）</summary>

```text
[ISP-B-bgp]dis bgp rou 10.2.10.0
BGP local router ID : 200.2.254.2
Local AS number : 65200
Paths:   1 available, 1 best, 1 select, 0 best-external, 0 add-path
BGP routing table entry information of 10.2.10.0/24:
From: 200.100.0.1 (200.1.254.1)
Route Duration: 0d05h27m29s
Direct Out-interface: GE0/0/1
Original nexthop: 200.100.0.1
Qos information : 0x0
AS-path 65100, origin igp, MED 0, pref-val 0, valid, external, best, select, pre 255
Advertised to such 2 peers:
    200.2.2.1
    200.100.0.1


# 1) HQ-PC (10.1.10.10) -> BR2-PC (10.3.10.10)
                             My traceroute  [v0.94]
a1814272be9c (10.1.10.10) -> 10.3.10.10                2026-12-10T01:50:47+0800
Host                                Loss%   Snt   Last   Avg  Best  Wrst StDev
1. _gateway                          0.0%    24    3.4   5.2   2.1  14.8   3.4
2. 10.1.255.2                        0.0%    24   12.8  12.6   6.0  18.5   2.7
3. 200.1.1.2                         0.0%    24   17.9  21.8  12.7  30.1   4.2
4. 200.100.0.2                       0.0%    23   40.4  30.4  21.8  40.4   4.6
5. 10.3.10.10                        0.0%    23   42.7  33.9  22.6  42.7   5.3


# 2) BR2-PC (10.3.10.10) -> HQ-PC (10.1.10.10)
                            My traceroute  [v0.94]
43b41fe38996 (10.3.10.10) -> 10.1.10.10                2026-12-10T01:51:10+0800
Host                                Loss%   Snt   Last   Avg  Best  Wrst StDev
1. _gateway                          0.0%    29    2.3   4.9   2.3   7.6   1.6
2. 200.100.0.1                       0.0%    29    9.4  12.2   6.0  16.6   2.8
3. 200.1.1.1                         0.0%    29   27.3  22.3  15.2  29.3   4.0
4. 10.1.255.1                        0.0%    29   33.7  31.1  23.9  40.0   4.4
5. 10.1.10.10                        0.0%    29   32.2  34.7  21.2  48.1   6.4
```

</details>

### 1.3 TC-03：双出口断链倒换

- **验证要点 & TTL 跳数分析**：
  - **控制面切换**：在 `HQ-GW1` 上执行 `shutdown GE0/0/2` 后，`5s` 内 `10.3.10.0/24` 最佳路由即从 `ISP-A`（`200.1.1.2`, `EBGP pre 20`）切换为由 `HQ-GW2`（`10.1.254.12`）通过 IBGP 发布的备路径（`Relay 10.1.255.10 GE0/0/1`, `AS-path 65200`）。
  - **转发面 TTL 跳数核验（主路径 `ttl=60` → 备路径 `ttl=61`）**：对照基线 2.5，正常主路径经 `ISP-A` 需经过 4 跳三层网元（`ISP-B → ISP-A → HQ-GW1 → HQ-Core`），终端初始 TTL `64` 减 `4` 后实测为 **`ttl=60`**；断链切换至 `ISP-B` 备路径后少经过 `ISP-A`（共 3 跳：`ISP-B → HQ-GW2 → HQ-Core`），实测变为 **`ttl=61`**。
  - **实测说明**：下方 `HQ-PC` 的 `ping 10.3.10.10`（共 53 个包，0% 丢包，平均 RTT `28.251 ms`）从 `icmp_seq=1` 起即全程为 `ttl=61`，说明该长 Ping 是在 `GE0/0/2` 已处于 `shutdown` 状态、流量完成切换至备出口后的稳态下录得的——这以 `ttl=60 → 61` 客观证明流量已切至少 1 跳的 `HQ-GW2 → ISP-B` 备路径并稳定转发，同时需如实注明本次测试未抓取断链与回切瞬间的实时丢包跳号窗口。

<details>
<summary>展开查看关键 CLI 节选（HQ-GW1 shutdown GE0/0/2 前后 BGP 切换与 HQ-PC 备路径 Ping）</summary>

```text
# 1) 断链前：HQ-GW1 直连 ISP-A（EBGP pre 20，LocPrf 200）
[HQ-GW1]dis bgp rou 10.3.10.0
BGP local router ID : 10.1.254.11
Local AS number : 65001
Paths:   1 available, 1 best, 1 select, 0 best-external, 0 add-path
BGP routing table entry information of 10.3.10.0/24:
From: 200.1.1.2 (200.1.254.1)
Route Duration: 0d01h08m36s
Direct Out-interface: GE0/0/2
Original nexthop: 200.1.1.2
Qos information : 0x0
AS-path 65100 65200, origin igp, localpref 200, pref-val 0, valid, external, best, select, pre 20
Advertised to such 1 peers:
    10.1.254.12

# 2) 执行 shutdown GE0/0/2 后 5 秒：切至 HQ-GW2 传递的 IBGP 路径（pre 200）
[HQ-GW1]int g0/0/2
[HQ-GW1-GE0/0/2]shutdown
[HQ-GW1-GE0/0/2]q
[HQ-GW1]dis bgp rou 10.3.10.0
BGP local router ID : 10.1.254.11
Local AS number : 65001
Paths:   1 available, 1 best, 1 select, 0 best-external, 0 add-path
BGP routing table entry information of 10.3.10.0/24:
From: 10.1.254.12 (10.1.254.12)
Route Duration: 0d00h00m05s
Relay IP Nexthop: 10.1.255.10
Relay IP Out-Interface: GE0/0/1
Original nexthop: 10.1.254.12
Qos information : 0x0
AS-path 65200, origin igp, MED 0, localpref 100, pref-val 0, valid, internal, best, select, pre 200, IGP cost 1
Not advertised to any peer yet

# 3) 断链稳态后 HQ-PC Ping BR2-PC（全程 ttl=61，较正常主路径 ttl=60 少经 ISP-A 1 跳）
PC> ping 10.3.10.10
PING 10.3.10.10 (10.3.10.10) 56(84) bytes of data.
64 bytes from 10.3.10.10: icmp_seq=1 ttl=61 time=32.1 ms
64 bytes from 10.3.10.10: icmp_seq=2 ttl=61 time=28.5 ms
64 bytes from 10.3.10.10: icmp_seq=3 ttl=61 time=20.8 ms
64 bytes from 10.3.10.10: icmp_seq=4 ttl=61 time=28.2 ms
64 bytes from 10.3.10.10: icmp_seq=5 ttl=61 time=30.3 ms
... (省略 seq 6~49 连续 ttl=61 正常响应，延时 19.0~37.9 ms) ...
64 bytes from 10.3.10.10: icmp_seq=50 ttl=61 time=28.9 ms
64 bytes from 10.3.10.10: icmp_seq=51 ttl=61 time=31.2 ms
64 bytes from 10.3.10.10: icmp_seq=52 ttl=61 time=35.1 ms
64 bytes from 10.3.10.10: icmp_seq=53 ttl=61 time=32.1 ms

--- 10.3.10.10 ping statistics ---
53 packets transmitted, 53 received, 0% packet loss, time 52070ms
rtt min/avg/max/mdev = 18.976/28.251/37.925/4.232 ms
```

</details>

### 1.4 TC-04：防环与次优路径对比

- **验证要点**：确认配置 `preference 20 200 200` 后形成 **`EBGP (20) < OSPF ASE (150) < IBGP (200)`** 优先级梯度——在 `HQ-GW1`（见 2.3 节）`10.2.10.0/24` 优选直连 `EBGP (20)` 而非被 `OSPF ASE (150)` 抢占；在 `HQ-GW2` 上因 `ISP-A` 方向 `LocPrf 200` 在 BGP 内优于直连 `ISP-B`（`LocPrf 100`），BGP 选中来自 `HQ-GW1` 的 IBGP 路径（`pre 200`），进而在 IP 路由表让位于 `OSPF ASE (150)` 经横联 `10.1.255.9` 转出（见 2.3 节），同时 OSPF ASE 携带 `Tag 65100` 且 `HQ-GW1` 侧 `ASE: 0`（见 2.4 节），彻底阻断双向引入回灌。

<details>
<summary>展开查看关键 CLI 节选（HQ-GW2 10.2.10.0/24 BGP 选路细节与 OSPF ASE Tag 65100）</summary>

```text
[HQ-GW2]dis bgp rou 10.2.10.0
BGP local router ID : 10.1.254.12
Local AS number : 65001
Paths:   2 available, 1 best, 1 select, 0 best-external, 0 add-path
BGP routing table entry information of 10.2.10.0/24:
From: 10.1.254.11 (10.1.254.11)
Route Duration: 0d00h01m10s
Relay IP Nexthop: 10.1.255.9
Relay IP Out-Interface: GE0/0/1
Original nexthop: 10.1.254.11
Qos information : 0x0
AS-path 65100, origin igp, MED 0, localpref 200, pref-val 0, valid, internal, best, select, pre 200, IGP cost 1
Not advertised to any peer yet

BGP routing table entry information of 10.2.10.0/24:
From: 200.2.2.2 (200.2.254.2)
Route Duration: 0d05h43m23s
Direct Out-interface: GE0/0/2
Original nexthop: 200.2.2.2
Qos information : 0x0
AS-path 65200 65100, origin igp, pref-val 0, valid, external, pre 20, not preferred for Local_Pref (use default local-preference 100)
Not advertised to any peer yet


[HQ-GW2]dis ospf rou
OSPF Process 1 with Router ID 10.1.254.12

Routing for Network
------------------------------------------------------------------------------
Destination            Cost Type       Next-Hop        AdvRouter       Area
10.1.10.0/24              2 Stub       10.1.255.5      10.1.254.1      0.0.0.0
10.1.20.0/24              2 Stub       10.1.255.5      10.1.254.1      0.0.0.0
10.1.254.1/32             1 Stub       10.1.255.5      10.1.254.1      0.0.0.0
10.1.254.11/32            1 Stub       10.1.255.9      10.1.254.11     0.0.0.0
10.1.254.12/32            0 Direct     10.1.254.12     10.1.254.12     0.0.0.0
10.1.255.0/30             2 Transit    10.1.255.9      10.1.254.11     0.0.0.0
10.1.255.0/30             2 Transit    10.1.255.5      10.1.254.11     0.0.0.0
10.1.255.4/30             1 Direct     10.1.255.6      10.1.254.12     0.0.0.0
10.1.255.8/30             1 Direct     10.1.255.10     10.1.254.12     0.0.0.0

Routing for ASEs
------------------------------------------------------------------------------
Destination              Cost Type              Tag Next-Hop        AdvRouter
10.2.10.0/24                1 Type2           65100 10.1.255.9      10.1.254.11
10.3.10.0/24                1 Type2           65100 10.1.255.9      10.1.254.11

Total Nets: 10
Intra Area: 8  Inter Area: 0  ASE: 2  NSSA: 0
```

</details>

---

## 2. 基线状态巡检清单（Pre-Test Baseline）

| 验证模块 | 执行设备 | 验证命令 | 期望输出状态 | 实机核对 |
| :--- | :--- | :--- | :--- | :---: |
| **2.1 总部 OSPF 与实机网段** | `HQ-Core`, `HQ-GW1`, `HQ-GW2` | `display ospf peer brief`<br/>`display ip routing-table 10.1.20.0` | 三方在 Area 0 建立全 `Full` 邻接；`Vlanif10/20` 业务网段精确发布进 Area 0 | `[x]` |
| **2.2 IBGP / EBGP 邻居** | `HQ-GW1`, `HQ-GW2`, `ISP-A`, `ISP-B` | `display bgp peer` | `HQ-GW1 ↔ HQ-GW2`（`LoopBack0` IBGP）及三对 EBGP 邻居全部处于 `Established` | `[x]` |
| **2.3 `next-hop-local` 与优先级** | `HQ-GW1`, `HQ-GW2` | `display bgp routing-table`<br/>`display ip routing-table 10.2.10.0` | IBGP 学到对端分支下一跳可达；`HQ-GW1` `EBGP 20`、`HQ-GW2` `O_ASE 150` 层次分明 | `[x]` |
| **2.4 双向引入 Tag 与防回灌** | `HQ-GW1`, `HQ-GW2` | `display ospf routing` | `HQ-GW1` 本地引入处 `ASE: 0`；`HQ-GW2` 收到分支外部路由携带 `Tag 65100` 且无 `10.1.0.0/16` 回灌 | `[x]` |
| **2.5 端到端业务互通基线** | `HQ-PC`, `BR1-PC` | `ping 10.1.20.1` / `10.2.10.1` / `10.3.10.10` | 总部与 `HQ-Server`（`.20.1`）、`BR1-PC`（`.2.10.1`）、`BR2-PC`（`.3.10.10`）全网 0 丢包互通 | `[x]` |

### 2.1 总部 OSPF 邻接与业务网段可达

<details>
<summary>展开查看实机基线输出（HQ-Core / HQ-GW1 / HQ-GW2: display ospf peer brief &amp; 10.1.20.0 路由）</summary>

```text
[HQ-Core]dis ospf pe brief
OSPF Process 1 with Router ID 10.1.254.1
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         Vlanif801                  10.1.254.11          Full
0.0.0.0         Vlanif802                  10.1.254.12          Full
-----------------------------------------------------------------------------
[HQ-Core]dis ip rou 10.1.20.0
Routing Table : _public_
Summary Count : 1
Destination/Mask    Proto   Pre  Cost        Flags NextHop         Interface
    10.1.20.0/24    Direct  0    0             D   10.1.20.254     Vlanif20


[HQ-GW1]dis osp pe br
OSPF Process 1 with Router ID 10.1.254.11
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         GE0/0/0                    10.1.254.1           Full
0.0.0.0         GE0/0/1                    10.1.254.12          Full
-----------------------------------------------------------------------------
[HQ-GW1]dis ip rou 10.1.20.0
Routing Table : _public_
Summary Count : 1
Destination/Mask    Proto   Pre  Cost        Flags NextHop         Interface
    10.1.20.0/24    OSPF    10   2             D   10.1.255.1      GE0/0/0


[HQ-GW2]dis os pe br
OSPF Process 1 with Router ID 10.1.254.12
                Peer Statistic Information
Total number of peer(s): 2
Peer(s) in full state: 2
-----------------------------------------------------------------------------
Area Id         Interface                  Neighbor id          State
0.0.0.0         GE0/0/0                    10.1.254.1           Full
0.0.0.0         GE0/0/1                    10.1.254.11          Full
-----------------------------------------------------------------------------
[HQ-GW2]dis ip rou 10.1.20.0
Routing Table : _public_
Summary Count : 1
Destination/Mask    Proto   Pre  Cost        Flags NextHop         Interface
    10.1.20.0/24    OSPF    10   2             D   10.1.255.5      GE0/0/0
```

</details>

### 2.2 全网 IBGP / EBGP 邻居状态

<details>
<summary>展开查看实机基线输出（HQ-GW1 / HQ-GW2 / ISP-A / ISP-B: display bgp peer）</summary>

```text
[HQ-GW1]dis bgp pe
BGP local router ID        : 10.1.254.11
Local AS number            : 65001
Total number of peers      : 2
Peers in established state : 2

Peer                             V          AS  MsgRcvd  MsgSent  OutQ  Up/Down       State  PrefRcv
10.1.254.12                      4       65001      547      541     0 07:39:13 Established        2
200.1.1.2                        4       65100       28       26     0 00:18:45 Established        2


[HQ-GW2]dis bgp pe
BGP local router ID        : 10.1.254.12
Local AS number            : 65001
Total number of peers      : 2
Peers in established state : 2

Peer                             V          AS  MsgRcvd  MsgSent  OutQ  Up/Down       State  PrefRcv
10.1.254.11                      4       65001      540      547     0 07:39:20 Established        4
200.2.2.2                        4       65200      485      478     0 06:48:03 Established        2


[ISP-A]dis bgp pe
BGP local router ID        : 200.1.254.1
Local AS number            : 65100
Total number of peers      : 2
Peers in established state : 2

Peer                             V          AS  MsgRcvd  MsgSent  OutQ  Up/Down       State  PrefRcv
200.1.1.1                        4       65001       26       28     0 00:19:00 Established        2
200.100.0.2                      4       65200      479      475     0 06:42:21 Established        1


[ISP-B]dis bgp pe
BGP local router ID        : 200.2.254.2
Local AS number            : 65200
Total number of peers      : 2
Peers in established state : 2

Peer                             V          AS  MsgRcvd  MsgSent  OutQ  Up/Down       State  PrefRcv
200.2.2.1                        4       65001      478      486     0 06:48:15 Established        2
200.100.0.1                      4       65100      475      479     0 06:42:26 Established        3
```

</details>

### 2.3 `next-hop-local` 与路由优先级基线

<details>
<summary>展开查看实机基线输出（HQ-GW1 / HQ-GW2: BGP 路由表与 10.2.10.0/24 全局路由对比）</summary>

```text
[HQ-GW1]dis bgp routing-table
BGP Local router ID is 10.1.254.11
Total Number of Routes: 6
        Network            NextHop                       MED        LocPrf    PrefVal Path/Ogn
*>     10.1.10.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.12                    2          100        0       ?
*>     10.1.20.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.12                    2          100        0       ?
*>     10.2.10.0/24       200.1.1.2                      0          200        0      65100i
*>     10.3.10.0/24       200.1.1.2                                 200        0      65100 65200i

[HQ-GW1]dis ip rou 10.2.10.0
Routing Table : _public_
Summary Count : 1
Destination/Mask    Proto   Pre  Cost        Flags NextHop         Interface
    10.2.10.0/24    EBGP    20   0             RD  200.1.1.2       GE0/0/2


[HQ-GW2]dis bgp routing-table
BGP Local router ID is 10.1.254.12
Total Number of Routes: 8
        Network            NextHop                       MED        LocPrf    PrefVal Path/Ogn
*>     10.1.10.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.11                    2          100        0       ?
*>     10.1.20.0/24       0.0.0.0                        2                     0       ?
* i                       10.1.254.11                    2          100        0       ?
*>i    10.2.10.0/24       10.1.254.11                    0          200        0      65100i
*                         200.2.2.2                                            0      65200 65100i
*>i    10.3.10.0/24       10.1.254.11                               200        0      65100 65200i
*                         200.2.2.2                      0                     0      65200i

[HQ-GW2]dis ip rou 10.2.10.0
Routing Table : _public_
Summary Count : 1
Destination/Mask    Proto   Pre  Cost        Flags NextHop         Interface
    10.2.10.0/24    O_ASE   150  1             D   10.1.255.9      GE0/0/1
```

</details>

### 2.4 双向重分发 Tag 65100 与零回灌核验

<details>
<summary>展开查看实机基线输出（HQ-GW1 / HQ-GW2: display ospf routing）</summary>

```text
[HQ-GW1]dis ospf rou
OSPF Process 1 with Router ID 10.1.254.11

Routing for Network
------------------------------------------------------------------------------
Destination            Cost Type       Next-Hop        AdvRouter       Area
10.1.10.0/24              2 Stub       10.1.255.1      10.1.254.1      0.0.0.0
10.1.20.0/24              2 Stub       10.1.255.1      10.1.254.1      0.0.0.0
10.1.254.1/32             1 Stub       10.1.255.1      10.1.254.1      0.0.0.0
10.1.254.11/32            0 Direct     10.1.254.11     10.1.254.11     0.0.0.0
10.1.254.12/32            1 Stub       10.1.255.10     10.1.254.12     0.0.0.0
10.1.255.0/30             1 Direct     10.1.255.2      10.1.254.11     0.0.0.0
10.1.255.4/30             2 Transit    10.1.255.10     10.1.254.12     0.0.0.0
10.1.255.4/30             2 Transit    10.1.255.1      10.1.254.12     0.0.0.0
10.1.255.8/30             1 Direct     10.1.255.9      10.1.254.11     0.0.0.0

Total Nets: 8
Intra Area: 8  Inter Area: 0  ASE: 0  NSSA: 0


[HQ-GW2]dis ospf rou
OSPF Process 1 with Router ID 10.1.254.12

Routing for Network
------------------------------------------------------------------------------
Destination            Cost Type       Next-Hop        AdvRouter       Area
10.1.10.0/24              2 Stub       10.1.255.5      10.1.254.1      0.0.0.0
10.1.20.0/24              2 Stub       10.1.255.5      10.1.254.1      0.0.0.0
10.1.254.1/32             1 Stub       10.1.255.5      10.1.254.1      0.0.0.0
10.1.254.11/32            1 Stub       10.1.255.9      10.1.254.11     0.0.0.0
10.1.254.12/32            0 Direct     10.1.254.12     10.1.254.12     0.0.0.0
10.1.255.0/30             2 Transit    10.1.255.9      10.1.254.11     0.0.0.0
10.1.255.0/30             2 Transit    10.1.255.5      10.1.254.11     0.0.0.0
10.1.255.4/30             1 Direct     10.1.255.6      10.1.254.12     0.0.0.0
10.1.255.8/30             1 Direct     10.1.255.10     10.1.254.12     0.0.0.0

Routing for ASEs
------------------------------------------------------------------------------
Destination              Cost Type              Tag Next-Hop        AdvRouter
10.2.10.0/24                1 Type2           65100 10.1.255.9      10.1.254.11
10.3.10.0/24                1 Type2           65100 10.1.255.9      10.1.254.11

Total Nets: 10
Intra Area: 8  Inter Area: 0  ASE: 2  NSSA: 0
```

</details>

### 2.5 端到端业务互通实测（HQ-PC & BR1-PC）

<details>
<summary>展开查看实机基线输出（HQ-PC 与 BR1-PC 跨区域 Ping 实测）</summary>

```text
# 1) HQ-PC (10.1.10.10) -> HQ-Server / BR1-PC / BR2-PC
PC> ping 10.1.20.1
PING 10.1.20.1 (10.1.20.1) 56(84) bytes of data.
64 bytes from 10.1.20.1: icmp_seq=1 ttl=63 time=14.1 ms
64 bytes from 10.1.20.1: icmp_seq=2 ttl=63 time=10.9 ms
64 bytes from 10.1.20.1: icmp_seq=3 ttl=63 time=9.78 ms
64 bytes from 10.1.20.1: icmp_seq=4 ttl=63 time=10.7 ms
64 bytes from 10.1.20.1: icmp_seq=5 ttl=63 time=7.70 ms
--- 10.1.20.1 ping statistics ---
5 packets transmitted, 5 received, 0% packet loss, time 4006ms
rtt min/avg/max/mdev = 7.698/10.636/14.105/2.071 ms

PC> ping 10.2.10.1
PING 10.2.10.1 (10.2.10.1) 56(84) bytes of data.
64 bytes from 10.2.10.1: icmp_seq=1 ttl=61 time=29.7 ms
64 bytes from 10.2.10.1: icmp_seq=2 ttl=61 time=32.8 ms
64 bytes from 10.2.10.1: icmp_seq=3 ttl=61 time=22.2 ms
--- 10.2.10.1 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2004ms
rtt min/avg/max/mdev = 22.232/28.243/32.825/4.441 ms

PC> ping 10.3.10.10
PING 10.3.10.10 (10.3.10.10) 56(84) bytes of data.
64 bytes from 10.3.10.10: icmp_seq=1 ttl=60 time=36.7 ms
64 bytes from 10.3.10.10: icmp_seq=2 ttl=60 time=25.7 ms
--- 10.3.10.10 ping statistics ---
2 packets transmitted, 2 received, 0% packet loss, time 1001ms
rtt min/avg/max/mdev = 25.737/31.203/36.670/5.466 ms


# 2) BR1-PC (10.2.10.1) -> HQ-PC / HQ-Server / BR2-PC
PC> ping 10.1.10.10
PING 10.1.10.10 (10.1.10.10) 56(84) bytes of data.
64 bytes from 10.1.10.10: icmp_seq=1 ttl=61 time=28.1 ms
64 bytes from 10.1.10.10: icmp_seq=2 ttl=61 time=28.9 ms
--- 10.1.10.10 ping statistics ---
2 packets transmitted, 2 received, 0% packet loss, time 1001ms
rtt min/avg/max/mdev = 28.091/28.508/28.926/0.417 ms

PC> ping 10.1.20.1
PING 10.1.20.1 (10.1.20.1) 56(84) bytes of data.
64 bytes from 10.1.20.1: icmp_seq=1 ttl=61 time=23.8 ms
64 bytes from 10.1.20.1: icmp_seq=2 ttl=61 time=28.5 ms
--- 10.1.20.1 ping statistics ---
2 packets transmitted, 2 received, 0% packet loss, time 1002ms
rtt min/avg/max/mdev = 23.755/26.122/28.490/2.367 ms

PC> ping 10.3.10.10
PING 10.3.10.10 (10.3.10.10) 56(84) bytes of data.
64 bytes from 10.3.10.10: icmp_seq=1 ttl=62 time=20.9 ms
64 bytes from 10.3.10.10: icmp_seq=2 ttl=62 time=11.3 ms
--- 10.3.10.10 ping statistics ---
2 packets transmitted, 2 received, 0% packet loss, time 1002ms
rtt min/avg/max/mdev = 11.295/16.110/20.926/4.815 ms
```

</details>

---

## 3. 排障复盘与关键坑位总结

> 本节沉淀 Lab 02 从拓扑搭建、Underlay 互通到 BGP/OSPF 策略联调全过程中实测踩中并定位解决的 **7 类典型工程问题**，供后续排错与实操复盘参考。

| 序号 | 故障 / 阻塞现象 | 根本原因 | 修复方案与验证要点 |
| :---: | :--- | :--- | :--- |
| **1** | **核心侧规划与网关不可达**：`HQ-PC` ping 网关报 `Destination Host Unreachable`，且初期拟将双上行放入同一 `VLAN 30` / 上行放通全 VLAN | `HQ-Core` 实机接法为 `GE1/0/1~4`；单一 `Vlanif` 无法为两个上行 `/30` 同时建 OSPF 邻居（华为 OSPF 不基于 `sub` 从地址建邻）；路由器 `GE0/0/0` 不收带 Tag 帧；无 UP 端口的 `VLAN 40` 无法激活 | 双上行拆分为独立 `Access VLAN 801 / 802` 对接三层口，下行仅各自划入 Access `VLAN 10 / 20`，带内管理改用 `LoopBack0` 宣告进 OSPF |
| **2** | **总部业务网段漏宣告 OSPF**：`HQ-GW2` 学到 `6` 条 OSPF 路由却缺失 `10.1.10.0/24` 与 `10.1.20.0/24` | `HQ-Core` 仅将 `LoopBack0` 与上行互联口宣告进 OSPF Area 0，遗漏业务网关 `Vlanif10` 与 `Vlanif20` | 将两业务网段补宣告进 Area 0 并配置 `silent-interface` 阻断无谓 Hello 泛洪；`HQ-GW2` OSPF 路由表由 `6` 条增至 `8` 条 |
| **3** | **IBGP 卡在 `Active` 与单边 `connect-interface` 隐患**：`HQ-GW2` `MsgRcvd/Sent=0`，仅在 `HQ-GW1` 补配后瞬间 `Established` | 未指定更新源时 BGP 默认使用出接口物理 IP（`10.1.255.10`）发起 TCP 179 建连，被对端拒绝；仅单侧配置虽靠对端主动 SYN 建起会话，但本端主动重连仍会失败，且缺 `next-hop-local` 会导致 EBGP 路由递归失效 | `HQ-GW1` 与 `HQ-GW2` 双端对称配置 `connect-interface LoopBack0` 及 `next-hop-local`，确保震荡自愈与下发路由下一跳可达 |
| **4** | **VRP 接口 `ip add` 漏掩码跨视图回退**：报错 `The address or address set is not created...`，随后输 `32` 报 `Too many parameters` | 在 `[ISP-A-LoopBack0]` 下输入不带掩码的 `ip add 200.1.254.1` 时，命令行将其回退匹配为系统视图的 `ip address-set` 并静默退回 `[ISP-A]`，导致后续参数在错误视图下报错 | 重新进入 `interface LoopBack0`，在同一行完整输入 `ip address 200.1.254.1 32` |
| **5** | **运营商间 EBGP `Idle 00:00:01` 秒级震荡**：`ISP-A` 与 `ISP-B` 互 ping 正常，但邻居始终 `Idle` 且收发计数归零 | `ISP-A` 将对端 `200.100.0.2` 的 AS 号误配为 `65002`（应为 `65200`）；TCP 建连后交换 Open 报文触发 `Bad Peer AS` Notification 每秒拆链清零；华为不允许直接修改已有 Peer 的 AS 号 | 在 `ISP-A` 上执行 `undo peer 200.100.0.2` 删除错误邻居后以 `as-number 65200` 重建，并在 `ipv4-family unicast` 下重新激活 |
| **6** | **双向重分发 `Route-Policy` 逻辑陷阱**：`ospf2bgp deny node 10` 同时写了 `if-match tag 65100` 与 `if-match ip-prefix deny_hq_floodback`；另遇 `node?` 视图提示与前缀列表双重否定混淆 | 同一个 `Route-Policy` 节点下多条 `if-match` 为 **AND（与）关系**：带有 `Tag 65100` 的分支路由不匹配 `10.1.0.0/16`，导致 `deny node 10` 被绕过；此外被 `deny` 节点引用的 `ip-prefix` 自身动作必须为 `permit` | `ospf2bgp deny node 10` 仅保留 `if-match tag 65100`，`permit node 20` 仅用 `hq-pc&server` 白名单放行 `10.1.10.0/24` 与 `10.1.20.0/24`；`bgp2ospf deny node 10` 单独用 `deny_hq_floodback`（`permit 10.1.0.0 16 less-equal 32`）阻断总部路由回灌，并保持 `import-route bgp` 默认不引入 IBGP |
| **7** | **防 Transit AS 实测消除与 `apply as-path` 覆盖陷阱**：策略前 `ISP-B` 实测到经 `HQ-GW2` 的 `65001 65100i` 过境路径；分段写两条 `apply as-path 65001 additive` 仅生效 1 次追加 | 同一邻居的同一方向仅能绑定 **1 条** `route-policy`，后绑定的会覆盖前者；同一节点下多行 `apply as-path` 也会彼此覆盖而非叠加；同时 `peer ... route-policy` 无法直接引用 `ip-prefix` | 在 `HQ-GW2 -> ISP-B` 方向合并为单条 `export` 策略（`if-match ip-prefix hq-pc&server` + 单行 `apply as-path 65001 65001 additive`）；`HQ-GW1 -> ISP-A` 仅放行 `hq-pc&server`；执行用户视图 `refresh bgp` 软刷新后，过境路径彻底消失 |

---

## 4. 选做扩展验证位（可选）

- **按前缀差异化负载均衡（Per-Prefix LP）**：`10.2.10.0/24` 走 `ISP-A`、`10.3.10.0/24` 走 `ISP-B` 实测结果：`[未测 / 可选]`
- **同运营商双链路 `MED` 选路**：配置 `apply cost` 控制对端入向流量实测结果：`[未测 / 可选]`
