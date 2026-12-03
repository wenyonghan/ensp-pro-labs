# Lab 01 实机搭建思路与关键设计笔记

本文记录在 **eNSP Pro** 中从零搭建 `campus-ha` 高可用园区网的核心工程思路与设计取舍，作为后续复现与同类园区网项目的参考脉络。

---

## 总体原则

- **自底向上分层推进**：按「环境与边界 Underlay → 核心双机聚合与三角路由 → 二层接入与 MSTP 防环 → 网关冗余与地址/路由收敛 → 边界策略/NAT 与 BFD 联动」五个阶段逐层落地。
- **以实机画布为准**：严格以 eNSP Pro 实际连线和 `display interface brief` 输出的端口编号为基准（如 `ensp-lsw` 为 `GE1/0/x`、`ensp-usg` 为 `GE0/0/x`），不盲目照搬初始草图口号。
- **每阶段先验后进**：每完成一个阶段先通过对应 `display` 命令核验邻接、状态与路径，确认无误再叠加下一层特性。

---

## 阶段一：环境基线与边界底层互联

1. **统一调试基线**
   - 所有网元在 `user-interface console 0` 调大 `idle-timeout`（避免长时间排障会话中断）。
   - eNSP Pro 新版 `ensp-lsw`（VRPv8）修改配置后需先 `commit`，再退回用户视图 `save` 保存至沙箱。
2. **核心与防火墙 Underlay 对接方式**
   - `FW-EDGE` 上下联接口保持**三层路由口**（`GE0/0/0` 入 `untrust`，`GE0/0/1`、`GE0/0/2` 入 `trust`，`GE0/0/3` 入 `dmz`），不切换二层模式。
   - 对端核心交换机侧划分点对点互联 VLAN（`CORE-SW1` 用 `VLAN 801`、`CORE-SW2` 用 `VLAN 802`），上行口 `GE1/0/10` 设为 Access 口（剥离 VLAN Tag 与防火墙三层口直连），三层地址落在 `Vlanif801` / `Vlanif802`。
3. **先打通防火墙与双核心 OSPF**
   - 配置 `LoopBack0` 作为各设备固定 `Router-ID`（`10.10.254.1~3`），在 Area 0 宣告 `/30` 互联段与 `LoopBack0`。
   - 防火墙默认阻止自身控制平面（`local` 域）与 `trust` 域交互，因此必须先配置 `local <-> trust` 的 OSPF 放行策略（`permit_ospf`），使防火墙与两台核心先建立 `Full` 邻接。

---

## 阶段二：核心双机聚合（Eth-Trunk）与三层三角闭环

1. **为什么核心间采用「二层 Trunk Eth-Trunk + Vlanif 800」而非纯三层聚合口**
   - 核心间横联既要跑 **OSPF/BFD 三层互通**（`VLAN 800`，`10.10.255.8/30`），又要同时透传 `VLAN 10 / 20 / 99 / 100` 的二层帧与 **VRRP 心跳 / MSTP 流量**（防止接入单链故障后业务跨核心转发受阻）。
   - 因此选择将 `Eth-Trunk 1` 保持为**二层 Trunk 聚合口**，成员口 `GE1/0/8`、`GE1/0/9` 先设置 `mode lacp-static` 再加入聚合组，放行业务/管理 VLAN 及 `VLAN 800`（不放行边界专用 `VLAN 801/802`）。
2. **完成三层三角 OSPF 闭环**
   - 两台核心将 `Vlanif800` 宣告进 OSPF Area 0，最终 `CORE-SW1`、`CORE-SW2`、`FW-EDGE` 三台三层设备各具备 2 个 `Full` 邻居，形成无单点的三层核心三角。

---

## 阶段三：二层接入、MSTP 多实例与端口防护

1. **接入侧端口规范与安全防护**
   - 按实机画布将 `ACC-SW1`（`GE1/0/3-4`）和 `ACC-SW2`（`GE1/0/1-2`）上行口配置为 Trunk 放行 `10 20 99 100`。
   - 连接终端/服务器的接口（`ACC-SW1 GE1/0/1-2`、`ACC-SW2 GE1/0/10`）设为 Access 并开启 `stp edged-port enable`，同时全交换机开启全局 `stp bpdu-protection`，既加速终端上线又防止私接交换机引发拓扑震荡。
