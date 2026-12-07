#!/usr/bin/env python3
"""Batch configuration backup and operational baseline collector for Huawei VRP devices.

Supports both live SSH collection (via Netmiko + PyYAML) and an offline
`--dry-run` simulation mode so Lab 03 cutover diff workflows can be tested
without an active eNSP Pro lab.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_COMMANDS = [
    "display ip routing-table",
    "display ospf peer brief",
    "display vrrp brief",
    "display stp brief",
    "display interface brief",
    "display arp brief",
]


def sanitize_cmd_filename(command: str) -> str:
    """Convert a VRP CLI command into a safe filename."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", command.strip().lower()).strip("_")
    return f"{slug}.txt"


def build_dry_run_data(phase: str) -> dict[str, dict[str, Any]]:
    """Return realistic synthetic Huawei VRP outputs for pre/post-cutover demos."""
    is_post = "post" in phase.lower()

    if not is_post:
        routing_core = (
            "Route Flags: R - relay, D - download to fib\n"
            "Routing Table : Public\n"
            "Destination/Mask    Proto   Pre  Cost      NextHop         Interface\n"
            "      0.0.0.0/0     OSPF    10   2         10.20.255.18    Vlanif811\n"
            "   172.20.100.0/24  OSPF    10   3         10.20.255.18    Vlanif811\n"
        )
        ospf_core = (
            "OSPF Process 1 with Router ID 10.20.254.1\n"
            "Area Id          Interface                        Neighbor id      State\n"
            "0.0.0.0          Vlanif800                        10.20.254.2      Full\n"
            "0.0.0.0          Vlanif811                        10.20.254.10     Full\n"
        )
        vrrp_brief = (
            "VRID  State        Interface                Type     Virtual IP\n"
            "10    Initialize   Vlanif10                 Normal   10.20.10.254\n"
        )
        acc_stp = (
            "MSTID  Port                        Role  STP State     Protection\n"
            "0      GE1/0/3                     ROOT  FORWARDING    NONE\n"
            "1      GE1/0/3                     ROOT  FORWARDING    NONE\n"
        )
        acc_iface = (
            "Interface                   PHY   Protocol InUti OutUti   inErrors  outErrors\n"
            "GE1/0/1                     up    up          0%     0%          0          0\n"
            "GE1/0/2                     up    up          0%     0%          0          0\n"
            "GE1/0/3                     up    up          1%     1%          0          0\n"
            "GE1/0/4                     down  down        0%     0%          0          0\n"
            "GE1/0/5                     down  down        0%     0%          0          0\n"
            "GE1/0/6                     up    up          0%     0%          0          0\n"
        )
        core_iface = (
            "Interface                   PHY   Protocol InUti OutUti   inErrors  outErrors\n"
            "GE1/0/1                     down  down        0%     0%          0          0\n"
            "GE1/0/8                     up    up          1%     1%          0          0\n"
            "GE1/0/9                     up    up          1%     1%          0          0\n"
            "GE1/0/10                    up    up          1%     1%          0          0\n"
        )
        gw_routing = (
            "Route Flags: R - relay, D - download to fib\n"
            "Routing Table : Public\n"
            "Destination/Mask    Proto   Pre  Cost      NextHop         Interface\n"
            "    10.20.10.0/24   Static  5    0         10.20.255.1     GE0/0/0\n"
            "   172.20.100.0/24  Direct  0    0         172.20.100.10   LoopBack1\n"
        )
        gw_iface = (
            "Interface                   PHY   Protocol InUti OutUti   inErrors  outErrors\n"
            "GE0/0/0                     up    up          1%     1%          0          0\n"
            "GE0/0/1                     up    up          0%     0%          0          0\n"
            "GE0/0/2                     up    up          0%     0%          0          0\n"
            "GE0/0/3                     up    up          1%     1%          0          0\n"
        )
    else:
        routing_core = (
            "Route Flags: R - relay, D - download to fib\n"
            "Routing Table : Public\n"
            "Destination/Mask    Proto   Pre  Cost      NextHop         Interface\n"
            "      0.0.0.0/0     OSPF    10   2         10.20.255.18    Vlanif811\n"
            "    10.20.10.0/24   Direct  0    0         10.20.10.251    Vlanif10\n"
            "   172.20.100.0/24  OSPF    10   3         10.20.255.18    Vlanif811\n"
        )
        ospf_core = (
            "OSPF Process 1 with Router ID 10.20.254.1\n"
            "Area Id          Interface                        Neighbor id      State\n"
            "0.0.0.0          Vlanif800                        10.20.254.2      Full\n"
            "0.0.0.0          Vlanif811                        10.20.254.10     Full\n"
        )
        vrrp_brief = (
            "VRID  State        Interface                Type     Virtual IP\n"
            "10    Master       Vlanif10                 Normal   10.20.10.254\n"
        )
        acc_stp = (
            "MSTID  Port                        Role  STP State     Protection\n"
            "0      GE1/0/4                     ROOT  FORWARDING    NONE\n"
            "0      GE1/0/5                     ALTE  DISCARDING    NONE\n"
            "1      GE1/0/4                     ROOT  FORWARDING    NONE\n"
            "1      GE1/0/5                     ALTE  DISCARDING    NONE\n"
        )
        acc_iface = (
            "Interface                   PHY   Protocol InUti OutUti   inErrors  outErrors\n"
            "GE1/0/1                     up    up          0%     0%          0          0\n"
            "GE1/0/2                     up    up          0%     0%          0          0\n"
            "GE1/0/3                     down  down        0%     0%          0          0\n"
            "GE1/0/4                     up    up          1%     1%          0          0\n"
            "GE1/0/5                     up    up          0%     0%          0          0\n"
            "GE1/0/6                     up    up          0%     0%          0          0\n"
        )
        core_iface = (
            "Interface                   PHY   Protocol InUti OutUti   inErrors  outErrors\n"
            "GE1/0/1                     up    up          1%     1%          0          0\n"
            "GE1/0/8                     up    up          1%     1%          0          0\n"
            "GE1/0/9                     up    up          1%     1%          0          0\n"
            "GE1/0/10                    up    up          1%     1%          0          0\n"
        )
        gw_routing = (
            "Route Flags: R - relay, D - download to fib\n"
            "Routing Table : Public\n"
            "Destination/Mask    Proto   Pre  Cost      NextHop         Interface\n"
            "    10.20.10.0/24   OSPF    10   2         10.20.255.17    GE0/0/1\n"
            "                    OSPF    10   2         10.20.255.21    GE0/0/2\n"
            "   172.20.100.0/24  Direct  0    0         172.20.100.10   LoopBack1\n"
        )
        gw_iface = (
            "Interface                   PHY   Protocol InUti OutUti   inErrors  outErrors\n"
            "GE0/0/0                     down  down        0%     0%          0          0\n"
            "GE0/0/1                     up    up          1%     1%          0          0\n"
            "GE0/0/2                     up    up          1%     1%          0          0\n"
            "GE0/0/3                     up    up          1%     1%          0          0\n"
        )

    core_stp = (
        "MSTID  Port                        Role  STP State     Protection\n"
        "0      GE1/0/1                     DESI  FORWARDING    NONE\n"
        "0      Eth-Trunk1                  DESI  FORWARDING    NONE\n"
    )
    arp_brief = (
        "IP ADDRESS      MAC ADDRESS     EXPIRE(M) TYPE        INTERFACE\n"
        "10.20.10.10     5489-98ab-1001  18        D-0         GE1/0/1\n"
    )
    gw_ospf = (
        "OSPF Process 1 with Router ID 10.20.254.10\n"
        "Area Id          Interface                        Neighbor id      State\n"
        "0.0.0.0          GE0/0/1                          10.20.254.1      Full\n"
        "0.0.0.0          GE0/0/2                          10.20.254.2      Full\n"
    )

    return {
        "NEW-CORE1": {
            "config": f"# Synthetic config snapshot ({phase})\nsysname NEW-CORE1\nreturn\n",
            "baselines": {
                "display ip routing-table": routing_core,
                "display ospf peer brief": ospf_core,
                "display vrrp brief": vrrp_brief,
                "display stp brief": core_stp,
                "display interface brief": core_iface,
                "display arp brief": arp_brief,
            },
        },
        "ACC-SW1": {
            "config": f"# Synthetic config snapshot ({phase})\nsysname ACC-SW1\nreturn\n",
            "baselines": {
                "display ip routing-table": (
                    "Destination/Mask    Proto   Pre  Cost      NextHop         Interface\n"
                    "      0.0.0.0/0     Static  60   0         10.20.99.250    Vlanif99\n"
                    if not is_post
                    else "Destination/Mask    Proto   Pre  Cost      NextHop         Interface\n"
                    "      0.0.0.0/0     Static  60   0         10.20.99.251    Vlanif99\n"
                ),
                "display ospf peer brief": "OSPF not enabled on access switch\n",
                "display vrrp brief": "Total:0  Master:0  Backup:0  Non-active:0\n",
                "display stp brief": acc_stp,
                "display interface brief": acc_iface,
                "display arp brief": arp_brief,
            },
        },
        "GW-EXIT": {
            "config": f"# Synthetic config snapshot ({phase})\nsysname GW-EXIT\nreturn\n",
            "baselines": {
                "display ip routing-table": gw_routing,
                "display ospf peer brief": gw_ospf,
                "display vrrp brief": "Total:0  Master:0  Backup:0  Non-active:0\n",
                "display stp brief": "STP not enabled on AR router\n",
                "display interface brief": gw_iface,
                "display arp brief": arp_brief,
            },
        },
    }


