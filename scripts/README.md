# 轻量级网络配置备份与割接基线 Diff 工具

本目录提供一套专为 **Huawei VRP / Lab 03 割接实战** 设计的轻量 Python 工具，用于解决人工割接窗口比对路由表、OSPF 邻居与 VRRP 状态容易看漏的问题。

---

## 1. 快速离线演示（无需连真实 eNSP Pro）

不安装第三方包也能立即用 `--dry-run` 体验完整割接前/后采集与 Diff 报告生成流程：

```powershell
# 1. 生成割接前模拟快照
python scripts/backup_and_baseline.py --phase pre-cutover --dry-run

# 2. 生成割接后模拟快照
python scripts/backup_and_baseline.py --phase post-cutover --dry-run

# 3. 生成 Markdown 基线对比报告
python scripts/diff_baseline.py `
  --before scripts/output/pre-cutover `
  --after scripts/output/post-cutover `
  --report scripts/output/cutover_diff_report.md
```

---

## 2. 实机采集环境准备（连接 eNSP Pro）

### 2.1 安装依赖

```powershell
pip install -r scripts/requirements.txt
```

### 2.2 配置 `ensp-cloud` 与设备清单

1. 在 eNSP Pro 拓扑中拖入 `ensp-cloud` 绑定宿主机/VM 同网段网卡，连接设备管理 VLAN（参考 [ENSP_PRO_TIPS.md](../docs/ENSP_PRO_TIPS.md)）。
2. 确保虚拟设备已启用 SSH（`stelnet server enable` + VTY `protocol inbound ssh`）。
3. 复制清单模板并填入管理 IP：
   ```powershell
   Copy-Item scripts/inventory.example.yaml scripts/inventory.yaml
   ```
4. 通过环境变量传入 SSH 密码（**严禁把真实密码写入 Git 仓库**）：
   ```powershell
   $env:ENSP_SSH_PASSWORD = "YourLabPassword"
   python scripts/backup_and_baseline.py --inventory scripts/inventory.yaml --phase pre-cutover
   ```

> **安全提醒**：`scripts/inventory.yaml` 与 `scripts/output/` 均已在 `.gitignore` 中忽略；如需将某次最终 Diff 报告归档用于实验验证展示，可保存至 `lab03-live-network-cutover/` 并将其关键结论汇总进 `VERIFICATION.md`（确认其中不包含敏感凭据）。
