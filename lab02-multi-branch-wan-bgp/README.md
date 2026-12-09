# Lab 02：企业多分支广域互联与双 ISP 出口选路

> **实验定位**：跨区域广域互联、多出口 BGP 策略路由与双点双向防环工程实践（HCIP-Datacom 实战级 · 已完成 eNSP Pro 实机搭建与验证）  
> **设备规模**：**5 台网络设备**（`ensp-lsw` ×1、`ensp-ar` ×4）+ **4 台主机**（`pc-client` ×3、`pc-server` ×1，共 9 节点；20 GB 虚拟机实测稳态内存 `79%`）  
> **核心技术**：`双 ISP 全 BGP 互联` · `OSPF/BGP 双点双向重分发防环` · `BGP 出/入向选路 (LP / AS-Path)` · `IP-Prefix 防 Transit AS` · `选做 MED`

---

## 1. 拓扑架构与实机画布

![Lab 02 企业多分支广域互联与双 ISP 出口选路拓扑](./assets/wan-bgp-topology.svg)

<details>
<summary>展开对照 eNSP Pro 实机沙箱画布截图（lab02-multi-branch-wan-bgp）</summary>

![Lab 02 eNSP Pro 实机画布截图](./assets/wan-bgp-screenshot.png)

</details>

---

## 2. 核心工程设计决策（Why & Trade-offs）

1. **20 GB 内存上限下的 4 AR + 4 实机终端稳态架构**
   - **算力权衡**：实测单台 `ensp-ar` 启动与运行需占用约 `2~3 GB` 内存配额；在 `~20 GB`（`19.59 GB`）虚拟机下运行 6 台 AR 会触发 88%~90% 准入保护导致节点卡在 49%。
   - **全真终端落地**：在严控 `ensp-ar ≤ 4`（`HQ-GW1/2` + `ISP-A/B`）的前提下，实机配置完整部署 **4 台真实主机**——`HQ-PC`（`10.1.10.10/24`）、`HQ-Server`（`10.1.20.1/24`）、`BR1-PC`（`10.2.10.1/24`）与 `BR2-PC`（`10.3.10.10/24`），替代早期 `LoopBack1` 模拟方案，全网共 9 个节点，实测稳态内存 `79%`（CPU `4%`），留足准入安全余量。
   - **分批开机顺序**：先分两批启动 4 台 `ensp-ar`（`HQ-GW1/2` 变绿后再启 `ISP-A/B`）→ 再启 `HQ-Core`（`ensp-lsw`）→ 最后启动 4 台主机终端。
2. **OSPF ↔ BGP 双点双向重分发防环与次优路径防护**
   - **独立 VLAN 对接三层上行**：`HQ-Core` 采用 `GE1/0/1`（`Access VLAN 801`）与 `GE1/0/2`（`Access VLAN 802`）分别对接 `HQ-GW1/2` 三层口，避免同一 `Vlanif` 配置 `secondary` IP 无法建立 OSPF 邻居的问题；下行 `Vlanif10/20` 配置 `silent-interface`。
   - **双向 Tag + IP-Prefix 防回灌**：`OSPF → BGP` 拒绝 `tag 65100` 路由并仅用白名单 `hq-pc&server` 放行 `10.1.10.0/24` 与 `10.1.20.0/24`；`BGP → OSPF` 通过 `deny_hq_floodback`（`10.1.0.0/16 le 32`）阻断总部网段回灌，仅放行分支前缀并打上 `tag 65100`（保持默认不将 IBGP 路由引入 OSPF）。
   - **华为 VRP 次优路径防护**：华为默认优先级 `OSPF ASE (150) < BGP (255)`，若不调整会导致 `HQ-GW2` 放弃直连 EBGP 而绕行横联链路。通过配置 `preference 20 200 200`，形成 **`OSPF Internal (10) < EBGP (20) < OSPF ASE (150) < IBGP (200)`**，彻底消除次优路径。
3. **BGP 出/入向精细选路与防 Transit AS**
   - **Outbound（`Local_Preference`）**：`HQ-GW1` 在 `ISP-A` 入方向设置 `LocPrf 200`（`HQ-GW2` 保持默认 `100`），引导总部访问两分支流量均主走 `ISP-A`，断链自动切换 `ISP-B`。
   - **Inbound（`AS-Path` 追加）**：`HQ-GW2` 向 `ISP-B` 发布总部网段时在单条 `apply as-path` 中并行追加 `65001 65001`，使 `ISP-B` 回程经 `ISP-A`（长度 2）优于直连 `HQ-GW2`（长度 3），实现端到端往返主走 `ISP-A`。
   - **防 Transit AS**：双出口对外仅放行 `ip-prefix hq-pc&server` 总部自有网段，彻底消除策略前实测出现的经 `HQ-GW2` 过境 `65001 65100i` 路由（可选扩展：按前缀差异化 LP 分流，或同 ISP 场景 `MED` 选路）。