def write_device_outputs(
    phase_dir: Path,
    device_name: str,
    config_text: str,
    command_outputs: dict[str, str],
) -> None:
    """Persist configuration and baseline command outputs for one device."""
    configs_dir = phase_dir / "configs"
    baselines_dir = phase_dir / "baselines" / device_name
    configs_dir.mkdir(parents=True, exist_ok=True)
    baselines_dir.mkdir(parents=True, exist_ok=True)

    (configs_dir / f"{device_name}.cfg").write_text(config_text, encoding="utf-8")
    for cmd, output in command_outputs.items():
        filename = sanitize_cmd_filename(cmd)
        (baselines_dir / filename).write_text(output, encoding="utf-8")


def run_dry_run(phase: str, output_root: Path) -> int:
    """Generate offline synthetic baseline snapshots for testing."""
    phase_dir = output_root / phase
    synthetic = build_dry_run_data(phase)
    for device_name, payload in synthetic.items():
        write_device_outputs(
            phase_dir=phase_dir,
            device_name=device_name,
            config_text=payload["config"],
            command_outputs=payload["baselines"],
        )
        print(f"[DRY-RUN] Saved {device_name} snapshot -> {phase_dir}")
    return 0


def resolve_password(dev: dict[str, Any], defaults: dict[str, Any]) -> str:
    """Resolve SSH password from environment variable or inventory fallback."""
    env_name = dev.get("password_env") or defaults.get("password_env")
    if env_name:
        env_val = os.environ.get(str(env_name))
        if env_val:
            return env_val
    if dev.get("password"):
        return str(dev["password"])
    if defaults.get("password"):
        return str(defaults["password"])
    raise ValueError(
        f"Missing SSH password for device '{dev.get('name')}'. "
        f"Set environment variable '{env_name or 'ENSP_SSH_PASSWORD'}'."
    )


