# Lab 02 实机验证清单与 BGP 选路实测记录

> **实验状态**：`蓝图完成 / 待实操落地`  
> **验证基准**：本文档对齐 [Lab 02 架构设计](./README.md)（`4 AR + 1 LSW + 2 PC` 轻量拓扑），完成 eNSP Pro 实机调试后，在此回填实测丢包数、收敛耗时与关键 `display` / `tracert` CLI 节选。

---

## 1. 核心选路、防环与倒换实测（TC-01 ~ TC-04）

| 用例编号 | 测试场景与操作方法 | 监控命令 | 预期表现 | 实测结果（丢包数 / 状态） | 核验状态 |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **TC-01** | **BGP 选路属性生效**：查看双出口 `Local_Preference` 与 `ISP-B` 回程 `AS_Path` | `HQ-GW1/2`: `display bgp routing-table`<br/>`ISP-B`: `display bgp routing-table 10.1.10.0` | `10.2.10.0/24` 与 `10.3.10.0/24` 均优选 `LocPrf 200` 指向 `ISP-A`；`ISP-B` 优选经 `ISP-A`（`65100 65001`）优于直连（`65001 65001 65001`） | `[待实机实测填入]` | `[ ]` |
| **TC-02** | **防 Transit AS 与端到端往返路径**：核验 `ISP-B` 路由表与分支/总部双向追踪 | `ISP-B`: `display bgp routing-table 10.2.10.0`<br/>`HQ-PC` ↔ `BR2-PC`: `tracert` | `ISP-B` 仅学到直连 `ISP-A` 路径（无经 `HQ-GW2` 过境路由）；往返均主走 `ISP-A` | `[待实机实测填入]` | `[ ]` |
| **TC-03** | **双出口断链倒换**：`HQ-PC` 持续 `ping 10.3.10.10 -t`，在 `HQ-GW1` 上 `shutdown GE0/0/2` | `HQ-PC`: `ping 10.3.10.10 -t`<br/>`HQ-GW2`: `display ip routing-table 10.3.10.0` | BGP 路由自动切换至 `HQ-GW2 -> ISP-B`，记录断链倒换及恢复丢包窗口 | `[待实机实测填入]` | `[ ]` |
| **TC-04** | **防环与次优路径对比**：对比 `preference 20 200 200` 前后选路，验证 `Tag 65100` 过滤 | `HQ-GW2`: `display ip routing-table 10.2.10.0`<br/>`HQ-GW1/2`: `display ospf routing` | 消除 `OSPF ASE (150) < EBGP (255)` 引起的次优绕行；双点双向引入无路由回灌 | `[待实机实测填入]` | `[ ]` |

### 1.1 TC-01：BGP 出/入向选路属性生效

- **验证要点**：出向通过 `Local_Preference 200` 引导 `HQ-GW1/2` 统一走 `ISP-A`；入向通过 `HQ-GW2` 向 `ISP-B` 追加 `65001 65001` 使回程优先走 `ISP-A`。

<details>
<summary>展开查看关键 CLI 节选（HQ-GW1/2 & ISP-B: display bgp routing-table，待实测回填）</summary>

```text
# [待实机填入]
# 1) HQ-GW1 / HQ-GW2: display bgp routing-table（重点截取 10.2.10.0/24 与 10.3.10.0/24 的 LocPrf 200 优选标记）
# 2) ISP-B: display bgp routing-table 10.1.10.0（重点截取经 ISP-A 的 AS_Path 65100 65001 与经 HQ-GW2 的 65001 65001 65001）
```

</details>

### 1.2 TC-02：防 Transit AS 与端到端往返路径

- **验证要点**：`ISP-B` 上 `10.2.10.0/24` 不出现下一跳指向 `HQ-GW2` 的路由；`HQ-PC` 与 `BR2-PC` 双向 `tracert` 均经过 `ISP-A`。

<details>
<summary>展开查看关键 CLI 节选（ISP-B 路由表与 HQ-PC / BR2-PC 双向 tracert，待实测回填）</summary>