4. **实机排障关键要点**
   - 排错过程中重点定位并解决了 `IBGP` 单边 `connect-interface LoopBack0` 与缺失 `next-hop-local` 隐患、VRP 接口视图 `ip add` 漏写掩码跨视图回退、`ISP-A` 误配远端 AS `65002` 导致 EBGP `1s` 震荡、同 `Route-Policy` 节点多 `if-match` **AND** 逻辑绕过过滤、以及单邻居 `export` 多策略覆盖与 `apply as-path` 分行覆盖等 7 类问题，完整复盘见 [VERIFICATION.md](./VERIFICATION.md#3-排障复盘与关键坑位总结)。

---

## 3. 核心实测结论（TC-01 ~ TC-04）

> **状态**：`已完成 / 已实机验证`。全量控制面/转发面基线、选路/倒换实测证据及 7 类排障复盘均已沉淀至 [VERIFICATION.md](./VERIFICATION.md)。

| 验证编号 | 验证场景 | 实测关键表现 | 状态 |
| :--- | :--- | :--- | :---: |
| **TC-01** | **BGP 选路属性生效** | `HQ-GW1/2` 两分支前缀均优选 `LocPrf 200` 指向 `ISP-A`；`ISP-B` 回程优选 `65100 65001`，直连 `65001 65001 65001` 标记 `not preferred for AS-Path` | `[x]` |
| **TC-02** | **防 Transit AS 与往返路径** | `ISP-B` `10.2.10.0/24` 仅学到直连 `ISP-A`（彻底消除策略前 `65001 65100i` 过境路径）；`HQ-PC ↔ BR2-PC` 双向 `mtr` 均 5 跳走 `ISP-A`，丢包率 `0.0%` | `[x]` |
| **TC-03** | **双出口断链倒换** | `HQ-GW1` `shutdown GE0/0/2` 后控制面 `5s` 内切至 IBGP `10.1.254.12`；`HQ-PC` 备路径稳态 `53/53` 零丢包且 `ttl=61`（较正常主路径 `ttl=60` 少 1 跳，注：长 Ping 录于断链后稳态，未抓瞬态切换窗口） | `[x]` |
| **TC-04** | **防环与次优路径对比** | `HQ-GW1` 优选 `EBGP 20`、`HQ-GW2` 优选 `O_ASE 150` 经横联走 `HQ-GW1`；`HQ-GW2` ASE 携带 `Tag 65100`，`HQ-GW1` `ASE: 0` 无回灌 | `[x]` |

👉 **[查看完整实机验证报告、CLI 证据与排障复盘 → VERIFICATION.md](./VERIFICATION.md)**

---

## 4. 详细工程规划表（LLD，按需展开）

<details>
<summary>展开查看：AS 号与 LoopBack 规划表</summary>

| 设备名称 | 机型 | 所属 AS | LoopBack0 (Router-ID) | 角色定位 |
| :--- | :--- | :--- | :--- | :--- |
| `HQ-Core` | `ensp-lsw` | — (纯 OSPF) | `10.1.254.1/32` | 总部核心交换机（严格 10 口约束，实机使用 `GE1/0/1~4`） |
| `HQ-GW1` | `ensp-ar` | `AS 65001` | `10.1.254.11/32` | 总部主出口边界路由器 |
| `HQ-GW2` | `ensp-ar` | `AS 65001` | `10.1.254.12/32` | 总部备出口边界路由器 |
| `ISP-A` | `ensp-ar` | `AS 65100` | `200.1.254.1/32` | 主运营商节点（直连分支 1 实机终端 `BR1-PC`） |
| `ISP-B` | `ensp-ar` | `AS 65200` | `200.2.254.2/32` | 备运营商节点（直连分支 2 实机终端 `BR2-PC`） |

</details>

<details>
<summary>展开查看：物理端口互联矩阵（以 eNSP Pro 实机沙箱为准）</summary>

| 本端设备 | 本端接口 | 对端设备 | 对端接口 | 链路类型与承载说明 |
| :--- | :--- | :--- | :--- | :--- |
| `HQ-Core` | `GE1/0/3` | `HQ-PC` | `GE1/0/0` | Access VLAN `10`（总部办公网段 `10.1.10.0/24`） |
| `HQ-Core` | `GE1/0/4` | `HQ-Server` | `GE1/0/0` | Access VLAN `20`（总部服务器网段 `10.1.20.0/24`） |
| `HQ-Core` | `GE1/0/1` | `HQ-GW1` | `GE0/0/0` | Access VLAN `801` ↔ 三层口（OSPF Area 0） |
| `HQ-Core` | `GE1/0/2` | `HQ-GW2` | `GE0/0/0` | Access VLAN `802` ↔ 三层口（OSPF Area 0） |
| `HQ-GW1` | `GE0/0/1` | `HQ-GW2` | `GE0/0/1` | OSPF Area 0 + IBGP 横联（`connect-interface LoopBack0` / `next-hop-local`） |
| `HQ-GW1` | `GE0/0/2` | `ISP-A` | `GE0/0/0` | EBGP（`AS 65001 <-> AS 65100`） |
| `HQ-GW2` | `GE0/0/2` | `ISP-B` | `GE0/0/0` | EBGP（`AS 65001 <-> AS 65200`） |
| `ISP-A` | `GE0/0/1` | `ISP-B` | `GE0/0/1` | 运营商间 EBGP（`AS 65100 <-> AS 65200`） |
| `ISP-A` | `GE0/0/2` | `BR1-PC` | `GE1/0/0` | 分支 1 业务网关（`10.2.10.254/24` ↔ `.1/24`） |
| `ISP-B` | `GE0/0/2` | `BR2-PC` | `GE1/0/0` | 分支 2 业务网关（`10.3.10.254/24` ↔ `.10/24`） |

</details>

<details>
<summary>展开查看：业务网段与互联链路规划表</summary>

| 链路 / 网段名称 | 网段 | 本端 IP | 对端 IP | 承载协议与说明 |
| :--- | :--- | :--- | :--- | :--- |
| 总部办公网段 | `10.1.10.0/24` | `HQ-Core` (`Vlanif10`): `.254` | `HQ-PC`: `.10` | OSPF Area 0（`silent-interface`） |
| 总部服务器网段 | `10.1.20.0/24` | `HQ-Core` (`Vlanif20`): `.254` | `HQ-Server`: `.1` | OSPF Area 0（`silent-interface`） |
| 总部核心 ↔ GW1 | `10.1.255.0/30` | `HQ-Core` (`Vlanif801`): `.1` | `HQ-GW1` (`GE0/0/0`): `.2` | OSPF Area 0 |
| 总部核心 ↔ GW2 | `10.1.255.4/30` | `HQ-Core` (`Vlanif802`): `.5` | `HQ-GW2` (`GE0/0/0`): `.6` | OSPF Area 0 |
| GW1 ↔ GW2 横联 | `10.1.255.8/30` | `HQ-GW1` (`GE0/0/1`): `.9` | `HQ-GW2` (`GE0/0/1`): `.10` | OSPF Area 0 + IBGP 互联 |
| GW1 ↔ ISP-A | `200.1.1.0/30` | `HQ-GW1` (`GE0/0/2`): `.1` | `ISP-A` (`GE0/0/0`): `.2` | EBGP（`AS 65001 <-> AS 65100`） |
| GW2 ↔ ISP-B | `200.2.2.0/30` | `HQ-GW2` (`GE0/0/2`): `.1` | `ISP-B` (`GE0/0/0`): `.2` | EBGP（`AS 65001 <-> AS 65200`） |
| ISP-A ↔ ISP-B | `200.100.0.0/30` | `ISP-A` (`GE0/0/1`): `.1` | `ISP-B` (`GE0/0/1`): `.2` | 运营商间 EBGP（`AS 65100 <-> AS 65200`） |
| 分支 1 网段（实机终端） | `10.2.10.0/24` | `ISP-A` (`GE0/0/2`): `.254` | `BR1-PC`: `.1` | `ISP-A` 通过 BGP `network 10.2.10.0 24` 宣告 |
| 分支 2 网段（实机终端） | `10.3.10.0/24` | `ISP-B` (`GE0/0/2`): `.254` | `BR2-PC`: `.10` | `ISP-B` 通过 BGP `network 10.3.10.0 24` 宣告 |

</details>

---

## 5. 归档与本地沙箱说明

> **配置归档约定**：本仓库不上传分散的 `.cfg` 配置文件。实操完成后导出的完整 eNSP Pro 沙箱压缩包 `lab02-multi-branch-wan-bgp.zip` 直接保留在本地 `lab02-multi-branch-wan-bgp/` 根目录并由 `.gitignore` 忽略；在线仓库集中沉淀实机对齐的矢量拓扑图、画布截图与 [VERIFICATION.md](./VERIFICATION.md) 实测验证及排障复盘记录。