def run_live(inventory_path: Path, phase: str, output_root: Path) -> int:
    """Connect to live Huawei VRP devices via SSH and collect configs + baselines."""
    try:
        import yaml
    except ImportError:
        print("Error: PyYAML is required for live mode. Run: pip install -r scripts/requirements.txt", file=sys.stderr)
        return 1

    try:
        from netmiko import ConnectHandler
    except ImportError:
        print("Error: netmiko is required for live mode. Run: pip install -r scripts/requirements.txt", file=sys.stderr)
        return 1

    if not inventory_path.exists():
        print(f"Error: Inventory file not found: {inventory_path}", file=sys.stderr)
        return 1

    inventory = yaml.safe_load(inventory_path.read_text(encoding="utf-8")) or {}
    defaults = inventory.get("defaults", {})
    commands = inventory.get("baseline_commands") or DEFAULT_COMMANDS
    devices = inventory.get("devices") or []
    if not devices:
        print("Error: No devices defined in inventory.", file=sys.stderr)
        return 1

    phase_dir = output_root / phase
    failures = 0

    for dev in devices:
        name = dev["name"]
        try:
            password = resolve_password(dev, defaults)
            conn_params = {
                "device_type": dev.get("device_type", defaults.get("device_type", "huawei")),
                "host": dev["host"],
                "username": dev.get("username", defaults.get("username", "netops")),
                "password": password,
                "port": int(dev.get("port", defaults.get("port", 22))),
            }
            print(f"[INFO] Connecting to {name} ({conn_params['host']})...")
            with ConnectHandler(**conn_params) as conn:
                config_text = conn.send_command("display current-configuration")
                cmd_outputs = {
                    cmd: conn.send_command(cmd)
                    for cmd in commands
                }
            write_device_outputs(phase_dir, name, config_text, cmd_outputs)
            print(f"[OK] Collected {name} -> {phase_dir}")
        except Exception as exc:  # noqa: BLE001 - report per-device failure cleanly
            failures += 1
            print(f"[FAIL] {name}: {exc}", file=sys.stderr)

    print(f"Completed at {datetime.now().isoformat(timespec='seconds')} with {failures} failure(s).")
    return 1 if failures else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backup Huawei VRP configs and capture operational display baselines."
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=Path("scripts/inventory.yaml"),
        help="Path to YAML inventory file (default: scripts/inventory.yaml).",
    )
    parser.add_argument(
        "--phase",
        required=True,
        help="Snapshot phase label, e.g. 'pre-cutover' or 'post-cutover'.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("scripts/output"),
        help="Root output directory (default: scripts/output).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate synthetic Huawei VRP snapshots offline without SSH.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.dry_run:
        return run_dry_run(args.phase, args.output)
    return run_live(args.inventory, args.phase, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