2. **MSTP 多实例与根桥规划**
   - 所有交换机配置一致的 MSTP 域名 `campus` 与映射关系：
     - **Instance 1**：`VLAN 10, 99, 100`（主根桥 `CORE-SW1`，备根桥 `CORE-SW2`）
     - **Instance 2**：`VLAN 20`（主根桥 `CORE-SW2`，备根桥 `CORE-SW1`）
   - **设计意图**：将研发/管理/内网服务器流量与办公流量分摊到两条上行链路上实现二层负载分担，并与后续 VRRP Master 严格同框，避免“二层走左核、三层绕右核”的跨核心次优路径。
   - **平台差异备忘**：新版 `ensp-lsw`（VRPv8）在 `stp region-configuration` 视图下使用 `commit` 激活域配置（取代旧版 `active region-configuration`），主备根桥角色则在系统视图下配置。

---

## 阶段四：网关冗余（VRRP + Track）、分段 DHCP 与 OSPF 业务宣告

1. **VRRP 主备同框与上行链路联动**
   - 双核心配置 `Vlanif 10/20/99/100`（实地址 `.252` / `.253`，虚拟网关 VIP `.254`）：
     - `CORE-SW1` 担任 `VRID 10 / 99 / 100` 的 Master（优先级 `101` vs 默认 `100`）；
     - `CORE-SW2` 担任 `VRID 20` 的 Master（优先级 `101` vs 默认 `100`）。
   - 所有作为 Master 的 VRRP 组绑定上行口 `GE1/0/10` Track（`reduce 2`，降为 `99 < 100`），确保核心上行防火墙断链时立即主动退位，杜绝网关黑洞。
   - 接入交换机配置 `Vlanif99` 管理地址并将默认路由 `0.0.0.0/0` 指向管理网关 VIP `10.10.99.254`。
2. **Split-Scope 分段冗余 DHCP**
   - 两台核心同时为 `VLAN 10` 和 `VLAN 20` 提供全局地址池服务，采用**全 `/24` 网段 + 互补 `excluded-ip-address`** 拆分地址空间：
     - `CORE-SW1` 分配 `.1 ~ .120`（排除 `.121 ~ .253`）
     - `CORE-SW2` 分配 `.121 ~ .240`（排除 `.1 ~ .120` 与 `.241 ~ .253`）
   - **关键原因**：双核心间不共享 DHCP 租约库，且 VRRP Backup 同样会响应广播的 DHCP Discover；通过两台设备上互补排除地址段，既保证任意核心宕机时另一台可继续发地址，又彻底避免地址冲突，同时下发给终端的掩码依然是完整的 `/24`。
3. **OSPF 业务宣告与静默接口**
   - 双核心在 OSPF Area 0 中各自精确宣告本地 `Vlanif 10/20/99/100` 接口 IP，并对这些下行网关接口启用 `silent-interface`，禁止向下游接入层发送 Hello 报文。
   - 验证时确保 `FW-EDGE` 上每条内网业务网段均出现来自 `CORE-SW1` 和 `CORE-SW2` 的等价双路径（ECMP）。

---

## 阶段五：边界出口、安全域策略、NAT 发布与 OSPF+BFD 快速收敛

1. **边界默认路由与引入**
   - `FW-EDGE` 配置静态默认路由 `0.0.0.0 0.0.0.0 -> 202.100.1.1`（指向 `AR-ISP`），并在 OSPF 中启用 `default-route-advertise`，向内网双核心动态下发默认出口路由。
2. **防火墙最小权限策略与 NAT 解耦**
   - 按照安全域最小放行原则配置 4 条规则：`permit_ospf`（`local <-> trust`）、`trust2untrust`（内网出网）、`trust2dmz`（内网访问 DMZ）、`untrust2dmz`（仅放通公网访问 DMZ `172.16.10.0/24` 的 HTTP 服务）。
   - **出向与发布分离**：内网上网在 `nat-policy` 中采用接口地址 `Easy-IP`（`202.100.1.2`）；DMZ Web 发布单独分配公网 VIP `202.100.1.6` 做 `nat server`（映射至 `172.16.10.2:80`），实现出向 NAT 与入向服务发布的公网地址解耦。
3. **OSPF + BFD 毫秒级联动**
   - 由于 USG 未内置 `bfd` 预定义服务对象，先手工定义 `ip service-set bfd`（UDP 目的端口 `3784`）并加入 `permit_ospf` 放行规则。
   - 在 `FW-EDGE`、`CORE-SW1`、`CORE-SW2` 上全局开启 `bfd` 并在 `ospf 1` 下启用 `bfd all-interfaces enable`，使核心之间及核心与防火墙之间的链路故障能够秒级/亚秒级触发路由与 VRRP 协同收敛。
