# Lab 03：企业现网平滑割接与改造实战

> **实验定位**：集成交付与企业运维标准流程——现网不停业务平滑割接演练（HCIP-Datacom 实战级 · 20 GB 内存优化版）  
> **设备规模**：并发最多 **5 台网络设备**（`ensp-lsw` ×4、`ensp-ar` ×1；老核心退网后仅剩 4 台）+ **1 台业务主机**（`PC-BIZ`）+ `ensp-cloud`（共 7 节点，20 GB 虚拟机内存约 `50%~55%`）  
> **核心技术**：`现网割接 SOP` · `旁路预搭` · `MSTP/VRRP 网关平滑接管` · `静态路由优先级切 OSPF` · `独立二层带外管理 + Python 自动 Diff` · `5 分钟快速回退` · `可选 BFD`

---

## 1. 改造背景与工程痛点

在企业真实运维与系统集成交付中，绝大多数改造项目都是在**业务持续运行的前提下替换单点老旧设备**。本实验聚焦 HCIP 核心网管与高可用技能，同时针对 `~20 GB` eNSP Pro 虚拟机做极简算力优化（仅保留 1 台 `ensp-ar`、对端业务服务器由 `GW-EXIT LoopBack1` 模拟），模拟如下园区网核心层改造割接场景：

- **老网痛点（Pre-Cutover）**：
  - 仅 1 台老核心交换机 `OLD-CORE` 承担全部终端网关（`10.20.10.254/24`）与静态路由转发，存在严重单点故障（SPOF）；
  - 接入交换机 `ACC-SW1` 单上行接老核心，`OLD-CORE` 单线接出口路由器 `GW-EXIT`（通过 `LoopBack1` `172.20.100.10/24` 模拟对端业务服务器）；
  - **独立二层带外管理面（VLAN 99）**：`ensp-cloud` 固定连接在 `ACC-SW1 GE1/0/2`，同时 `GW-EXIT GE0/0/3` 直连 `ACC-SW1 GE1/0/6`（Access VLAN 99，不入 OSPF），使宿主机 Python 脚本免配额外静态路由即可全周期 SSH 纳管全部 5 台设备，割接与回退全程不断线。
- **新网目标（Post-Cutover）**：
  - 平滑演进为 **`NEW-CORE1` + `NEW-CORE2` 双核心（`Eth-Trunk` + `MSTP` + `VRRP + Track` + `OSPF Area 0`，可选配 `BFD`）** 高可用架构；
  - 出口路由器 `GW-EXIT` 保持不变，通过双物理链路与两台新核心建立 OSPF ECMP 等价双活路由；
  - 在割接窗口内保持客户端 `PC-BIZ` 与模拟业务服务器 `172.20.100.10` 连续互通（目标中断窗口 < 10 秒），通过 Python 脚本自动化核验割接前后状态一致性，完成后安全下电 `OLD-CORE`。

---

## 2. 割接前后架构对比图

### 2.1 改造前（Pre-Cutover：单核心静态路由老网）

![Lab 03 改造前现网拓扑](./topology/cutover-before.svg)

### 2.2 改造后（Post-Cutover：双核心 VRRP + OSPF 高可用新网）

![Lab 03 改造后高可用新网拓扑](./topology/cutover-after.svg)

> **20 GB 内存资源与开机顺序说明**：在 Phase 1 旁路预搭阶段，全画布仅 **7 个节点**（4 台 `ensp-lsw` + 1 台 `ensp-ar` + 1 台 `pc-client` + 1 个 `ensp-cloud`），并发内存约 **`50%~55%`**；推荐开机顺序：**先启 `GW-EXIT`（`ensp-ar`）待变绿 → 再启动 `OLD-CORE`/`NEW-CORE1`/`NEW-CORE2`/`ACC-SW1` → 最后启动 `PC-BIZ`**。Phase 3 确认业务稳定后立即关闭 `OLD-CORE`，稳态仅运行 4 台网络设备。

---

## 3. 物理端口、IP 与过渡迁移规划

### 3.1 物理端口互联矩阵（严格遵守 `ensp-lsw` 10 口规范 `GE1/0/1~10`）

