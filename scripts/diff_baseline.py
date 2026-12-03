#!/usr/bin/env python3
"""Compare pre-cutover and post-cutover Huawei VRP baseline snapshots into a Markdown report."""

from __future__ import annotations

import argparse
import difflib
from datetime import datetime
from pathlib import Path


def resolve_baselines_root(phase_path: Path) -> Path:
    """Accept either `<phase>` or `<phase>/baselines` as input directory."""
    nested = phase_path / "baselines"
    return nested if nested.is_dir() else phase_path


def collect_relative_files(root: Path) -> dict[str, Path]:
    """Map relative `<device>/<cmd>.txt` paths to absolute Path objects."""
    if not root.exists():
        return {}
    return {
        p.relative_to(root).as_posix(): p
        for p in sorted(root.rglob("*.txt"))
        if p.is_file()
    }


def generate_diff_report(before_dir: Path, after_dir: Path, report_path: Path) -> int:
    """Compare all baseline text files and write a structured Markdown Diff report."""
    before_root = resolve_baselines_root(before_dir)
    after_root = resolve_baselines_root(after_dir)

    before_files = collect_relative_files(before_root)
    after_files = collect_relative_files(after_root)
    all_keys = sorted(set(before_files) | set(after_files))

    unchanged: list[str] = []
    changed_blocks: list[tuple[str, int, int, list[str]]] = []
    added_files: list[str] = []
    removed_files: list[str] = []

    for key in all_keys:
        if key not in before_files:
            added_files.append(key)
            continue
        if key not in after_files:
            removed_files.append(key)
            continue

        before_lines = before_files[key].read_text(encoding="utf-8").splitlines(keepends=True)
        after_lines = after_files[key].read_text(encoding="utf-8").splitlines(keepends=True)

        diff_lines = list(
            difflib.unified_diff(
                before_lines,
                after_lines,
                fromfile=f"before/{key}",
                tofile=f"after/{key}",
                lineterm="\n",
            )
        )
        if not diff_lines:
            unchanged.append(key)
        else:
            adds = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
            dels = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))
            changed_blocks.append((key, adds, dels, diff_lines))

    lines: list[str] = [
        "# 现网割接基线比对报告（Cutover Baseline Diff Report）",
        "",
        f"- **生成时间**：{datetime.now().isoformat(timespec='seconds')}",
        f"- **割接前目录**：`{before_root}`",
        f"- **割接后目录**：`{after_root}`",
        "",
        "## 1. 摘要统计",
        "",
        "| 类别 | 数量 |",
        "| :--- | :--- |",
        f"| 比对基线文件总数 | {len(all_keys)} |",
        f"| 无变化文件数 | {len(unchanged)} |",
        f"| 有变更文件数 | {len(changed_blocks)} |",
        f"| 仅割接后新增文件 | {len(added_files)} |",
        f"| 仅割接前存在文件 | {len(removed_files)} |",
        "",
    ]

    if added_files:
        lines.append("### 新增基线文件")
        lines.extend(f"- `{k}`" for k in added_files)
        lines.append("")

    if removed_files:
        lines.append("### 缺失基线文件（请确认是否为计划内退网设备）")
        lines.extend(f"- `{k}`" for k in removed_files)
        lines.append("")

    lines.append("## 2. 变更明细（Unified Diff）")
    lines.append("")

    if not changed_blocks:
        lines.append("未检测到任何文本差异。")
    else:
        for key, adds, dels, diff_lines in changed_blocks:
            lines.append(f"### `{key}` （`+{adds}` / `-{dels}` 行）")
            lines.append("")
            lines.append("```diff")
            lines.extend(ln.rstrip("\r\n") for ln in diff_lines)
            lines.append("```")
            lines.append("")

    if unchanged:
        lines.append("## 3. 无变化基线清单")
        lines.append("")
        lines.extend(f"- `{k}`" for k in unchanged)
        lines.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] Diff report written -> {report_path} (changed={len(changed_blocks)}, unchanged={len(unchanged)})")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Diff pre-cutover and post-cutover Huawei VRP baseline snapshots."
    )
    parser.add_argument("--before", type=Path, required=True, help="Pre-cutover phase directory.")
    parser.add_argument("--after", type=Path, required=True, help="Post-cutover phase directory.")
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("scripts/output/cutover_diff_report.md"),
        help="Output Markdown diff report path.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return generate_diff_report(args.before, args.after, args.report)


if __name__ == "__main__":
    raise SystemExit(main())
