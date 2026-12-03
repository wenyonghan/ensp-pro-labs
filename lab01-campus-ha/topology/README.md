# Lab 01 拓扑文件归档说明

本目录保存与 eNSP Pro 实机画布完全同步的拓扑展示文件：

1. [campus-ha-topology.svg](./campus-ha-topology.svg)：Lab 01 标准工程矢量拓扑图（已按实机端口、IP 与 VRRP/MSTP 角色同步更新，并在 `lab01-campus-ha/README.md` 与根 `README.md` 中引用）。
2. [campus-ha-screenshot.jpg](./campus-ha-screenshot.jpg)：eNSP Pro 实机沙箱画布截图（含真实端口编号与 IP 标签，用于与矢量图实机对照）。
3. `campus-ha.zip`（仅本地保留）：eNSP Pro 导出的沙箱工程包，已通过 `.gitignore` 忽略不推送到 GitHub；脱敏精简后的 6 台设备配置已归档至 [`../configs/`](../configs/)。