```text
# [待实机填入]
# 1) ISP-B: display bgp routing-table 10.2.10.0
# 2) HQ-PC: tracert 10.3.10.10
# 3) BR2-PC: tracert 10.1.10.10
```

</details>

### 1.3 TC-03：双出口断链倒换

- **验证要点**：断开 `HQ-GW1` 上行口 `GE0/0/2` 后，观测 `HQ-PC` 长 Ping 丢包跳号区间，并验证恢复 `GE0/0/2` 后流量自动回切至 `ISP-A`。

<details>
<summary>展开查看关键 CLI 节选（HQ-PC 长 Ping 跳号区间与 HQ-GW2 路由切换，待实测回填）</summary>

```text
# [待实机填入]
# 1) HQ-PC: ping 10.3.10.10 -t（保留断链前后与恢复回切前后关键 seq 跳号）
# 2) HQ-GW2: display ip routing-table 10.3.10.0
```

</details>

### 1.4 TC-04：防环与次优路径对比

- **验证要点**：确认配置 `preference 20 200 200` 后 `HQ-GW2` 优选直连 EBGP 而非 `OSPF ASE (150)`；确认 `Route-Policy + Tag 65100 + IP-Prefix` 阻断双点双向回灌。

<details>
<summary>展开查看关键 CLI 节选（preference 调整前后对比与 OSPF Tag 核验，待实测回填）</summary>

```text
# [待实机填入]
# 1) HQ-GW2: 调整 preference 前后 display ip routing-table 10.2.10.0 对比
# 2) HQ-GW1/2: display ip routing-table 10.2.10.0 verbose（确认 Tag 65100 标记与无回灌）
```

</details>

---

## 2. 基线状态巡检清单（Pre-Test Baseline）

| 验证模块 | 执行设备 | 验证命令 | 期望输出状态 | 实机核对 |
| :--- | :--- | :--- | :--- | :---: |
| 总部 OSPF 与 `/24` 宣告 | `HQ-CORE`, `HQ-GW1`, `HQ-GW2` | `display ospf peer brief`<br/>`display ip routing-table 10.1.20.0` | 三方在 Area 0 建立 `Full` 邻接；`LoopBack1` 因 `ospf network-type p2p` 精确宣告为 `10.1.20.0/24` | `[ ]` |
| IBGP / EBGP 邻居 | `HQ-GW1`, `HQ-GW2`, `ISP-A`, `ISP-B` | `display bgp peer` | `HQ-GW1↔HQ-GW2`（LoopBack0 IBGP）及三对 EBGP 邻居均处于 `Established` | `[ ]` |
| `next-hop-local` 与优先级 | `HQ-GW1`, `HQ-GW2` | `display bgp routing-table`<br/>`display ip routing-table 10.2.10.0` | IBGP 学到对端分支路由下一跳可达；EBGP 优先级 `20` 优于 `OSPF ASE 150` | `[ ]` |
| 双向引入 Tag 与前缀过滤 | `HQ-GW1`, `HQ-GW2` | `display ospf routing`<br/>`display bgp routing-table` | 外部引入分支路由携带 `Tag 65100`；无 `10.1.0.0/16` 回灌进 OSPF 或外部前缀转播 | `[ ]` |
| 端到端业务互通基线 | `HQ-PC`, `BR2-PC` | `ping 10.1.20.1` / `10.2.10.1` / `10.3.10.10` | 总部办公网段与总部服务器、分支 1（模拟）、分支 2（实机）全网互通 | `[ ]` |

---

## 3. 选做扩展验证位（可选）

- **按前缀差异化负载均衡（Per-Prefix LP）**：`10.2.10.0/24` 走 `ISP-A`、`10.3.10.0/24` 走 `ISP-B` 实测结果：`[未测 / 可选]`
- **同运营商双链路 `MED` 选路**：配置 `apply cost` 控制对端入向流量实测结果：`[未测 / 可选]`
