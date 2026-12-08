# Lab 02：企业多分支广域互联与双 ISP 出口选路

> **实验定位**：跨区域广域互联、多出口 BGP 策略路由与双点双向防环工程蓝图（HCIP-Datacom 实战级 · 20 GB 内存优化版）  
> **设备规模**：**5 台网络设备**（`ensp-lsw` ×1、`ensp-ar` ×4）+ **2 台主机**（`pc-client` ×2，共 7 节点；20 GB 虚拟机稳态内存约 `65%~70%`）  
> **核心技术**：`双 ISP 全 BGP 互联` · `OSPF/BGP 双点双向重分发防环` · `BGP 出/入向选路 (LP / AS-Path)` · `IP-Prefix 防 Transit AS` · `选做 MED`

---

## 1. 拓扑架构

![Lab 02 企业多分支广域互联与双 ISP 出口选路拓扑](./assets/wan-bgp-topology.svg)

---

## 2. 核心工程设计决策（Why & Trade-offs）

1. **20 GB 内存上限下的 4 AR 轻量模拟架构**
   - **算力权衡**：实测单台 `ensp-ar` 启动与运行需占用约 `2~3 GB` 内存配额；在 `~20 GB`（`19.59 GB`）虚拟机下运行 6 台 AR 会触发 88%~90% 准入保护导致节点卡在 49%。
   - **轻量保留全考点**：采用“核心/分支 LoopBack 模拟 + 实机终端混用”架构——`HQ-CORE LoopBack1`（`10.1.20.1/24`）模拟总部服务器、`ISP-A LoopBack1`（`10.2.10.1/24`）模拟分支 1，分支 2 保留实机终端 `BR2-PC`（`10.3.10.10/24`），全网严控 `ensp-ar ≤ 4`，稳态内存仅约 `65%~70%`。
   - **分批开机顺序**：先分两批启动 4 台 `ensp-ar`（`HQ-GW1/2` 变绿后再启 `ISP-A/B`）→ 再启 `HQ-CORE`（`ensp-lsw`）→ 最后启动 `HQ-PC` 与 `BR2-PC`。
2. **OSPF ↔ BGP 双点双向重分发防环与次优路径防护**
   - **LoopBack 掩码宣告**：`HQ-CORE LoopBack1` 须配置 `ospf network-type p2p`，确保 OSPF 对外通告精确的 `/24` 网段而非 `/32` 主机路由。
   - **双向 Tag + IP-Prefix 防回灌**：`OSPF → BGP` 拒绝 `tag 65100` 路由并仅放行 `HQ-LAN` 前缀；`BGP → OSPF` 拒绝总部 `10.1.0.0/16` 回灌，仅放行分支前缀并打上 `tag 65100`（IBGP 路由默认不引入 OSPF）。
   - **华为 VRP 次优路径防护**：华为默认优先级 `OSPF ASE (150) < BGP (255)`，若不调整会导致 `HQ-GW2` 放弃直连 EBGP 而绕行横联链路。通过调整 BGP 优先级为 `preference 20 200 200`，形成 **`OSPF Internal (10) < EBGP (20) < OSPF ASE (150) < IBGP (200)`**，彻底消除次优路径。
3. **BGP 出/入向精细选路与防 Transit AS**
   - **Outbound（`Local_Preference`）**：`HQ-GW1` 在 `ISP-A` 入方向设置 `LocPrf 200`（`HQ-GW2` 保持默认 `100`），引导总部访问两分支流量均主走 `ISP-A`，断链自动秒切 `ISP-B`。
   - **Inbound（`AS-Path` 追加）**：`HQ-GW2` 向 `ISP-B` 发布总部网段时追加 `65001 65001`，使 `ISP-B` 回程经 `ISP-A`（长度 2）优于直连 `HQ-GW2`（长度 3），实现端到端往返主走 `ISP-A`。
   - **防 Transit AS**：双出口对外仅用 `IP-Prefix` 放行总部自有网段，杜绝总部成为两大运营商之间的过境自治系统（可选扩展：按前缀差异化 LP 分流，或同 ISP 场景 `MED` 选路）。

---

## 3. 计划验证场景与故障注入清单

> **状态**：`蓝图完成 / 待实操落地`。完成实机调试与故障验证后，将把实测结论与关键 `display` / `tracert` 节选沉淀至 [VERIFICATION.md](./VERIFICATION.md)。

