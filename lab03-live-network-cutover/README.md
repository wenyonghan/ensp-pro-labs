# Lab 03：企业现网平滑割接与改造实战

> **实验定位**：集成交付与企业运维标准流程——现网不停业务平滑割接演练（HCIP-Datacom 实战级 · 20 GB 内存优化版）  
> **设备规模**：并发最多 **5 台网络设备**（`ensp-lsw` ×4、`ensp-ar` ×1；老核心退网后仅剩 4 台）+ **1 台业务主机**（`PC-BIZ`）+ `ensp-cloud`（共 7 节点，20 GB 虚拟机内存约 `50%~55%`）  
> **核心技术**：`现网割接 SOP` · `旁路预搭` · `MSTP/VRRP 网关平滑接管` · `静态路由优先级切 OSPF` · `独立二层带外管理 + Python 自动 Diff` · `5 分钟快速回退` · `可选 BFD`

---

## 1. 改造前后架构对比

### 1.1 改造前（Pre-Cutover：单核心静态路由老网）

![Lab 03 改造前现网拓扑](./assets/cutover-before.svg)

### 1.2 改造后（Post-Cutover：双核心 VRRP + OSPF 高可用新网）

![Lab 03 改造后高可用新网拓扑](./assets/cutover-after.svg)

> **20 GB 内存资源与开机顺序**：Phase 1 旁路预搭全画布仅 7 节点，并发内存约 `50%~55%`；推荐**先启 `GW-EXIT`（`ensp-ar`）待变绿 → 再启 4 台 `ensp-lsw` → 最后启动 `PC-BIZ`**。Phase 3 确认业务稳定后立即关闭 `OLD-CORE`，稳态仅运行 4 台网络设备。

---

## 2. 核心工程思路与五阶段割接 SOP

针对单核心静态路由老网存在单点故障（SPOF）的痛点，设计“旁路预搭 + 优先级锁路 + 秒级切流 + 自动 Diff 核验 + 独立二层带外管理”的零盲区割接方案：

- **独立二层带外管理面（VLAN 99）**：`ensp-cloud` 固定连 `ACC-SW1 GE1/0/2`，同时 `GW-EXIT GE0/0/3` 直连 `ACC-SW1 GE1/0/6`（Access VLAN 99，不入 OSPF），宿主机 Python 脚本免配静态路由即可全周期 SSH 纳管全部 5 台设备，割接与回退全程不断线。
- **业务防冲突与回程锁死**：旁路预搭期保持 `NEW-CORE1/2 Vlanif10` 与 `ACC-SW1 GE1/0/4-5` 为 `shutdown`；`GW-EXIT` 配置 `preference 5` 静态路由（优于 OSPF 默认 `10`），确保切流前 100% 流量稳走老网。

### 五阶段标准作业程序

1. **Phase 0：割接前基线固化（Pre-Cutover）**
   - `PC-BIZ` 开启连续长 Ping：`ping 172.20.100.10 -t`（对端服务器由 `GW-EXIT LoopBack1` 模拟，必配 `ospf network-type p2p`）。
   - 采集全网 5 台设备割接前基线：
     ```powershell
     python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase pre-cutover
     ```
2. **Phase 1：旁路新架构预搭（零业务影响）**
   - 配置 `NEW-CORE1/2`（`Eth-Trunk 1`、`MSTP`、`OSPF Area 0`、可选 `BFD`）与 `GW-EXIT`（`GE0/0/1-2` + `LoopBack1` 入 OSPF），确认三者 OSPF 达 `Full`。
   - 保持 `NEW-CORE1/2 Vlanif10` 与 `ACC-SW1 GE1/0/4-5` 为 `shutdown`，确认 `GW-EXIT` `preference 5` 静态路由生效。
3. **Phase 2：可控流量迁移（Controlled Cutover Window）**
   - **放通二层上行**：`ACC-SW1` `undo shutdown GE1/0/4`、`GE1/0/5`，确认 `MSTP` 收敛无环；
   - **平滑接管网关**：`OLD-CORE` `shutdown Vlanif10` → 立即在 `NEW-CORE1/2` `undo shutdown Vlanif10`，由 VRRP VIP `.254` 接管网关；
   - **切换出口回程**：`GW-EXIT` 执行 `undo ip route-static 10.20.10.0 24 10.20.255.1 preference 5`，回程无缝落入 OSPF ECMP（目标中断窗口 `< 10` 秒）。
4. **Phase 3：自动化基线 Diff 与老核心退网**
   - 运行脚本采集割接后快照并生成对比报告：
     ```powershell
     python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase post-cutover
     python scripts/diff_baseline.py --before scripts/output/pre-cutover --after scripts/output/post-cutover --report lab03-live-network-cutover/cutover_diff_report.md
     ```
   - 核验新核心上行断链 Track 让主无异常后，在 `ACC-SW1` `shutdown GE1/0/3` 观察 1 分钟无异常，关闭 `OLD-CORE` 电源完成退网。
5. **Phase 4：回退红线与 5 分钟应急回退演练**
   - **触发红线**（任一触发即果断回退）：业务中断 `> 3 分钟`、关键路由缺失/环路、丢包率 `> 5%`。
   - **回退顺序**（目标 `< 5 分钟` 恢复）：`NEW-CORE1/2` `shutdown Vlanif10` → `OLD-CORE` `undo shutdown Vlanif10` → `GW-EXIT` 恢复 `preference 5` 静态路由 → `ACC-SW1` `shutdown GE1/0/4-5`。

---

## 3. 割接检查单、自动化工具与本地沙箱说明

