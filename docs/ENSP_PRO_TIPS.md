# eNSP Pro 实操技巧、接口映射与归档规范

本文档整理了基于 **~20 GB VM RAM（实测上限 `19.59 GB`） / 10 vCPU / NAT 网络** 实验环境的 eNSP Pro 设备选型、防 49% 启动卡死开机顺序、接口核对与实验材料归档规范。

---

## 1. 支持设备清单与角色映射建议

本仓库实验设计基于以下 eNSP Pro 镜像环境：
`ensp-ce`、`ensp-lsw`、`ensp-ne`、`ensp-ar`、`ensp-ap`、`ensp-ac`、`ensp-usg`、`ensp-antiddos`、`ensp-ips`、`pc-client`、`pc-server`、`sta`、`pc-dual`、`ensp-cloud`

主力三套实验的推荐映射关系如下：

| 逻辑角色 | 推荐镜像 | 选型原因 |
| :--- | :--- | :--- |
| 园区接入/核心交换机 | `ensp-lsw` | 启动快、内存占用低，完整支持 Eth-Trunk、MSTP、VRRP、OSPF、BFD、DHCP |
| 企业网关/广域路由器/ISP | `ensp-ar` | 完整支持 BGP、OSPF、Route-Policy、NAT、静态路由策略（**实测单台约占 `2~3 GB` 内存**，20 GB 虚拟机下建议单拓扑 `≤ 4` 台） |
| 园区边界安全网关 | `ensp-usg` | 真实防火墙安全域（Trust/DMZ/Untrust）、安全策略与 NAT Server 语义 |
| 终端 / 服务器 | `pc-client` / `pc-server` | 轻量主机，支持静态 IP、DHCP 获取及 HTTP/FTP/Ping 测试 |
| 宿主机自动化桥接 | `ensp-cloud` | 绑定虚拟机网卡后，可支持本机 Python 脚本直接 SSH 登录实验设备 |

> **提示**：`ensp-ce` / `ensp-ne` 内存占用更高，且 `ensp-ar` 单台实测也需约 `2~3 GB` 内存。在 `~20 GB` 虚拟机内存约束下，主力拓扑建议控制 **`ensp-ar ≤ 4` 台**（无 `ensp-usg` 时）或 `1 台 ensp-usg + 1 台 ensp-ar`。

---

## 2. 20 GB 虚拟机下的稳定开机顺序与防 49% 卡死排查

切忌在拓扑连线完成后“一键全选启动”，否则瞬时内存申请峰值与磁盘 I/O 容易触发平台准入挂起。推荐**按重量级由重到轻分批启动**：

1. **第一批（最耗连续内存）**：先启动 `ensp-usg`（如有），或逐台/两台分批启动 `ensp-ar`，等节点图标变绿且 WebUI 右上角内存回稳后再启动下一批。
2. **第二批（交换机节点）**：分批启动核心与接入 `ensp-lsw`（Lab 03 建议先启 `GW-EXIT` 再启 4 台 `ensp-lsw`）。
3. **第三批（终端与云桥）**：最后启动 `pc-client`/`pc-server` 与 `ensp-cloud`。
4. **进度卡在 49% 快速排查清单（实机经验）**：
   - 先按 **F5 刷新页面**，排除反向代理 WebSocket 断连导致的进度条前端假死；
   - 观察 WebUI 右上角 **Memory 占用**：若达到 **85%~90%（标红）**，后台会触发准入保护拒绝新 AR 加载；此时先停止 1~2 台未调试的 PC 或精简冗余 AR（保持 `ensp-ar ≤ 4`），待内存降至 `80%` 以下再单独启动；
   - 若确需同时跑 6+ 台 AR，建议在宿主机腾出后台进程后将虚拟机内存扩至 `22~24 GB`（宿主机至少预留 `8 GB`）。
5. **及时提交与保存配置**：`ensp-lsw`（VRPv8 提示符带 `~`）配置需先执行 `commit`，所有设备最后在用户视图执行 `save`（输入 `y`），防止虚拟机挂起或重启后配置丢失。

---

## 3. 接口编号核对与平台差异备忘

eNSP Pro 不同镜像版本的默认板卡槽位与旧版 eNSP 存在差异，动手连线和配置前先在每台设备上执行 `display interface brief` 核对接口编号：

- **实际实机口号与 10 口硬性约束（以 Lab 01 实机沙箱为准）**：
  - **`ensp-lsw` 仅有 10 个业务口**：编号固定为 `GE1/0/1 ~ GE1/0/10`（非旧版 eNSP 24 口 `GE0/0/1~24`），所有实验拓扑与自动化脚本均强制遵守单台交换机用口 ≤ 10；
  - `ensp-usg` 业务口从 `GE0/0/0 ~ GE0/0/9` 开始，`MEth0/0/0` 为带外管理口；
  - `ensp-ar` 业务口从 `GE0/0/0 ~ GE0/0/9` 开始。
- **MSTP 域激活命令差异**：新版 `ensp-lsw` 在 `stp region-configuration` 视图下使用 `commit` 生效域配置（不再使用旧版 `active region-configuration`）。
- **聚合口成员添加差异**：`ensp-lsw` 的 `Eth-Trunk` 视图下 `trunkport` 不支持 `to` 连续范围写法，需逐个接口添加（或在物理接口下执行 `eth-trunk 1`）。

---

## 4. `ensp-cloud` 桥接宿主机运行 Python 脚本（Lab 03 适用）

为了让 `scripts/backup_and_baseline.py` 能从宿主机直接 SSH 连接 eNSP Pro 内的虚拟设备：

1. 在拓扑中拖入 `ensp-cloud`，绑定到与宿主机/VM 互通的虚拟网卡（如 NAT 网段 `192.168.194.x` 或 Host-Only 网卡）。
2. 将 `ensp-cloud` 连线至管理交换机（在 Lab 03 中固定接入 `ACC-SW1 GE1/0/2`，同时用 `ACC-SW1 GE1/0/6` 直连 `GW-EXIT GE0/0/3` 组成纯二层 `VLAN 99` 独立带外管理网，宿主机免配静态路由且割接与回退全程无需拔插连线）。
3. 为各虚拟设备配置与 `ensp-cloud` 同网段的管理 IP（或通过管理网关路由可达），并在设备上开启 `stelnet server enable` 与 SSH 用户认证。
4. 复制 `scripts/inventory.example.yaml` 为 `scripts/inventory.yaml`（已被 `.gitignore` 忽略，不会泄露凭据），填入管理 IP 后运行脚本。

---

## 5. 实验材料归档规范

每完成一个实验的实机验证，按以下扁平规范整理归档至对应实验目录：

1. **拓扑与本地沙箱包**：以最终实机连线为基准更新 `assets/` 下的 `.svg` 矢量拓扑图与实机画布截图；导出的完整沙箱压缩包（`*.zip`，内含全部设备原始配置）直接保存在**对应实验根目录**（已被 `.gitignore` 忽略，仅本地查阅，不推送到 GitHub，也无需手工提取零散 `.cfg` 脱敏）。
2. **精简速览主文档（`README.md`）**：主干聚焦“拓扑架构 + 核心工程设计取舍 + 核心实测结论”，冗长的端口矩阵、VLAN/IP 等 LLD 明细收纳进 `<details>` 折叠块。
3. **实机验证报告（`VERIFICATION.md`）**：按“高光倒换/隔离测试前置 + 基线巡检在后”组织，原始 `display` 与长 Ping 输出放进 `<details>` 折叠块并做关键行节选。