> **平台约束**：eNSP Pro 中 `ensp-lsw` 仅有 **10 个业务口（`GE1/0/1 ~ GE1/0/10`）**。本拓扑中 `ACC-SW1` 占用 6 口（`GE1/0/1~6`），其余核心交换机仅占用 2~4 口，留足余量。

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

### 3.2 IP、路由与过渡迁移规划表

| 网段 / 角色 | 老网现网配置 | 割接过渡期策略（旁路预搭） | 割接后最终状态 |
| :--- | :--- | :--- | :--- |
| 业务网段 `VLAN 10` | `10.20.10.0/24`<br/>网关 `OLD-CORE`: `.254` | `NEW-CORE1` 配 `.251`、`NEW-CORE2` 配 `.252`，VRRP VRID 10 VIP `.254`（Pri `101`/`100`，Track `GE1/0/10` `-2`），但 **保持 `Vlanif10 shutdown` 避免 IP 冲突** | `OLD-CORE` `shutdown Vlanif10`；`NEW-CORE1/2` `undo shutdown Vlanif10` 接管 `.254` 网关 |
| 新核心横联 `VLAN 800` | 无 | 提前配置 `10.20.255.8/30`（`.9` / `.10`）并调通 OSPF Area 0（可选 BFD） | 正式承载东西向及备路流量 |
| 老核心 ↔ 出口 (`VLAN 801`) | `10.20.255.0/30`<br/>`OLD-CORE`: `.1` / `GW-EXIT`: `.2` | `OLD-CORE` 静态默认指向 `.2`；`GW-EXIT` 配 **`ip route-static 10.20.10.0 24 10.20.255.1 preference 5`**（优先级 5 < OSPF 10，确保回程稳走老网） | 撤销 `preference 5` 静态路由，老链路随 `OLD-CORE` 退网下线 |
| 新核心 ↔ 出口 (`VLAN 811/812`) | 无 | `10.20.255.16/30`（`.17`/`.18`）与 `10.20.255.20/30`（`.21`/`.22`）预搭完成，与 `GW-EXIT` OSPF 邻居达到 `Full` | 撤销静态路由后，`GW-EXIT` 自动优选 OSPF ECMP 经双新核转发 |
| 模拟对端业务 (`LoopBack1`) | `172.20.100.10/24`（`GW-EXIT`） | 老网通过 `OLD-CORE` 静态路由可达；`GW-EXIT LoopBack1` 配 `ospf network-type p2p` 宣告进 OSPF Area 0 | 保持在 `GW-EXIT`，切流后经新核心 OSPF 双链可达 |
| 独立带外管理 (`VLAN 99`) | `192.168.194.x/24`（按 `ensp-cloud` 桥接网段规划） | `ACC-SW1 GE1/0/2` 接 `ensp-cloud`、`GE1/0/6` 接 `GW-EXIT GE0/0/3`；5 台设备同处纯二层管理域，免配宿主机路由全程 SSH 可达 | 持续纳管 `ACC-SW1`、`NEW-CORE1/2` 与 `GW-EXIT` |

---

## 4. 五阶段标准割接作业程序（Live Cutover SOP）

### Phase 0：割接前基线固化（Pre-Cutover Baseline）
1. 在 `PC-BIZ` 开启连续长 Ping 监控模拟业务地址：`ping 172.20.100.10 -t`。
2. 使用 [scripts/backup_and_baseline.py](../scripts/backup_and_baseline.py) 通过 `ensp-cloud` 采集全网 5 台设备基线快照：
   ```powershell
   python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase pre-cutover
   ```
3. 记录关键指标：当前网关 ARP 表、老核心与 `GW-EXIT` 路由表、端到端平均时延。