| 验证编号 | 验证场景 | 关键核验方法 | 预期工程表现 | 状态 |
| :--- | :--- | :--- | :--- | :---: |
| **TC-01** | BGP 选路属性生效 | `HQ-GW1/2` 查 `display bgp routing-table`；`ISP-B` 查 `10.1.10.0` | 分支路由均优选 `LocPrf 200` 指向 `ISP-A`；`ISP-B` 回程优选 `65100 65001` | `[ ]` |
| **TC-02** | 防 Transit AS 与往返路径 | `ISP-B` 查 `10.2.10.0`；`HQ-PC` ↔ `BR2-PC` 双向 `tracert` | `ISP-B` 不存在经 `HQ-GW2` 的过境路由；往返均主走 `ISP-A` | `[ ]` |
| **TC-03** | 双出口断链倒换 | `HQ-PC` 长 ping `10.3.10.10`，`shutdown HQ-GW1 GE0/0/2` | 业务自动切换至 `HQ-GW2 -> ISP-B`，记录收敛丢包数 | `[ ]` |
| **TC-04** | 防环与次优路径对比 | 对比调整 `preference 20 200 200` 前后路由表；短时验证 Tag 过滤作用 | 消除 `150 vs 255` 次优绕行，无双向重分发路由回灌 | `[ ]` |

👉 **[查看完整验证清单与实测记录模板 → VERIFICATION.md](./VERIFICATION.md)**

---

## 4. 详细工程规划表（LLD，按需展开）

<details>
<summary>展开查看：AS 号与 LoopBack 规划表</summary>

| 设备名称 | 机型 | 所属 AS | LoopBack0 (Router-ID) | LoopBack1 (业务模拟) | 角色定位 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HQ-CORE` | `ensp-lsw` | — (纯 OSPF) | `10.1.254.1/32` | `10.1.20.1/24`（需配 `ospf network-type p2p`） | 总部核心交换机（严格 10 口约束） |
| `HQ-GW1` | `ensp-ar` | `AS 65001` | `10.1.254.11/32` | — | 总部主出口边界路由器 |
| `HQ-GW2` | `ensp-ar` | `AS 65001` | `10.1.254.12/32` | — | 总部备出口边界路由器 |
| `ISP-A` | `ensp-ar` | `AS 65100` | `200.1.254.1/32` | `10.2.10.1/24`（BGP `network` 模拟分支 1） | 主运营商节点 |
| `ISP-B` | `ensp-ar` | `AS 65200` | `200.2.254.2/32` | — | 备运营商节点（直连分支 2 实机终端 `BR2-PC`） |

</details>

<details>
<summary>展开查看：物理端口互联矩阵（严格遵守 ensp-lsw 10 口规范）</summary>

| 本端设备 | 本端接口 | 对端设备 | 对端接口 | 链路类型与承载说明 |
| :--- | :--- | :--- | :--- | :--- |
| `HQ-CORE` | `GE1/0/1` | `HQ-PC` | `GE1/0/0` | Access VLAN `10`（总部办公网段 `10.1.10.0/24`） |
| `HQ-CORE` | `GE1/0/9` | `HQ-GW1` | `GE0/0/0` | Access VLAN `801` ↔ 三层口（OSPF Area 0） |
| `HQ-CORE` | `GE1/0/10` | `HQ-GW2` | `GE0/0/0` | Access VLAN `802` ↔ 三层口（OSPF Area 0） |
| `HQ-GW1` | `GE0/0/1` | `HQ-GW2` | `GE0/0/1` | OSPF Area 0 + IBGP 横联（`next-hop-local`） |
| `HQ-GW1` | `GE0/0/2` | `ISP-A` | `GE0/0/0` | EBGP（`AS 65001 <-> AS 65100`） |
| `HQ-GW2` | `GE0/0/2` | `ISP-B` | `GE0/0/0` | EBGP（`AS 65001 <-> AS 65200`） |
| `ISP-A` | `GE0/0/1` | `ISP-B` | `GE0/0/1` | 运营商间 EBGP（`AS 65100 <-> AS 65200`） |
| `ISP-B` | `GE0/0/2` | `BR2-PC` | `GE1/0/0` | 分支 2 业务网关（`10.3.10.254/24` ↔ `.10/24`） |

</details>

<details>
<summary>展开查看：业务网段与互联链路规划表</summary>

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

</details>

---

## 5. 本地沙箱说明

> **归档约定**：本仓库不上传分散的 `.cfg` 配置文件。实操完成后导出的完整 eNSP Pro 沙箱压缩包（`*.zip`）将保留在本地 `lab02-multi-branch-wan-bgp/` 目录并由 `.gitignore` 忽略；在线仓库仅更新实际验证结果 [VERIFICATION.md](./VERIFICATION.md) 与实机画布截图。