- **可勾选实施单与验证记录**：[割接实施检查单与验证报告 → VERIFICATION.md](./VERIFICATION.md)
- **自动化采集与基线 Diff 工具**：[scripts/README.md](../scripts/README.md)（支持 `--dry-run` 离线演示）
- **本地沙箱归档约定**：本仓库不上传分散 `.cfg` 文件；实操完成后导出的沙箱压缩包（`*.zip`）保存在本地 `lab03-live-network-cutover/` 目录并由 `.gitignore` 忽略，在线仓库仅保留实施记录与基线 Diff 关键结论。

---

## 4. 详细工程规划表（LLD，按需展开）

<details>
<summary>展开查看：物理端口互联矩阵（严格遵守 ensp-lsw 10 口规范）</summary>

| 本端设备 | 本端接口 | 对端设备 | 对端接口 | 链路类型与割接阶段状态 |
| :--- | :--- | :--- | :--- | :--- |
| `ACC-SW1` | `GE1/0/1` | `PC-BIZ` | `GE1/0/0` | Access VLAN `10`（`stp edged-port enable`） |
| `ACC-SW1` | `GE1/0/2` | `ensp-cloud` | — | Access VLAN `99`（宿主机 Python 桥接，**全程不拔线**） |
| `ACC-SW1` | `GE1/0/3` | `OLD-CORE` | `GE1/0/1` | Trunk 允许 VLAN `10, 99`（老网主用，Phase 3 下线） |
| `ACC-SW1` | `GE1/0/4` | `NEW-CORE1` | `GE1/0/1` | Trunk 允许 VLAN `10, 99`（Phase 1 预搭期 `shutdown`） |
| `ACC-SW1` | `GE1/0/5` | `NEW-CORE2` | `GE1/0/1` | Trunk 允许 VLAN `10, 99`（Phase 1 预搭期 `shutdown`） |
| `ACC-SW1` | `GE1/0/6` | `GW-EXIT` | `GE0/0/3` | Access VLAN `99`（`GW-EXIT` 独立带外管理口，**不入 OSPF、全程不断**） |
| `OLD-CORE` | `GE1/0/10` | `GW-EXIT` | `GE0/0/0` | Access VLAN `801` ↔ `GW-EXIT` 老网互联口 |
| `NEW-CORE1` | `GE1/0/8`, `GE1/0/9` | `NEW-CORE2` | `GE1/0/8`, `GE1/0/9` | `Eth-Trunk 1`（`mode lacp-static`），Trunk 允许 VLAN `10, 99, 800` |
| `NEW-CORE1` | `GE1/0/10` | `GW-EXIT` | `GE0/0/1` | Access VLAN `811` ↔ `GW-EXIT` OSPF 链路 1 |
| `NEW-CORE2` | `GE1/0/10` | `GW-EXIT` | `GE0/0/2` | Access VLAN `812` ↔ `GW-EXIT` OSPF 链路 2 |
| `GW-EXIT` | `LoopBack1` | — | — | 模拟对端业务服务器（`172.20.100.10/24`，**必配 `ospf network-type p2p`**） |

</details>

<details>
<summary>展开查看：IP、路由与过渡迁移规划表</summary>

| 网段 / 角色 | 老网现网配置 | 割接过渡期策略（旁路预搭） | 割接后最终状态 |
| :--- | :--- | :--- | :--- |
| 业务网段 `VLAN 10` | `10.20.10.0/24`<br/>网关 `OLD-CORE`: `.254` | `NEW-CORE1` 配 `.251`、`NEW-CORE2` 配 `.252`，VRRP VRID 10 VIP `.254`（Pri `101`/`100`，Track `GE1/0/10` `-2`），**保持 `Vlanif10 shutdown` 避免冲突** | `OLD-CORE` `shutdown Vlanif10`；`NEW-CORE1/2` `undo shutdown Vlanif10` 接管 `.254` 网关 |
| 新核心横联 `VLAN 800` | 无 | 提前配置 `10.20.255.8/30`（`.9` / `.10`）并调通 OSPF Area 0（可选 BFD） | 正式承载东西向及备路流量 |
| 老核心 ↔ 出口 (`VLAN 801`) | `10.20.255.0/30`<br/>`OLD-CORE`: `.1` / `GW-EXIT`: `.2` | `OLD-CORE` 静态默认指向 `.2`；`GW-EXIT` 配 **`ip route-static 10.20.10.0 24 10.20.255.1 preference 5`**（锁死老路径） | 撤销 `preference 5` 静态路由，老链路随 `OLD-CORE` 退网下线 |
| 新核心 ↔ 出口 (`VLAN 811/812`) | 无 | `10.20.255.16/30`（`.17`/`.18`）与 `10.20.255.20/30`（`.21`/`.22`）预搭完成，与 `GW-EXIT` OSPF 邻居达到 `Full` | 撤销静态路由后，`GW-EXIT` 自动优选 OSPF ECMP 经双新核转发 |
| 模拟对端业务 (`LoopBack1`) | `172.20.100.10/24`（`GW-EXIT`） | 老网通过 `OLD-CORE` 静态路由可达；`GW-EXIT LoopBack1` 配 `ospf network-type p2p` 宣告进 OSPF Area 0 | 保持在 `GW-EXIT`，切流后经新核心 OSPF 双链可达 |
| 独立带外管理 (`VLAN 99`) | `192.168.194.x/24`（按 `ensp-cloud` 桥接网段规划） | `ACC-SW1 GE1/0/2` 接 `ensp-cloud`、`GE1/0/6` 接 `GW-EXIT GE0/0/3`；5 台设备同处纯二层管理域，免配宿主机路由全程 SSH 可达 | 持续纳管 `ACC-SW1`、`NEW-CORE1/2` 与 `GW-EXIT` |

</details>