### Phase 1：旁路新架构预搭（Side-by-Side Pre-Staging，业务零影响）
1. 启动 `NEW-CORE1/2`，完成 `Eth-Trunk 1`、`MSTP`、`OSPF Area 0`（可选 `BFD`）及管理 SSH 配置；配置好 `Vlanif10` IP 与 VRRP 参数后**保持 `Vlanif10` 为 `shutdown`**，杜绝提前抢占 `.254`。
2. 完成 `ACC-SW1` (`GE1/0/4-5`) 与 `NEW-CORE1/2` (`GE1/0/1`) 的物理连线，在 `ACC-SW1` 侧保持 `GE1/0/4-5` 为 `shutdown`，确保老网二层拓扑零抖动。
3. 在 `GW-EXIT` 配置 `GE0/0/1`、`GE0/0/2` 与 `LoopBack1`（`ospf network-type p2p`）并加入 OSPF Area 0，确认与 `NEW-CORE1/2` 邻居均达 `Full`；同时确认 `ip route-static 10.20.10.0 24 10.20.255.1 preference 5` 已生效，保证回程流量仍 100% 走 `OLD-CORE`。

### Phase 2：可控流量迁移（Controlled Cutover Window）
按“**先接通二层上行 → 再切换三层网关 → 最后切换回程路由**”的顺序执行：
1. **放通二层上行**：在 `ACC-SW1` 对 `GE1/0/4`、`GE1/0/5` 执行 `undo shutdown`，执行 `display stp brief` 确认 `MSTP` 收敛无环；
2. **平滑切换网关**：在 `OLD-CORE` 上执行 `interface Vlanif10` → `shutdown`（释放 `.254`），立即在 `NEW-CORE1/2` 上执行 `interface Vlanif10` → `undo shutdown`，激活 VRRP VIP `10.20.10.254` 接管终端网关；
3. **切换出口回程**：在 `GW-EXIT` 执行 `undo ip route-static 10.20.10.0 24 10.20.255.1 preference 5`，使回程流量无缝落入 OSPF ECMP 经 `NEW-CORE1/2` 转发，观察 `PC-BIZ` 长 Ping 丢包数（目标：仅丢 1~4 个包后自动恢复）。

### Phase 3：割接后自动化核验与老核心退网（Post-Cutover Verification）
1. 运行脚本采集割接后状态并生成 Diff 报告：
   ```powershell
   python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase post-cutover
   python scripts/diff_baseline.py --before scripts/output/pre-cutover --after scripts/output/post-cutover --report lab03-live-network-cutover/verification/cutover_diff_report.md
   ```
2. 审阅 `cutover_diff_report.md`，核对 `10.20.10.0/24` 与 `172.20.100.0/24` 双向可达、VRRP/OSPF 状态全绿，并测试 `shutdown NEW-CORE1 GE1/0/10` 验证 VRRP Track 自动让主与业务逃生。
3. 将 `ACC-SW1` 连往老核心的 `GE1/0/3` 执行 `shutdown` 观察 1 分钟无异常后，关闭 `OLD-CORE` 电源完成退网，并将配置归档至 `configs/pre-cutover/` 与 `configs/post-cutover/`。

### Phase 4：回退红线与 5 分钟应急回退演练（Rollback Plan）
**回退触发红线（任一触发即果断回退，不恋战排障）**：
- 业务中断持续超过 **3 分钟** 仍未恢复；
- 关键业务路由缺失或出现二层环路 / 设备异常高负载且 3 分钟内无法定位；
- 业务访问丢包率 > 5%。

**回退操作步骤（目标 < 5 分钟恢复）**：
1. 在 `NEW-CORE1/2` 上执行 `interface Vlanif10` → `shutdown`（释放 `.254`）；
2. 在 `OLD-CORE` 上执行 `interface Vlanif10` → `undo shutdown`；
3. 在 `GW-EXIT` 上恢复高优先级静态路由 `ip route-static 10.20.10.0 24 10.20.255.1 preference 5`；
4. 在 `ACC-SW1` 上 `shutdown GE1/0/4` 与 `GE1/0/5`，恢复老网唯一转发路径并确认 `PC-BIZ` 长 Ping 恢复 0 丢包。

---

## 5. 本实验配套交付物

- 可打印/勾选实施单：[割接实施与回退检查单](./docs/CUTOVER_CHECKLIST.md)
- 自动化配套工具：[scripts/README.md](../scripts/README.md)
