#!/usr/bin/env python3
"""Plan directory-grouped reader batches from .slop-audit/manifest.csv.

Enforces both a line cap (default 1500 lines) and a byte cap (default 80 KB)
so wide-line files never overwhelm a reader's context window. Never splits a
file across batches; any single file exceeding either cap receives its own
dedicated batch flagged with oversized=true.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


def top_level_dir(posix_path: str) -> str:
    return posix_path.split("/", 1)[0] if "/" in posix_path else "(root)"


def parent_dir(posix_path: str) -> str:
    return posix_path.rsplit("/", 1)[0] if "/" in posix_path else "(root)"


def load_in_scope(manifest_path: Path) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    with manifest_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if str(row.get("in_scope", "")).strip().lower() != "true":
                continue
            entries.append(
                {
                    "path": row["path"],
                    "lines": int(row["lines"]),
                    "bytes": int(row["bytes"]),
                }
            )
    entries.sort(key=lambda item: (parent_dir(item["path"]), item["path"]))
    return entries


def build_batches(
    entries: List[Dict[str, Any]],
    *,
    max_lines: int,
    max_bytes: int,
) -> List[Dict[str, Any]]:
    batches: List[Dict[str, Any]] = []
    current_files: List[Dict[str, Any]] = []
    current_lines = 0
    current_bytes = 0
    current_top: str = ""

    def flush_current() -> None:
        nonlocal current_files, current_lines, current_bytes, current_top
        if not current_files:
            return
        batches.append(
            {
                "batch_id": "",
                "oversized": False,
                "directories": sorted({parent_dir(f["path"]) for f in current_files}),
                "total_lines": current_lines,
                "total_bytes": current_bytes,
                "file_count": len(current_files),
                "files": current_files,
            }
        )
        current_files = []
        current_lines = 0
        current_bytes = 0
        current_top = ""

    for item in entries:
        f_lines = item["lines"]
        f_bytes = item["bytes"]
        f_top = top_level_dir(item["path"])

        if f_lines > max_lines or f_bytes > max_bytes:
            flush_current()
            batches.append(
                {
                    "batch_id": "",
                    "oversized": True,
                    "directories": [parent_dir(item["path"])],
                    "total_lines": f_lines,
                    "total_bytes": f_bytes,
                    "file_count": 1,
                    "files": [item],
                }
            )
            continue

        would_exceed = (
            current_files
            and (
                current_lines + f_lines > max_lines
                or current_bytes + f_bytes > max_bytes
            )
        )
        top_dir_changed_and_substantial = (
            current_files
            and f_top != current_top
            and (current_lines >= max_lines * 0.4 or current_bytes >= max_bytes * 0.4)
        )

        if would_exceed or top_dir_changed_and_substantial:
            flush_current()

        if not current_files:
            current_top = f_top
        current_files.append(item)
        current_lines += f_lines
        current_bytes += f_bytes

    flush_current()

    width = max(2, len(str(len(batches))))
    for idx, batch in enumerate(batches, start=1):
        batch["batch_id"] = f"batch-{idx:0{width}d}"

    return batches


def main() -> int:
    parser = argparse.ArgumentParser(description="Partition in-scope files into directory-grouped reader batches.")
    parser.add_argument("--manifest", required=True, help="Path to .slop-audit/manifest.csv")
    parser.add_argument("--out", required=True, help="Path to write batches JSON (e.g., .slop-audit/batches.json)")
    parser.add_argument("--max-lines", type=int, default=1500, help="Target max lines per batch (default: 1500)")
    parser.add_argument("--max-bytes", type=int, default=81920, help="Target max bytes per batch (default: 81920)")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        print(json.dumps({"error": f"Manifest not found: {manifest_path}"}))
        return 1

    entries = load_in_scope(manifest_path)
    batches = build_batches(entries, max_lines=args.max_lines, max_bytes=args.max_bytes)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "max_lines": args.max_lines,
        "max_bytes": args.max_bytes,
        "total_files": len(entries),
        "total_lines": sum(e["lines"] for e in entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "batch_count": len(batches),
        "oversized_batches": sum(1 for b in batches if b["oversized"]),
        "batches": batches,
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    summary = {k: v for k, v in payload.items() if k != "batches"}
    summary["out_path"] = str(out_path)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
